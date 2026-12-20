
from bs4 import BeautifulSoup
from pathlib import Path
import pandas as pd

HTML_FILE = Path("data/raw/berlin_listings_test.html")

soup = BeautifulSoup(
    HTML_FILE.read_bytes(),
    "lxml"
)

cards = soup.select(".block_item")

print("Total cards:", len(cards))

records = []

for i, card in enumerate(cards, start=1):

    title = card.select_one("h3")

    record = {
        "sample_id": i,
        "city": "Berlin",
        "country": "Germany",
        "title": title.get_text(" ", strip=True) if title else None,
        "raw_text": card.get_text(" ", strip=True)
    }

    records.append(record)

    print("\n" + "=" * 60)
    print("LISTING:", i)
    print(record["raw_text"])

df = pd.DataFrame(records)

df.to_csv(
    "data/raw/berlin_sample.csv",
    index=False,
    encoding="utf-8-sig"
)

if cards:
    Path("data/raw/sample_card.html").write_text(
        cards[0].prettify(),
        encoding="utf-8"
    )

print("\nDATASET SHAPE:", df.shape)
print("\nDATASET PREVIEW:")
print(df[["sample_id", "city", "title"]].to_string(index=False))

print("\nCSV saved: data/raw/berlin_sample.csv")
