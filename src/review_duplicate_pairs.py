from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    BASE_DIR / "data/processed/berlin_apartment_candidates.csv",
    dtype={"listing_id": str, "postal_code": str}
)

pairs = [
    ("60691990", "60678271"),
    ("60791154", "60772352"),
    ("60759051", "60746847"),
    ("60867711", "60944464")
]

for number, pair in enumerate(pairs, start=1):
    print("\n" + "=" * 70)
    print("PAIR:", number)

    for listing_id in pair:
        matches = df.loc[df["listing_id"].eq(listing_id)]

        if matches.empty:
            print("Listing not found:", listing_id)
            continue

        row = matches.iloc[0]

        print("\nID:", listing_id)

        for column in [
            "title", "street", "postal_code",
            "rent_eur", "area_m2", "rooms",
            "source", "url", "description"
        ]:
            print(f"{column}: {row[column]}")

print("\nReview complete. No files changed.")