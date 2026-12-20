
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

DATA_FILE = (
    BASE_DIR / "data/processed/berlin_listings_full.csv"
)

REPORT_DIR = BASE_DIR / "reports/statistics"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    DATA_FILE,
    dtype={
        "listing_id": str,
        "postal_code": str
    }
)

columns = [
    "listing_id",
    "locality",
    "title",
    "rent_eur",
    "area_m2",
    "rooms",
    "price_per_m2",
    "page_number"
]

print("\nDATASET SHAPE:")
print(df.shape)

# 1. Duplicate IDs

print("\nDUPLICATE IDs:")
print(df["listing_id"].duplicated().sum())

# 2. Missing rent

print("\nMISSING RENT:")

missing_rent = df[df["rent_eur"].isna()]

print(
    missing_rent[columns].to_string(index=False)
)

# 3. Missing rooms

print("\nMISSING ROOMS:")

missing_rooms = df[df["rooms"].isna()]

print(
    missing_rooms[columns].to_string(index=False)
)

# 4. Largest apartments

print("\nTOP 15 LARGEST APARTMENTS:")

print(
    df.nlargest(15, "area_m2")[columns]
    .to_string(index=False)
)

# 5. Most expensive apartments

print("\nTOP 10 MOST EXPENSIVE APARTMENTS:")

print(
    df.nlargest(10, "rent_eur")[columns]
    .to_string(index=False)
)

# 6. Lowest price per square meter

print("\nTOP 10 LOWEST PRICE PER M2:")

print(
    df.nsmallest(10, "price_per_m2")[columns]
    .to_string(index=False)
)

# 7. Highest price per square meter

print("\nTOP 10 HIGHEST PRICE PER M2:")

print(
    df.nlargest(10, "price_per_m2")[columns]
    .to_string(index=False)
)

# 8. Rent labels

print("\nRENT LABELS:")

print(
    df["rent_label"].value_counts(dropna=False)
)

# 9. Localities

print("\nTOP 20 LOCALITIES:")

print(
    df["locality"].value_counts().head(20)
)

print("\nNUMBER OF UNIQUE LOCALITIES:")
print(df["locality"].nunique())

# 10. IQR outlier detection

numeric_columns = [
    "rent_eur",
    "area_m2",
    "rooms",
    "price_per_m2"
]

outlier_report = []

for column in numeric_columns:

    q1 = df[column].quantile(0.25)
    q3 = df[column].quantile(0.75)

    iqr = q3 - q1

    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr

    outliers = df[
        (df[column] < lower) |
        (df[column] > upper)
    ]

    outlier_report.append({
        "variable": column,
        "Q1": q1,
        "Q3": q3,
        "IQR": iqr,
        "lower_bound": lower,
        "upper_bound": upper,
        "outlier_count": len(outliers),
        "outlier_percent": len(outliers) / len(df) * 100
    })

report = pd.DataFrame(outlier_report)

print("\nIQR OUTLIER REPORT:")
print(report.round(2).to_string(index=False))

report.to_csv(
    REPORT_DIR / "outlier_report.csv",
    index=False
)

# 11. Save missing value report

missing_report = pd.DataFrame({
    "missing_count": df.isna().sum(),
    "missing_percent": df.isna().mean() * 100
})

missing_report.to_csv(
    REPORT_DIR / "missing_values_full.csv"
)

print("\nAUDIT COMPLETE")
print("Reports saved:", REPORT_DIR)
print("Original dataset was not modified.")
