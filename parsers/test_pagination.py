
import requests
from bs4 import BeautifulSoup
from pathlib import Path
import time

BASE_URL = (
    "https://www.immosuchmaschine.de/b/berlin/wohnung-mieten"
)

HEADERS = {
    "User-Agent": "RentalPriceEstimatorResearch/1.0"
}

OUTPUT_DIR = Path("data/raw/pagination_test")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

all_ids = set()
total_cards = 0

for page in range(1, 4):

    print("\n" + "=" * 60)
    print("PAGE:", page)

    params = {"site": page} if page > 1 else {}

    response = requests.get(
        BASE_URL,
        params=params,
        headers=HEADERS,
        timeout=30
    )

    print("HTTP Status:", response.status_code)
    print("URL:", response.url)

    if response.status_code != 200:
        print("Request failed. Stopping.")
        break

    soup = BeautifulSoup(response.content, "lxml")

    cards = soup.select("li.block_item")

    if not cards:
        print("No listings found. Stopping.")
        break

    ids = {
        card["id"].removeprefix("item_")
        for card in cards
        if card.get("id")
    }

    duplicates = ids.intersection(all_ids)
    new_ids = ids.difference(all_ids)

    print("Listings found:", len(cards))
    print("New IDs:", len(new_ids))
    print("Repeated IDs:", len(duplicates))
    print("Listing IDs:", sorted(ids))

    all_ids.update(ids)
    total_cards += len(cards)

    output = OUTPUT_DIR / f"berlin_page_{page}.html"
    output.write_bytes(response.content)

    print("HTML saved:", output)

    if not new_ids:
        print("No new listings. Stopping.")
        break

    if page < 3:
        time.sleep(5)

print("\n" + "=" * 60)
print("PAGINATION TEST RESULTS")
print("Total listings:", total_cards)
print("Unique listing IDs:", len(all_ids))
