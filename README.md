# Bazar.com — Multi-Tier Online Bookstore

**Distributed and Operating Systems | Fall 2026 | Lab 1**

Bazar.com is a small distributed online bookstore built with **Python, Flask, SQLite, and Docker Compose**. It consists of three independent HTTP REST services for searching books, viewing book details, and purchasing books while keeping inventory and order data in persistent SQLite databases.

## Architecture

```text
                     Client (browser / curl / Python)
                                  |
                                  v
                        Frontend Service
                     localhost:5100 (public)
                         /           \
                        v             v
                 Catalog Service   Order Service
                   port 5001         port 5002
                       |                |
                  catalog.db        orders.db
                       ^                |
                       |________________|
                        HTTP API calls
```

- **Frontend:** Public API gateway. Forwards requests to the relevant backend service.
- **Catalog:** Stores the four-book catalog, supports topic searches and book details, and updates prices and inventory.
- **Order:** Handles purchases, checks availability through the Catalog API, requests an inventory decrement, and records orders.
- **Docker Compose:** Runs the three services as separate containers and provides internal service-name networking and persistent data volumes.

**Port note:** Clients connect to `http://localhost:5100`. Ports `5001` and `5002` are used inside the Docker Compose network and are not published directly to the host by `compose.yaml`.

## Features

- Search books by topic: `distributed systems` or `undergraduate school`.
- Retrieve a book's title, price, and current quantity.
- Buy a book and receive an order ID and remaining stock.
- Update prices and quantities through the internal Catalog REST API.
- Reject purchases when inventory is insufficient (HTTP `409`).
- Preserve catalog and order records across container restarts using SQLite and Docker volumes.
- Handle concurrent HTTP requests, with SQLite write transactions protecting inventory updates.

## Requirements

- Docker Desktop (or Docker Engine) with Docker Compose
- A terminal with `curl` (on Windows PowerShell, use `curl.exe`)
- **Optional:** Python 3 and the `requests` package to run the concurrency test locally

## Run the Project

Open a terminal in the project root (the folder containing `compose.yaml`) and run:

```bash
docker compose up --build -d
docker compose ps
```

Use the public API at **http://localhost:5100**. This project exposes REST endpoints, not a graphical storefront. Visiting `/` returns HTTP `404` because no root route is defined; use the routes below.

To view service logs:

```bash
docker compose logs --tail=100
```

To stop the containers without deleting the stored data:

```bash
docker compose down
```

## REST API

All client-facing endpoints below use `http://localhost:5100`.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/search/<topic>` | Search for books matching a topic |
| `GET` | `/info/<book_id>` | Retrieve a book's details |
| `POST` | `/purchase/<book_id>` | Purchase one copy of a book |

### 1. Search for Books

```bash
curl "http://localhost:5100/search/distributed%20systems"
curl "http://localhost:5100/search/undergraduate%20school"
```

Returns a JSON list of matching books containing their IDs and titles.

### 2. View Book Information

```bash
curl "http://localhost:5100/info/2"
```

Example response (the quantity may change after purchases):

```json
{"title":"RPCs for Noobs","quantity":5,"price":50.0}
```

### 3. Purchase a Book

```bash
curl -X POST "http://localhost:5100/purchase/2"
```

A successful purchase returns HTTP `200` and JSON containing a success message, order ID, book title, and remaining stock. If there is insufficient stock, the API returns HTTP `409`.

### 4. Update Book Price or Stock (Internal Catalog API)

The Catalog service supports `PATCH /update/<book_id>` with the JSON fields:

- `quantity_change`: integer; a positive value adds stock, a negative value removes stock.
- `price`: nonnegative number.

For example, this command runs **inside** the Catalog container, where port `5001` is available:

```bash
docker compose exec catalog python -c "import requests; print(requests.patch('http://localhost:5001/update/2', json={'quantity_change': 3, 'price': 45}).json())"
```

The public Frontend API does **not** expose this administration endpoint.

## Initial Book Catalog

| ID | Title | Topic | Price | Quantity |
|---:|---|---|---:|---:|
| 1 | How to get a good grade in DOS in 40 minutes a day | distributed systems | 40 | 10 |
| 2 | RPCs for Noobs | distributed systems | 50 | 5 |
| 3 | Xen and the Art of Surviving Undergraduate School | undergraduate school | 30 | 8 |
| 4 | Cooking for the Impatient Undergrad | undergraduate school | 20 | 12 |

These are the **initial** values for a newly created database. Existing Docker volumes retain later purchases and updates.

## Testing

### Functional Tests

Use the API examples above to test search, book information, and purchases. Recorded test results are in `docs/test_results.txt`, and recorded container logs are in `docs/docker_logs.txt`.

### Concurrent Purchase Test

The project includes `docs/test_concurrent.py`, which sends six simultaneous purchase requests for book ID `2`:

```bash
python -m pip install requests
python docs/test_concurrent.py
```

**Important:** The test performs real purchases and modifies persistent inventory. Its results depend on the stock available when it runs. In the recorded test, starting with four copies yielded **four successful purchases (HTTP 200), two rejected purchases (HTTP 409), and zero copies remaining**.

### Persistence Test

1. Query `http://localhost:5100/info/2` and note the current quantity.
2. Restart the containers without deleting volumes:

   ```bash
   docker compose down
   docker compose up -d
   ```

3. Query the same endpoint again; the previously saved quantity should remain unchanged.

Avoid `docker compose down -v` when you want to preserve data: `-v` removes the Compose-managed volumes.

## Project Structure

```text
bazar-com/
├── catalog/
│   └── app.py              # Catalog API and inventory database logic
├── frontend/
│   └── app.py              # Public REST gateway
├── order/
│   └── app.py              # Purchase workflow and order records
├── docs/                   # Tests, recorded results, and logs
│   ├── test_concurrent.py
│   ├── test_results.txt
│   └── docker_logs.txt
├── Dockerfile
├── compose.yaml
├── requirements.txt
├── .dockerignore
└── README.md
```

Local virtual environments (`.venv/`), Python cache files, and runtime SQLite (`.db`) files should not be committed to Git. The running containers use Docker volumes for database persistence.

## Known Limitations

- Inventory and orders are stored in **separate services/databases**, so updates are not one atomic distributed transaction. A failure between an inventory change and order recording requires careful recovery or compensation.
- The application uses Flask's development server; it is intended for a course lab, not production deployment.
- There is no authentication, payment processing, or graphical storefront.
- SQLite is appropriate for this small lab, but is not designed to serve as a high-scale distributed inventory database.
