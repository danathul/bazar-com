
import unittest
from unittest.mock import patch, MagicMock
import sqlite3
from order.app import app


class InventoryRecoveryTest(unittest.TestCase):

    @patch("order.app.sqlite3.connect")
    @patch("order.app.requests.patch")
    @patch("order.app.requests.get")
    def test_restore_inventory(self, mock_get, mock_patch, mock_db):

        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {
            "title": "Test Book",
            "quantity": 5
        }

        mock_patch.return_value.status_code = 200
        mock_patch.return_value.json.return_value = {
            "quantity": 4
        }

        mock_db.side_effect = sqlite3.OperationalError(
            "Simulated database failure"
        )

        client = app.test_client()
        response = client.post("/purchase/1")

        self.assertEqual(response.status_code, 500)
        self.assertEqual(mock_patch.call_count, 2)
        self.assertEqual(
            mock_patch.call_args.kwargs["json"],
            {"quantity_change": 1}
        )

        print("PASS: Inventory restoration attempted")


if __name__ == "__main__":
    unittest.main()
