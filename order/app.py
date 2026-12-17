import secrets

from flask import Flask, jsonify, request
import requests
import sqlite3
import os
from pathlib import Path

app = Flask(__name__)

CATALOG_URL = os.environ.get(
    "CATALOG_URL", "http://127.0.0.1:5001"
)

DB = Path(os.getenv(
    "DB_PATH",
    str(Path(__file__).with_name("orders.db"))
))


# Create the orders database
def init_db():
    conn = sqlite3.connect(DB)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY,
            book_id INTEGER,
            title TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


# Both replicas store the same ID and timestamp.
@app.put("/replicate")
def replicate():
    with sqlite3.connect(DB) as db:
        db.execute("INSERT INTO orders VALUES (?, ?, ?, ?)", request.get_json())
    return {}


# Purchase a book
@app.post("/purchase/<int:item_id>")
def purchase(item_id):
    try:
        # Step 1: Ask Catalog about the book
        response = requests.get(
            f"{CATALOG_URL}/info/{item_id}",
            timeout=5
        )

        if response.status_code == 404:
            return jsonify({"error": "Book not found"}), 404

        if response.status_code != 200:
            return jsonify({"error": "Catalog error"}), 502

        book = response.json()

        # Step 2: Check stock
        if book["quantity"] <= 0:
            return jsonify({"error": "Out of stock"}), 409

        # Step 3: Decrease stock by 1
        update = requests.patch(
            f"{CATALOG_URL}/update/{item_id}",
            json={"quantity_change": -1},
            timeout=9
        )

        if update.status_code == 409:
            return jsonify({"error": "Out of stock"}), 409

        if update.status_code != 200:
            return jsonify({"error": "Update failed"}), 502

        # Stage the local insert before contacting the peer. A failed
        # insert must restore stock without creating a remote order.
        try:
            with sqlite3.connect(DB) as conn:
                order_id = secrets.randbits(62) + 1
                stamp = conn.execute("SELECT CURRENT_TIMESTAMP").fetchone()[0]
                row = [order_id, item_id, book["title"], stamp]
                conn.execute("INSERT INTO orders VALUES (?, ?, ?, ?)", row)
                requests.put(os.environ["PEER"] + "/replicate", json=row, timeout=4).raise_for_status()
        except (sqlite3.Error, requests.RequestException):
            # Restore inventory if saving the order fails
            try:
                restore = requests.patch(
                    f"{CATALOG_URL}/update/{item_id}",
                    json={"quantity_change": 1},
                    timeout=5
                )
                restore.raise_for_status()
            except requests.RequestException:
                app.logger.exception(
                    "Inventory restoration failed for book %s",
                    item_id
                )

            return jsonify({
                "error": "Order could not be saved"
            }), 500


        # Step 5: Print success message
        print(f"bought book {book['title']}", flush=True)

        return jsonify({
            "message": "Purchase successful",
            "order_id": order_id,
            "book": book["title"],
            "remaining_stock": update.json()["quantity"]
        }), 200

    except requests.RequestException:
        return jsonify({
            "error": "Backend synchronization failed"
        }), 503


if __name__ == "__main__":
    init_db()
    app.run(host=os.getenv("HOST","127.0.0.1"), port=int(os.getenv("PORT",5002)), threaded=True)
