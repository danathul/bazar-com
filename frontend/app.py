from flask import Flask, request
from itertools import cycle
from threading import Lock
from urllib.parse import quote
import os
import requests

app = Flask(__name__)
catalog = cycle(os.environ["CATALOGS"].split(","))
orders = cycle(os.environ["ORDERS"].split(","))
enabled = os.getenv("CACHE", "1") == "1"
cache = {}
# Serialize changes and cache fills for the same book only.
locks = [Lock() for _ in range(64)]
blocked = set()
# Avoid opposite SQLite write locks during synchronous replication.
writer = Lock()


@app.post("/invalidate/<int:i>")
def invalidate(i):
    # The originating request already holds the lock while awaiting this callback.
    cache.pop(i, None)
    return {}, 200


def forward(pool, method, path, data=None):
    host = next(pool)
    try:
        r = requests.request(method, host + path, json=data, timeout=15)
        return r.json(), r.status_code, {"X-Replica": host}
    except (requests.RequestException, ValueError):
        return {"error": "Backend unavailable"}, 503, {}


@app.get("/search/<path:topic>")
def search(topic):
    return forward(catalog, "GET", "/search/" + quote(topic, safe=""))


@app.get("/info/<int:i>")
def info(i):
    with locks[i % len(locks)]:
        if i in blocked:
            return {"error": "Check replicas before restarting"}, 503
        if enabled and i in cache:
            return cache[i], 200, {"X-Cache": "HIT"}
        book, status, headers = forward(catalog, "GET", f"/info/{i}")
        if enabled and status == 200:
            cache[i] = book
        headers["X-Cache"] = "MISS" if enabled else "OFF"
        return book, status, headers


@app.post("/purchase/<int:i>")
@app.patch("/update/<int:i>")
def write(i):
    with writer, locks[i % len(locks)]:
        if i in blocked:
            return {"error": "Check replicas before restarting"}, 503
        pool = orders if request.method == "POST" else catalog
        result = forward(pool, request.method, request.path, request.get_json(silent=True))
        # An ambiguous commit must not be followed by a stale read.
        if result[1] >= 500:
            blocked.add(i)
        return result


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", 5000)), threaded=True)

