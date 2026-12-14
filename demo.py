"""Interactive lab walkthrough on disposable databases."""
from run import cluster, scratch, Path, requests
from contextlib import contextmanager
import sys

@contextmanager
def demo_server():
    if "--docker-check" in sys.argv:
        yield "http://127.0.0.1:15100"
    else:
        with scratch() as tmp, cluster(18600, Path(tmp), 1) as front:
            yield front

def demo(front):
    def call(method, path, **kw):
        r = requests.request(method, front + path, timeout=25, **kw)
        r.raise_for_status()
        print(method, path, r.status_code, r.headers.get("X-Cache",""), r.headers.get("X-Replica",""), r.json(), flush=True)
        return r
    def lookup(state, quantity):
        r = call("GET", "/info/5")
        assert r.headers["X-Cache"] == state and r.json()["quantity"] == quantity
    lookup("MISS",20)
    lookup("HIT",20)
    for _ in range(2):
        assert call("POST","/purchase/5").json()["remaining_stock"] == 19
        lookup("MISS",19)
        lookup("HIT",19)
        call("PATCH","/update/5",json={"quantity_change":1})
        lookup("MISS",20)
    a,b = [call("GET","/search/distributed%20systems") for _ in range(2)]
    assert a.headers["X-Replica"] != b.headers["X-Replica"] and a.json()==b.json()
    print("PASS - cache, purchases, restocking and round-robin")

if __name__ == "__main__":
    with demo_server() as front:
        demo(front)
