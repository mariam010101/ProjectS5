from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    BASE_DIR / "data/processed/berlin_listings_flagged.csv",
    dtype={"listing_id": str, "postal_code": str}
)

# Works whether the CSV column is read as booleans or strings.
wanted = (
    df["flag_wanted"].astype(str).str.lower().eq("true")
)

print("\nALL WANTED CANDIDATES:")

for row in df.loc[wanted].itertuples(index=False):
    print(f"\n{row.listing_id} | {row.title}")

# Cases identified during the earlier audit.
review_ids = [
    "60970488",  # Possibly a housing request
    "61041604",  # Possible room: "18m WG"
    "60854204",  # Possible room: "1 zimmer WG"
    "60990769",  # Possible room: "Zimmer 20qm"
    "61028196",  # Price in title differs from price field
]

print("\n" + "=" * 60)
print("ADDITIONAL CASES:")

for row in df.loc[df["listing_id"].isin(review_ids)].itertuples(
    index=False
):
    print(f"\nID: {row.listing_id}")
    print("Title:", row.title)
    print("Rent:", row.rent_eur)
    print("Area:", row.area_m2)
    print("Description:", row.description)

print("\nReview complete. No files changed.")