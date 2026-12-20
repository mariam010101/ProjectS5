from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_FILE = BASE_DIR / "data/processed/berlin_listings_full.csv"
OUTPUT_FILE = BASE_DIR / "data/processed/berlin_listings_numeric_checked.csv"

df = pd.read_csv(
    INPUT_FILE,
    dtype={"listing_id": str, "postal_code": str}
)

# Preserve extracted values for comparison.
df["area_m2_original"] = df["area_m2"]
df["price_per_m2_original"] = df["price_per_m2"]

# These two cases were inspected in the saved HTML.
suspect_ids = ["61024681", "61001116"]
suspect = df["listing_id"].isin(suspect_ids)

df["area_needs_review"] = suspect

# Do not invent a replacement area.
df.loc[suspect, "area_m2"] = float("nan")

# Recalculate only where rent and area are valid.
valid = (
    df["rent_eur"].notna()
    & df["rent_eur"].gt(0)
    & df["area_m2"].notna()
    & df["area_m2"].gt(0)
)

df["price_per_m2"] = float("nan")
df.loc[valid, "price_per_m2"] = (
    df.loc[valid, "rent_eur"] / df.loc[valid, "area_m2"]
).round(2)

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

print("Total listings:", len(df))
print("Areas requiring review:", int(suspect.sum()))

print("\nAREA STATISTICS — BEFORE / AFTER:")
print(pd.DataFrame({
    "before": df["area_m2_original"].describe(),
    "after": df["area_m2"].describe()
}).round(2))

print("\nMISSING VALUES:")
print(df[["rent_eur", "area_m2", "rooms", "price_per_m2"]].isna().sum())

print("\nSaved:", OUTPUT_FILE)
print("Original CSV unchanged.")