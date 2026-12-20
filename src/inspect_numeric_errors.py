from pathlib import Path
from bs4 import BeautifulSoup
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
HTML_DIR = BASE_DIR / "data/raw/berlin_full"

df = pd.read_csv(
    BASE_DIR / "data/processed/berlin_listings_full.csv",
    dtype={"listing_id": str, "postal_code": str}
)

suspects = df[df["area_m2"] > 500]

print("Suspicious areas:", len(suspects))

for _, row in suspects.iterrows():
    listing_id = row["listing_id"]
    page = int(row["page_number"])
    html_file = HTML_DIR / f"berlin_page_{page}.html"

    print("\n" + "=" * 60)
    print("ID:", listing_id)
    print("Title:", row["title"])
    print("Parsed area:", row["area_m2"])

    if not html_file.exists():
        print("HTML file not found:", html_file)
        continue

    soup = BeautifulSoup(html_file.read_bytes(), "lxml")
    card = soup.find(id=f"item_{listing_id}")

    if card is None:
        print("Card not found")
        continue

    for label, selector in {
        "Original rent": ".data_price dd",
        "Original area": ".data_size dd",
        "Original rooms": ".data_rooms dd",
        "Original price/m²": ".data_price_m2",
        "Description": ".data_desc"
    }.items():
        element = card.select_one(selector)
        text = element.get_text(" ", strip=True) if element else None
        print(f"{label}: {text}")

    print("Area HTML:", card.select_one(".data_size"))

print("\nInspection complete. Dataset unchanged.")