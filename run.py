import os, sys, multiprocessing, runpy, time, tempfile, sqlite3, csv
from pathlib import Path
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
import requests

os.chdir(Path(__file__).resolve().parent)
def url(port):
    return f"http://127.0.0.1:{port}"


def serve(service, env):
    os.environ.update(env)
    runpy.run_path(service + "/app.py", run_name="__main__")


@contextmanager
def scratch():
    # Windows can briefly retain a file handle after a worker exits.
    tmp = tempfile.TemporaryDirectory()
    try:
        yield tmp.name
    finally:
        for attempt in range(21):
            try:
                tmp.cleanup()
                break
            except PermissionError:
                if attempt == 20:
                    raise
                time.sleep(.25)


@contextmanager
def cluster(base, folder, cache):
    children = []
    def start(service, n, **env):
        # Track the actual Python worker, including on Windows virtualenvs.
        env.update(PORT=str(base+n), HOST="127.0.0.1")
        worker = multiprocessing.get_context("spawn").Process(target=serve, args=(service, env))
        worker.start()
        children.append(worker)
    try:
        for n in (1,2,3,4):
            start("catalog" if n < 3 else "order", n,
                  PEER=url(base+(n+1 if n%2 else n-1)), FRONT=url(base),
                  CATALOG_URL=url(base+n-2), DB_PATH=str(folder/f"{n}.db"))
        start("frontend", 0, CATALOGS=url(base+1)+","+url(base+2),
              ORDERS=url(base+3)+","+url(base+4), CACHE=str(cache))
        for n in range(5):
            for _ in range(300):
                if any(not p.is_alive() for p in children):
                    raise RuntimeError("Service exited. Check ports and dependencies.")
                try:
                    requests.get(url(base+n)+"/", timeout=1)
                    break
                except requests.RequestException:
                    time.sleep(.1)
            else:
                raise RuntimeError("Startup timeout")
        yield url(base)
    finally:
        for p in children:
            if p.is_alive():
                p.terminate()
        for p in children:
            p.join()
            p.close()


def benchmark():
    rows, log = [], []
    for mode in (0,1):
        with scratch() as tmp, cluster(18500, Path(tmp), mode) as front:
            def call(method, path, label="", **kw):
                start = time.perf_counter()
                r = requests.request(method, front+path, timeout=30, **kw)
                ms = (time.perf_counter()-start)*1000
                r.raise_for_status()
                if label:
                    rows.append((mode,label,ms))
                return r
            def info(label=""):
                return call("GET","/info/5",label)
            log.append(f"Cache={mode}")
            for i in (5,6,7):
                r=call("GET",f"/info/{i}")
                log.append(str((r.headers["X-Replica"],r.json())))
            assert len(call("GET","/search/distributed%20systems").json())==3
            for j in range(20):
                r=info("query")
                assert r.headers["X-Cache"]==("HIT" if mode else "OFF")
                buy=call("POST","/purchase/5","buy")
                r=info("after buy")
                assert r.json()["quantity"]==19 and r.headers["X-Cache"]==("MISS" if mode else "OFF")
                call("PATCH","/update/5","update",json={"quantity_change":1,"price":36+j})
                assert info("after update").json()["price"]==36+j
                assert info().json()["quantity"]==20
                if j<2:
                    log.append(str((buy.headers["X-Replica"],buy.json(),r.headers["X-Cache"],r.json())))
            # Isolate the callback cost with no other requests in flight.
            for j in range(20):
                info()
                call("POST","/invalidate/5","invalidate")
            with ThreadPoolExecutor(8) as pool:
                codes=list(pool.map(lambda _: requests.post(front+"/purchase/7",timeout=45).status_code,range(14)))
            assert codes.count(200)==10 and codes.count(409)==4, codes
            for n,table in [(1,"books"),(3,"orders")]:
                def read(k):
                    db=sqlite3.connect(Path(tmp)/f"{k}.db")
                    data=db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
                    db.close()
                    return data
                assert read(n)==read(n+1) and len(read(n))==(7 if n==1 else 30)
            log.append("PASS: 20 buy/restock cycles, 10 concurrent sales + 4 conflicts, identical catalog and order pairs.")
    with open("docs/raw.csv","w",newline="") as f:
        csv.writer(f).writerows([("cache","operation","ms"),*rows])
    for op in dict.fromkeys(r[1] for r in rows):
        log.append(op+" OFF / ON ms "+str([round(mean(t for m,o,t in rows if m==k and o==op),3) for k in (0,1)]))
    Path("docs/output.txt").write_text("\n".join(log))
    print(*log,sep="\n")


if __name__=="__main__":
    if "--test" in sys.argv:
        benchmark()
    else:
        Path("data").mkdir(exist_ok=True)
        with cluster(5100,Path("data"),int(os.getenv("CACHE","1"))) as front:
            print("Ready",front,flush=True)
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                pass

