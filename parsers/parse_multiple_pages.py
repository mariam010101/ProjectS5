
from bs4 import BeautifulSoup
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urljoin
import pandas as pd
import re

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_DIR = BASE_DIR / "data/raw/pagination_test"

OUTPUT_FILE = (
    BASE_DIR / "data/processed/berlin_listings_multi.csv"
)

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


def parse_card(card, page):

    listing_id = card.get(
        "id", ""
    ).removeprefix("item_")

    title = get_text(card, ".data_title")

    street, postal_code, locality = parse_address(
        get_text(card, ".data_zipcity")
    )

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

    source_element = card.select_one(
        ".data_title [data-site]"
    )

    source = None

    if source_element:
        source = source_element.get("data-site")

    url = None

    for link in card.select(
        ".data_title a[href], a.objectLink[href]"
    ):
        href = link.get("href")

        if href and not href.startswith(
            ("javascript:", "#")
        ):
            url = urljoin(BASE_URL, href)

            if not source:
                source = link.get("data-site")

            break

    description = card.select_one(".data_desc")

    if description:
        for element in description.select(
            ".show_more, .show_less"
        ):
            element.decompose()

        description = description.get_text(
            " ", strip=True
        )

    return {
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
        "parsed_at": datetime.now(timezone.utc).isoformat(),
        "page_number": page
    }


# Process all HTML files

files = sorted(
    INPUT_DIR.glob("berlin_page_*.html"),
    key=lambda f: int(f.stem.split("_")[-1])
)

assert files, "No HTML files found"

records = []
total_cards = 0

for file in files:

    page = int(file.stem.split("_")[-1])

    soup = BeautifulSoup(
        file.read_bytes(),
        "lxml"
    )

    cards = soup.select("li.block_item")

    print("\nProcessing:", file.name)
    print("Page:", page)
    print("Cards found:", len(cards))

    total_cards += len(cards)

    for card in cards:
        record = parse_card(card, page)
        records.append(record)


# DataFrame

df = pd.DataFrame(records)

assert total_cards > 0, "No listings found"

assert len(records) == total_cards, (
    "Record count does not match card count"
)

assert df["listing_id"].notna().all(), (
    "Missing listing IDs"
)

print("\nBEFORE DEDUPLICATION:", df.shape)

duplicates = df.duplicated(
    subset=["listing_id"]
).sum()

print("Duplicate IDs:", duplicates)

df = df.drop_duplicates(
    subset=["listing_id"],
    keep="first"
).reset_index(drop=True)


# Save dataset

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)

df.to_csv(
    OUTPUT_FILE,
    index=False,
    encoding="utf-8-sig"
)


# Quality report

print("\nFINAL DATASET SHAPE:", df.shape)

print("\nDATASET PREVIEW:")

print(df[[
    "listing_id",
    "locality",
    "rent_eur",
    "area_m2",
    "rooms",
    "price_per_m2",
    "page_number"
]].to_string(index=False))

print("\nMISSING VALUES:")
print(df.isna().sum())

print("\nLISTINGS BY PAGE:")
print(df["page_number"].value_counts().sort_index())

print("\nLISTINGS BY SOURCE:")
print(df["source"].value_counts(dropna=False))

print("\nDESCRIPTIVE STATISTICS:")

print(df[[
    "rent_eur",
    "area_m2",
    "rooms",
    "price_per_m2"
]].describe().round(2))

print("\nCSV saved:", OUTPUT_FILE)
