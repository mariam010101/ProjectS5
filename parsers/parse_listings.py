
from bs4 import BeautifulSoup
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urljoin
import pandas as pd
import re

BASE_DIR = Path(__file__).resolve().parents[1]

HTML_FILE = BASE_DIR / "data/raw/berlin_listings_test.html"
OUTPUT_FILE = BASE_DIR / "data/processed/berlin_listings.csv"

BASE_URL = "https://www.immosuchmaschine.de"


def get_text(card, selector):
    element = card.select_one(selector)

    if element:
        return element.get_text(" ", strip=True)

    return None


def parse_number(text):
    if not text:
        return None

    match = re.search(r"\d[\d.]*(?:,\d+)?", text)

    if match:
        number = match.group()
        number = number.replace(".", "").replace(",", ".")
        return float(number)

    return None


def parse_address(text):
    if not text:
        return None, None, None

    address = text.split("•")[0].strip()

    match = re.search(r"\b(\d{5})\s+(.+)$", address)

    if match:
        postal_code = match.group(1)
        locality = match.group(2).strip()
        street = address[:match.start()].strip(" ,")

        return street or None, postal_code, locality

    return None, None, None


soup = BeautifulSoup(HTML_FILE.read_bytes(), "lxml")

cards = soup.select("li.block_item")

records = []

print("HTML cards found:", len(cards))

for card in cards:

    listing_id = card.get("id", "").removeprefix("item_")

    title = get_text(card, ".data_title")
    address = get_text(card, ".data_zipcity")

    street, postal_code, locality = parse_address(address)

    rent = parse_number(
        get_text(card, ".data_price dd")
    )

    area = parse_number(
        get_text(card, ".data_size dd")
    )

    rooms = parse_number(
        get_text(card, ".data_rooms dd")
    )

    price_per_m2 = None

    if rent is not None and area is not None and area > 0:
        price_per_m2 = round(rent / area, 2)

    # Extract source

    source_element = card.select_one(
        ".data_title [data-site]"
    )

    source = None

    if source_element:
        source = source_element.get("data-site")

    # Extract URL

    link = card.select_one(".data_title a[href]")

    if link is None:
        link = card.select_one("a.objectLink[href]")

    url = None

    if link:
        href = link.get("href")

        if href and not href.startswith(("javascript:", "#")):
            url = urljoin(BASE_URL, href)

        if not source:
            source = link.get("data-site")

    # Extract description

    description = card.select_one(".data_desc")

    if description:
        for element in description.select(
            ".show_more, .show_less"
        ):
            element.decompose()

        description = description.get_text(
            " ", strip=True
        )

    # Create record

    record = {
        "listing_id": listing_id or None,
        "country": "Germany",
        "city": "Berlin",
        "locality": locality,
        "postal_code": postal_code,
        "street": street,
        "title": title,
        "rent_eur": rent,
        "rent_label": get_text(card, ".data_price dt"),
        "rent_type": "unknown",
        "area_m2": area,
        "rooms": rooms,
        "price_per_m2": price_per_m2,
        "description": description,
        "source": source,
        "url": url,
        "published_raw": get_text(card, ".data_created"),
        "parsed_at": datetime.now(timezone.utc).isoformat()
    }

    records.append(record)

    print("Parsed listing:", listing_id)


# Create DataFrame

df = pd.DataFrame(records)

print("\nHTML cards:", len(cards))
print("Extracted records:", len(records))

# Data validation

assert len(cards) > 0, "No HTML cards found"

assert len(records) == len(cards), \
    "Number of records does not match HTML cards"

# Save CSV

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

df.to_csv(
    OUTPUT_FILE,
    index=False,
    encoding="utf-8-sig"
)

print("\nDATASET SHAPE:", df.shape)

print("\nDATASET PREVIEW:")

print(df[[
    "listing_id",
    "locality",
    "rent_eur",
    "area_m2",
    "rooms",
    "price_per_m2",
    "source"
]].to_string(index=False))

print("\nMISSING VALUES:")
print(df.isna().sum())

print("\nDATA TYPES:")
print(df.dtypes)

print("\nDESCRIPTIVE STATISTICS:")

print(df[[
    "rent_eur",
    "area_m2",
    "rooms",
    "price_per_m2"
]].describe().round(2))

print("\nCSV saved:", OUTPUT_FILE)
