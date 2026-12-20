from pathlib import Path
from datetime import datetime, timezone
import argparse
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser()
parser.add_argument("--input", type=Path, default=
    ROOT / "data/processed/berlin_listings_full.csv")
parser.add_argument("--output", type=Path, default=
    ROOT / "data/inventory")
parser.add_argument("--baseline", action="store_true")
args = parser.parse_args()

args.output.mkdir(parents=True, exist_ok=True)

path = args.output / "inventory.csv"

now = datetime.now(timezone.utc).isoformat()

current = pd.read_csv(
    args.input,
    dtype={"listing_id": str, "postal_code": str}
)

assert len(current) > 0
assert current["listing_id"].notna().all()
assert current["listing_id"].is_unique

current = current.set_index("listing_id")

if path.exists():
    old = pd.read_csv(
        path,
        dtype={"listing_id": str, "postal_code": str}
    ).set_index("listing_id")
else:
    old = pd.DataFrame()

old_ids = set(old.index)
current_ids = set(current.index)

compare_columns = [
    "rent_eur", "area_m2", "rooms",
    "title", "postal_code", "description"
]

rows = []

for listing_id, row in current.iterrows():

    record = row.to_dict()
    record["listing_id"] = listing_id

    if listing_id not in old_ids:
        status = "NEW"
        first_seen = now
    else:
        previous = old.loc[listing_id]

        changed = any(
            str(row.get(col, "")) !=
            str(previous.get(col, ""))
            for col in compare_columns
        )

        status = (
            "UPDATED" if changed else "ACTIVE"
        )

        first_seen = previous["first_seen"]

    record.update({
        "inventory_status": status,
        "first_seen": first_seen,
        "last_seen": now,
        "missing_runs": 0
    })

    rows.append(record)

for listing_id in sorted(old_ids - current_ids):

    record = old.loc[listing_id].to_dict()
    record["listing_id"] = listing_id

    missing = int(record.get("missing_runs", 0))

    if not args.baseline:
        missing += 1

    record["missing_runs"] = missing

    record["inventory_status"] = (
        "INACTIVE" if missing >= 2 else "MISSING"
    )

    rows.append(record)

inventory = pd.DataFrame(rows)

active = inventory.loc[
    inventory["inventory_status"].isin(
        ["NEW", "ACTIVE", "UPDATED"]
    )
].copy()

inventory.to_csv(path, index=False)

active.to_csv(
    args.output / "active_inventory.csv",
    index=False
)

summary = {
    "updated_at": now,
    "observed_listings": len(current),
    "total_inventory": len(inventory),
    "active_inventory": len(active),
    "status_counts": inventory[
        "inventory_status"
    ].value_counts().to_dict()
}

(args.output / "inventory_summary.json").write_text(
    json.dumps(summary, indent=2)
)

print(json.dumps(summary, indent=2))
