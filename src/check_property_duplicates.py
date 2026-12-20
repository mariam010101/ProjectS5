from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    BASE_DIR / "data/processed/berlin_apartment_candidates.csv",
    dtype={"listing_id": str, "postal_code": str}
)

REPORT_DIR = BASE_DIR / "reports/statistics"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def normalize(series):
    return (
        series.fillna("")
        .str.normalize("NFKC")
        .str.casefold()
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )


df["title_normalized"] = normalize(df["title"])
df["street_normalized"] = normalize(df["street"])

# Same title, postcode and numerical characteristics.
title_keys = [
    "title_normalized",
    "postal_code",
    "rent_eur",
    "area_m2",
    "rooms"
]

title_match = (
    df.duplicated(subset=title_keys, keep=False)
    & df["title_normalized"].ne("")
    & df["postal_code"].notna()
)

# Same stated street, postcode and numerical characteristics.
# Even this can describe different apartments in one building.
address_keys = [
    "street_normalized",
    "postal_code",
    "rent_eur",
    "area_m2",
    "rooms"
]

address_match = (
    df.duplicated(subset=address_keys, keep=False)
    & df["street_normalized"].ne("")
    & df["postal_code"].notna()
)

df["duplicate_title_candidate"] = title_match
df["duplicate_address_candidate"] = address_match

suspects = df.loc[title_match | address_match].copy()

suspects = suspects.sort_values(
    ["postal_code", "area_m2", "rent_eur", "title_normalized"]
)

output = REPORT_DIR / "possible_property_duplicates.csv"
suspects.to_csv(output, index=False, encoding="utf-8-sig")

print("TOTAL LISTINGS:", len(df))
print("ROWS WITH MATCHING TITLE AND FEATURES:", int(title_match.sum()))
print("ROWS WITH MATCHING ADDRESS AND FEATURES:", int(address_match.sum()))
print("UNIQUE ROWS REQUIRING REVIEW:", len(suspects))

print("\nFIRST 30 CANDIDATES:")
print(
    suspects[[
        "listing_id",
        "title",
        "postal_code",
        "street",
        "rent_eur",
        "area_m2",
        "rooms",
        "source"
    ]].head(30).to_string(index=False)
)

print("\nReport saved:", output)
print("No listings removed.")