
import requests
from concurrent.futures import ThreadPoolExecutor

URL = "http://127.0.0.1:5100/purchase/2"


def buy_book(user_id):
    try:
        response = requests.post(URL, timeout=15)

        print(
            f"User {user_id}: Status {response.status_code}"
        )

        return response.status_code

    except requests.RequestException as error:
        print(f"User {user_id}: Error {error}")
        return None


# Simulate 6 users buying at the same time
with ThreadPoolExecutor(max_workers=6) as executor:
    results = list(executor.map(buy_book, range(1, 7)))

print("\nSuccessful purchases:", results.count(200))
print("Failed (Out of stock):", results.count(409))

# Check remaining stock
response = requests.get(
    "http://127.0.0.1:5100/info/2",
    timeout=15
)

print("Final stock:", response.json()["quantity"])
