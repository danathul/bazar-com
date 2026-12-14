# Bazar.com — Multi-Tier Online Bookstore

**Distributed and Operating Systems | Fall 2026 | Labs 1 & 2**

Bazar.com is a distributed online bookstore built with Python, Flask, SQLite, and Docker Compose. It exposes HTTP REST APIs for searching books, retrieving book information, purchasing books, and updating inventory. Lab 2 extends the original Lab 1 implementation with replication, caching, load balancing, cache consistency, and performance evaluation.

## Lab 1 — Multi-Tier Online Bookstore

The original implementation consisted of three independent services:

```text
                  Client (browser / curl / Python)
                               |
                         Frontend :5100
                          /          \
                  Catalog :5001    Order :5002
                       |            |    |
                  catalog.db        | orders.db
                       ^____________|
                         HTTP REST
```

- **Frontend:** Public REST gateway that forwards client requests to backend services.
- **Catalog:** Maintains the original four books, supports topic searches and book information, and updates prices and inventory.
- **Order:** Checks book availability through the Catalog API, decrements inventory, and records successful orders.
- **Persistence:** SQLite databases and Docker volumes preserve inventory and order records across container restarts.
- **Concurrency:** Threaded HTTP services and SQLite write transactions protect inventory updates. Purchases are rejected with HTTP 409 when stock is insufficient.

Lab 1 used Docker Compose to run three containers. Catalog and Order were accessible through the internal Docker network, and only the Frontend was published to the host on port 5100. The inventory update API was internal to Catalog.

The Lab 1 version is preserved in the repository's Git history. Its original concurrency test, recorded test results, and container logs are retained in the documentation (`test_concurrent.py`, `test_results.txt`, and `docker_logs.txt`, under `docs/` or `docs/lab1/`). These files describe the original three-service version.

## Lab 2 — Replication, Caching and Consistency

Lab 2 extends the catalog to seven books and runs five service instances: one Frontend, two Catalog replicas, and two Order replicas. Each backend replica maintains a separate SQLite database.

```text
                         Client
                            |
                     Frontend :5100
               In-memory cache / Round robin
                   /      /    \       \
             Catalog 1  Catalog 2  Order 1  Order 2
                  <-------->          <-------->
                catalog DBs           order DBs

             Order 1 -> Catalog 1
             Order 2 -> Catalog 2
             Catalog replicas -> Frontend (invalidation)
```

### Main features

- **Replication:** Two Catalog replicas synchronize inventory and price updates. Two Order replicas store identical order IDs, titles, and timestamps for successful purchases.
- **Load balancing:** Round-robin selection distributes forwarded requests across Catalog and Order replicas. The `X-Replica` response header identifies the selected backend.
- **In-memory caching:** The Frontend caches successful book information (`/info`) responses. Search requests and writes are forwarded to the backend rather than served from this cache.
- **Cache consistency:** Before applying an inventory or price change, the Catalog coordinator sends an invalidation request to the Frontend. The next lookup retrieves the updated information from a backend replica.
- **Concurrent requests:** The Frontend serializes writes and coordinates lookups and writes for the same book. SQLite transactions prevent stock from becoming negative during the supported purchase workflow.
- **Performance evaluation:** Automated experiments measure response times with caching enabled and disabled, cache invalidation overhead, post-update lookup latency, and concurrent purchases.
- **Docker deployment:** Docker Compose packages the five service instances and provides separate persistent volumes for all four backend replicas.

### Ports

| Service | Local Python port | Internal Docker port |
| --- | ---: | ---: |
| Frontend | 5100 | 5000 |
| Catalog 1 | 5101 | 5001 |
| Catalog 2 | 5102 | 5001 |
| Order 1 | 5103 | 5002 |
| Order 2 | 5104 | 5002 |

In Docker, only the Frontend is published to the host at `http://127.0.0.1:5100`. Backend services communicate using Docker service names. The commands below apply to the completed Lab 2 version.

## Initial Book Catalog

| ID | Title | Topic | Price | Quantity |
| ---: | --- | --- | ---: | ---: |
| 1 | How to get a good grade in DOS in 40 minutes a day | distributed systems | 40 | 10 |
| 2 | RPCs for Noobs | distributed systems | 50 | 5 |
| 3 | Xen and the Art of Surviving Undergraduate School | undergraduate school | 30 | 8 |
| 4 | Cooking for the Impatient Undergrad | undergraduate school | 20 | 12 |
| 5 | How to finish Project 3 on time | distributed systems | 35 | 20 |
| 6 | Why theory classes are so hard. | undergraduate school | 25 | 15 |
| 7 | Spring in the Pioneer Valley | travel | 18 | 10 |

Books 1–4 were introduced in Lab 1; books 5–7 were added in Lab 2. These values apply to newly initialized databases. Existing databases retain subsequent purchases and updates.

## Requirements

- Python 3 (tested locally on Windows with Python 3.14).
- Dependencies from `requirements.txt`: Flask and requests.
- Docker Desktop or Docker Engine with Docker Compose for container deployment.
- A terminal with curl (`curl.exe` in Windows PowerShell).

## Running the Project

Clone the repository and open its root directory (the directory containing `compose.yaml` and `run.py`).

```powershell
git clone https://github.com/danathul/bazar-com.git
cd bazar-com
```

### Option 1: Local Python (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

The launcher starts all five services and creates persistent local databases under `data/` automatically. Wait for:

```text
Ready http://127.0.0.1:5100
```

Keep this terminal open and use a second terminal or browser to send requests. Press `Ctrl+C` to stop the services.

On Linux or macOS, the equivalent Python commands are:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

### Option 2: Docker Compose

Start Docker Desktop (or Docker Engine) and stop the local Python cluster before running Docker to avoid a port 5100 conflict.

```bash
docker compose up --build -d
docker compose ps
```

All five services (`frontend`, `catalog1`, `catalog2`, `order1`, and `order2`) should be running. Use the same public URL: `http://127.0.0.1:5100`.

View logs and stop containers without deleting their persistent data:

```bash
docker compose logs --tail=100
docker compose down
```

Avoid `docker compose down -v` unless the intention is to delete the Compose-managed database volumes. The recorded isolated Docker verification used host port 15100; the default configuration uses 5100.

## REST API

All public endpoints below use `http://127.0.0.1:5100`. This is a REST application, not a graphical storefront. Visiting `/` returns HTTP 404 because no root route is defined.

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/search/<topic>` | Search books by topic |
| GET | `/info/<book_id>` | Retrieve a book's title, price, and quantity |
| POST | `/purchase/<book_id>` | Purchase one copy and record the order |
| PATCH | `/update/<book_id>` | Update price or stock through the Frontend (Lab 2) |

The implementation also includes internal coordination endpoints: `POST /invalidate/<book_id>` on the Frontend, `PUT /replicate/<book_id>` on Catalog replicas, and `PUT /replicate` on Order replicas. They are used for consistency and replication, not normal customer requests.

### Search for books

```powershell
curl.exe -i "http://127.0.0.1:5100/search/distributed%20systems"
curl.exe -i "http://127.0.0.1:5100/search/undergraduate%20school"
curl.exe -i "http://127.0.0.1:5100/search/travel"
```

Search returns a JSON list of matching book IDs and titles. The distributed systems topic contains books 1, 2, and 5 in Lab 2.

### Retrieve book information

```powershell
curl.exe -i http://127.0.0.1:5100/info/5
```

Example response for a fresh database:

```json
{"id":5,"title":"How to finish Project 3 on time","price":35.0,"quantity":20}
```

`X-Cache: MISS` indicates a backend lookup, `HIT` indicates a cached response, and `OFF` indicates that caching is disabled.

### Purchase a book

```powershell
curl.exe -i -X POST http://127.0.0.1:5100/purchase/5
```

A successful purchase returns HTTP 200 with a success message, the book title, an order ID, and remaining stock. An out-of-stock purchase returns HTTP 409. A missing book returns HTTP 404.

### Update price or inventory

The Lab 2 Frontend forwards `PATCH /update/<book_id>` requests to Catalog. Accepted JSON fields are `quantity_change` (integer; positive to add stock, negative to remove stock) and `price` (finite, nonnegative number).

```powershell
Invoke-RestMethod http://127.0.0.1:5100/update/5 -Method Patch -ContentType application/json -Body '{"quantity_change":1}'
```

To update a price:

```powershell
Invoke-RestMethod http://127.0.0.1:5100/update/5 -Method Patch -ContentType application/json -Body '{"price":35}'
```

## Testing and Experimental Evaluation

### Automated quick test

After installing the requirements, run this command from the project root:

```powershell
.\.venv\Scripts\python.exe demo.py
```

The demo starts a separate five-service cluster on ports 18600–18604, uses temporary databases, and checks cache hits and misses, purchases, restocking, and round-robin routing. Expected final output:

```text
PASS - cache, purchases, restocking and round-robin
```

Recorded results: `docs/demo.txt`.

### Full test and performance benchmark

```powershell
.\.venv\Scripts\python.exe run.py --test
```

The benchmark runs two isolated configurations (cache OFF and cache ON) using temporary databases on ports 18500–18504. For each configuration, it checks:

- The three new books and topic search results.
- Twenty purchase/restock cycles, including price updates and fresh lookups.
- Cache consistency following changes to inventory and price.
- Fourteen purchase requests against ten available copies, with eight worker threads: ten successes and four expected HTTP 409 responses.
- Equality of the two Catalog databases and the two Order databases.
- Average response times for queries, purchases, post-purchase queries, updates, post-update queries, and invalidation callbacks.

Expected summary in both cache modes:

```text
PASS: 20 buy/restock cycles, 10 concurrent sales + 4 conflicts, identical catalog and order pairs.
```

The benchmark prints average response times in milliseconds and writes `docs/raw.csv` and `docs/output.txt`. Re-running it overwrites those files, so preserve the submitted results or update the report to match the new measurements. Timing values vary with hardware and system load.

### Manual functional test (local Python or Docker)

Start the application first. In a second PowerShell terminal, run the following commands in order. The expected quantities assume a fresh database with 20 copies of book 5; otherwise, compare changes against the current quantity.

```powershell
curl.exe -i -X POST http://127.0.0.1:5100/invalidate/5
curl.exe -i http://127.0.0.1:5100/info/5
curl.exe -i http://127.0.0.1:5100/info/5
curl.exe -i -X POST http://127.0.0.1:5100/purchase/5
curl.exe -i http://127.0.0.1:5100/info/5
curl.exe -i http://127.0.0.1:5100/info/5
Invoke-RestMethod http://127.0.0.1:5100/update/5 -Method Patch -ContentType application/json -Body '{"quantity_change":1}'
curl.exe -i http://127.0.0.1:5100/info/5
curl.exe -i "http://127.0.0.1:5100/search/distributed%20systems"
curl.exe -i "http://127.0.0.1:5100/search/distributed%20systems"
```

| Operation | Expected result |
| --- | --- |
| First and second lookup | MISS, then HIT; quantity 20 |
| Purchase | HTTP 200; remaining stock 19 |
| Lookup after purchase | MISS; quantity 19 |
| Repeated lookup | HIT; quantity 19 |
| Restock and lookup | Quantity restored to 20; MISS |
| Two searches | Identical results from different Catalog replicas |

The purchase modifies persistent inventory and creates a real order record. Restocking restores the quantity but does not delete that order record.

### Persistence test

With Docker running, query a book and note its quantity. Restart the containers using `docker compose down` followed by `docker compose up -d`, without deleting volumes. Query the same book again and verify that its stored quantity remains unchanged. The in-memory cache is rebuilt after restarting the Frontend.

### Performance results and documentation

| File | Contents |
| --- | --- |
| `docs/Bazar-Lab2-Report.pdf` | Final design report, experimental tables, plots, and discussion |
| `docs/design.html` | Design documentation |
| `docs/raw.csv` | Raw performance measurements |
| `docs/output.txt` | Full test output and average response times |
| `docs/demo.txt` | Recorded quick test output |
| `docs/docker-check.txt` | Container verification and replica database checks |

The main performance comparison is the average repeated lookup latency with and without caching. Write requests are not served from the cache and include the cost of invalidation, database updates, and replication.

## Project Structure

```text
bazar-com/
├── catalog/
│   └── app.py
├── frontend/
│   └── app.py
├── order/
│   └── app.py
├── docs/
│   ├── Bazar-Lab2-Report.pdf
│   ├── design.html
│   ├── raw.csv
│   ├── output.txt
│   ├── demo.txt
│   ├── docker-check.txt
│   └── Lab 1 test files and logs
├── run.py
├── demo.py
├── Dockerfile
├── compose.yaml
├── requirements.txt
├── .dockerignore
├── .gitignore
└── README.md
```

Local virtual environments (`.venv/`), Python cache files, and runtime SQLite databases (`*.db`, `data/`) should not be committed to Git.

## Known Limitations and Future Improvements

- The application does not implement an atomic distributed transaction spanning inventory and order databases. A failure during replication or order recording may leave replicas inconsistent or inventory changed without a corresponding order. Ambiguous write failures cause the Frontend to block affected books until manual verification and recovery.
- Replication and cache consistency are designed for normal operation through the single Frontend. There is no automatic replica failover, reconciliation, or recovery protocol after a partial write failure.
- The Frontend is a single point of failure. Its cache is in memory and is lost on restart.
- The application uses Flask's development server and SQLite for educational purposes. It does not include authentication, payment processing, or a graphical storefront; administrative and coordination endpoints are not authenticated.
- Future improvements could include durable replication logs, idempotent order requests, transactional recovery, health-aware routing, bounded cache eviction, and a production WSGI server.
