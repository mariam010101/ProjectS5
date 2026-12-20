from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_FILE = (
    BASE_DIR / "data/processed/berlin_listings_numeric_checked.csv"
)
OUTPUT_FILE = (
    BASE_DIR / "data/processed/berlin_listings_flagged.csv"
)
REPORT_DIR = BASE_DIR / "reports/statistics"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    INPUT_FILE,
    dtype={"listing_id": str, "postal_code": str}
)

# Inspect titles first: descriptions may mention unrelated categories.
titles = df["title"].fillna("").str.casefold()

patterns = {
    "flag_exchange": (
        r"\btauschwohnung\b|\bwohnungstausch\b|\btauschgesuch\b"
    ),
    "flag_room": (
        r"\bwg[\s-]*zimmer\b|\bzimmer\s+in\s+(?:einer\s+)?wg\b"
        r"|\bstudenten[\s-]*zimmer\b|\bmöbliertes\s+zimmer\b"
        r"|\baltbau[\s-]*zimmer\b|\bzimmer\s+in\s+"
        r"(?:einem\s+)?einfamilienhaus\b"
    ),
    "flag_wanted": (
        r"\bwohnungsgesuch\b|\bsuche\b|\bsuchen\b|\bgesucht\b"
    ),
    "flag_temporary": (
        r"\bzwischenmiete\b|\bbefristet\b|\bauf\s+zeit\b"
        r"|\bkurzzeitmiete\b"
    ),
    "flag_commercial": (
        r"\bgewerbe\b|\bgewerbefläche\b|\bpraxis\b|\bbüro\b"
    )
}

for column, pattern in patterns.items():
    df[column] = titles.str.contains(
        pattern, regex=True, na=False
    )

flag_columns = list(patterns)
df["category_needs_review"] = df[flag_columns].any(axis=1)

# These are review flags, not confirmed property categories.
df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

review = df.loc[df["category_needs_review"]].copy()
review.to_csv(
    REPORT_DIR / "category_review.csv",
    index=False,
    encoding="utf-8-sig"
)

print("TOTAL LISTINGS:", len(df))
print("\nFLAGS:")
print(df[flag_columns].sum().to_string())

print("\nLISTINGS WITH AT LEAST ONE FLAG:", len(review))
print("LISTINGS WITHOUT MATCHED KEYWORDS:", len(df) - len(review))

for column in flag_columns:
    print("\n" + "=" * 60)
    print(column)
    print(
        df.loc[
            df[column],
            ["listing_id", "title", "rent_eur", "area_m2"]
        ].head(10).to_string(index=False)
    )

print("\nSaved:", OUTPUT_FILE)
print("Review file:", REPORT_DIR / "category_review.csv")
print("No listings removed.")