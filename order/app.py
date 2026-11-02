
from flask import Flask, jsonify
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
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER,
            title TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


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
            timeout=5
        )

        if update.status_code == 409:
            return jsonify({"error": "Out of stock"}), 409

        if update.status_code != 200:
            return jsonify({"error": "Update failed"}), 502

        # Step 4: Save the order
        try:
            with sqlite3.connect(DB) as conn:
                cursor = conn.execute(
                    "INSERT INTO orders (book_id, title) VALUES (?, ?)",
                    (item_id, book["title"])
                )
                order_id = cursor.lastrowid

        except sqlite3.Error:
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
            "error": "Catalog service unavailable"
        }), 503


# Initialize database when the application starts
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, threaded=True)
