from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"

df = pd.read_csv(
    DATA / "berlin_apartment_candidates.csv",
    dtype={"listing_id": str, "postal_code": str}
)

assert df["listing_id"].is_unique

df["property_group_id"] = (
    "listing_" + df["listing_id"]
)

df["duplicate_status"] = "not_identified"
df["retained_listing_id"] = df["listing_id"]
df["selection_action"] = "keep"
df["warm_rent_eur_evidence"] = float("nan")
df["warm_rent_evidence_source"] = ""

for col in ["title", "street"]:

    normalized = (
        df[col].fillna("")
        .str.normalize("NFKC")
        .str.casefold()
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )

    work = df.assign(normalized=normalized)

    keys = [
        "normalized", "postal_code",
        "rent_eur", "area_m2", "rooms"
    ]

    mask = (
        work["normalized"].ne("")
        & work.duplicated(keys, keep=False)
    )

    df.loc[mask, "duplicate_status"] = (
        "possible_duplicate_unresolved"
    )

# Preserve historical review cases conservatively.
historical_review = [
    "60691990", "60678271",
    "60791154", "60772352",
    "60759051", "60746847"
]

mask = df["listing_id"].isin(historical_review)

df.loc[mask, "selection_action"] = (
    "hold_for_historical_review"
)

selected = df.loc[
    df["selection_action"].eq("keep")
].copy()

df.to_csv(
    DATA / "berlin_candidates_with_decisions.csv",
    index=False
)

selected.to_csv(
    DATA / "berlin_apartment_candidates_dedup.csv",
    index=False
)

df.loc[
    df["duplicate_status"].ne("not_identified")
    | df["selection_action"].ne("keep")
].to_csv(
    ROOT / "reports/automation/duplicate_review.csv",
    index=False
)

print("Input:", len(df))
print("Selected:", len(selected))
print("Historical review:", int(mask.sum()))
