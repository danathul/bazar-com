
from flask import Flask, jsonify
import requests
import os
from urllib.parse import quote

app = Flask(__name__)

CATALOG_URL = os.getenv(
    "CATALOG_URL", "http://127.0.0.1:5001"
)

ORDER_URL = os.getenv(
    "ORDER_URL", "http://127.0.0.1:5002"
)


def forward_request(method, url):
    try:
        response = requests.request(
            method, url, timeout=5
        )
        return jsonify(response.json()), response.status_code

    except requests.RequestException:
        return jsonify({
            "error": "Backend service unavailable"
        }), 503

    except ValueError:
        return jsonify({
            "error": "Invalid backend response"
        }), 502


# Search books by topic
@app.get("/search/<path:topic>")
def search(topic):
    print(f"Frontend: searching for {topic}", flush=True)

    return forward_request(
        "GET",
        f"{CATALOG_URL}/search/{quote(topic, safe='')}"
    )


# Get book information
@app.get("/info/<int:item_id>")
def info(item_id):
    print(f"Frontend: getting info for {item_id}", flush=True)

    return forward_request(
        "GET",
        f"{CATALOG_URL}/info/{item_id}"
    )


# Purchase a book
@app.post("/purchase/<int:item_id>")
def purchase(item_id):
    print(f"Frontend: purchasing book {item_id}", flush=True)

    return forward_request(
        "POST",
        f"{ORDER_URL}/purchase/{item_id}"
    )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        threaded=True
    )
