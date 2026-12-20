from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data/processed"

df = pd.read_csv(
    DATA_DIR / "berlin_listings_flagged.csv",
    dtype={"listing_id": str, "postal_code": str}
)

# Read saved flags consistently.
flag_columns = [
    "flag_exchange", "flag_room", "flag_wanted",
    "flag_temporary", "flag_commercial"
]

for column in flag_columns:
    df[column] = (
        df[column].astype(str).str.lower().eq("true")
    )

# Keep the original broad keyword flag as audit evidence.
df["flag_wanted_keyword"] = df["flag_wanted"]
df = df.drop(columns=["flag_wanted"])

# Additional room listings reviewed using their titles/descriptions.
additional_rooms = {"61041604", "60854204", "60990769"}
df.loc[df["listing_id"].isin(additional_rooms), "flag_room"] = True

# Explicit review decisions; do not invent corrected values.
manual_review = {
    "60970488": "possible_housing_request_and_conflicting_details",
    "61028196": "rent_in_title_differs_from_price_field",
    "60990769": "rent_in_title_differs_from_price_field",
    "61002132": "ambiguous_question_in_title",
    "60823851": "ambiguous_title_requires_description_review"
}

df["manual_review_reason"] = (
    df["listing_id"].map(manual_review).fillna("")
)

reasons = [[] for _ in range(len(df))]


def add_reason(mask, reason):
    for position, matched in enumerate(mask.fillna(False)):
        if matched:
            reasons[position].append(reason)


add_reason(df["flag_exchange"], "exchange_listing")
add_reason(df["flag_room"], "room_listing")
add_reason(df["flag_commercial"], "mixed_or_commercial_use_review")
add_reason(df["manual_review_reason"].ne(""), "manual_review")

# Basic numerical requirements for a usable price/area comparison.
for column in ["rent_eur", "area_m2"]:
    add_reason(df[column].isna(), f"missing_{column}")
    add_reason(df[column].le(0), f"nonpositive_{column}")

# Missing rooms are flagged, not automatically filled or excluded.
df["rooms_missing"] = df["rooms"].isna()
add_reason(df["rooms"].le(0), "nonpositive_rooms")

df["holdout_reason"] = ["; ".join(items) for items in reasons]
df["candidate_for_analysis"] = df["holdout_reason"].eq("")

# Replace the old broad review indicator.
df["category_needs_review"] = (
    df["flag_commercial"] | df["manual_review_reason"].ne("")
)

candidates = df.loc[df["candidate_for_analysis"]].copy()
held_out = df.loc[~df["candidate_for_analysis"]].copy()

outputs = {
    "berlin_listings_reviewed.csv": df,
    "berlin_apartment_candidates.csv": candidates,
    "berlin_listings_held_out.csv": held_out
}

for filename, table in outputs.items():
    table.to_csv(
        DATA_DIR / filename,
        index=False,
        encoding="utf-8-sig"
    )

print("ALL LISTINGS:", len(df))
print("PRELIMINARY CANDIDATES:", len(candidates))
print("HELD OUT:", len(held_out))

print("\nHOLDOUT REASONS — COUNTS MAY OVERLAP:")
print(
    held_out["holdout_reason"]
    .str.split("; ")
    .explode()
    .value_counts()
    .to_string()
)

print("\nTEMPORARY RENTAL FLAGS AMONG CANDIDATES:",
      int(candidates["flag_temporary"].sum()))

print("\nMISSING VALUES AMONG CANDIDATES:")
print(
    candidates[["rent_eur", "area_m2", "rooms", "street"]]
    .isna().sum()
)

print("\nAll 2000 records preserved in berlin_listings_reviewed.csv")