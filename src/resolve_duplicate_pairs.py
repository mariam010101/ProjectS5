from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data/processed"
REPORT_DIR = BASE_DIR / "reports/statistics"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    DATA_DIR / "berlin_apartment_candidates.csv",
    dtype={"listing_id": str, "postal_code": str}
)

if df["listing_id"].duplicated().any():
    raise ValueError("Unexpected duplicate listing IDs")

# Each listing starts in its own group.
df["property_group_id"] = "listing_" + df["listing_id"]
df["duplicate_status"] = "not_identified"

pairs = [
    ("60691990", "60678271"),
    ("60791154", "60772352"),
    ("60759051", "60746847"),
    ("60867711", "60944464")
]

expected_ids = {item for pair in pairs for item in pair}
missing = expected_ids - set(df["listing_id"])

if missing:
    raise ValueError(f"Expected listings not found: {sorted(missing)}")

for number, pair in enumerate(pairs, start=1):
    mask = df["listing_id"].isin(pair)
    df.loc[mask, "property_group_id"] = f"reviewed_pair_{number}"
    df.loc[mask, "duplicate_status"] = (
        "probable_duplicate" if number < 4
        else "possible_duplicate_unresolved"
    )

# Retain the versions with informative descriptions.
removed_to_kept = {
    "60678271": "60691990",
    "60772352": "60791154"
}

df["retained_listing_id"] = df["listing_id"]
for removed_id, kept_id in removed_to_kept.items():
    df.loc[
        df["listing_id"].eq(removed_id),
        "retained_listing_id"
    ] = kept_id

df["selection_action"] = "keep"
df.loc[
    df["listing_id"].isin(removed_to_kept),
    "selection_action"
] = "exclude_probable_duplicate"

ambiguous_price_ids = ["60759051", "60746847"]
df.loc[
    df["listing_id"].isin(ambiguous_price_ids),
    "selection_action"
] = "hold_for_rent_basis_review"

# Record the explicit warm rent without changing rent_eur.
df["warm_rent_eur_evidence"] = float("nan")
df.loc[
    df["listing_id"].isin(ambiguous_price_ids),
    "warm_rent_eur_evidence"
] = 850.0

df["warm_rent_evidence_source"] = ""
df.loc[
    df["listing_id"].eq("60759051"),
    "warm_rent_evidence_source"
] = "own_title_and_description"
df.loc[
    df["listing_id"].eq("60746847"),
    "warm_rent_evidence_source"
] = "own_title"

selected = df.loc[df["selection_action"].eq("keep")].copy()
excluded = df.loc[~df["selection_action"].eq("keep")].copy()

# Preserve every input row and its decision.
df.to_csv(
    DATA_DIR / "berlin_candidates_with_decisions.csv",
    index=False,
    encoding="utf-8-sig"
)

selected.to_csv(
    DATA_DIR / "berlin_apartment_candidates_dedup.csv",
    index=False,
    encoding="utf-8-sig"
)

excluded.to_csv(
    REPORT_DIR / "duplicate_and_price_exclusions.csv",
    index=False,
    encoding="utf-8-sig"
)

print("INPUT:", len(df))
print("REMAINING CANDIDATES:", len(selected))
print("\nDECISIONS:")
print(df["selection_action"].value_counts().to_string())

print("\nUNRESOLVED DUPLICATE ROWS RETAINED:")
print(
    selected.loc[
        selected["duplicate_status"].eq("possible_duplicate_unresolved"),
        ["listing_id", "property_group_id", "title"]
    ].to_string(index=False)
)

print("\nOriginal files unchanged.")