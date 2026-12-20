from pathlib import Path
from datetime import datetime, timezone
import argparse
import shutil
import json
import os
import portalocker

ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser()
parser.add_argument("--workspace", required=True, type=Path)
parser.add_argument("--dry-run", action="store_true")
args = parser.parse_args()

WORK = args.workspace.resolve()

stamp = datetime.now(timezone.utc).strftime(
    "%Y%m%dT%H%M%S%fZ"
)

BACKUP = ROOT / "data" / "backups" / stamp

directories = [
    "data/raw/berlin_full",
    "data/processed",
    "data/prepared_v1",
    "data/inventory",
    "data/geo",
    "data/features",
    "models",
    "ontology",
    "reports/figures",
    "reports/geo",
    "reports/ontology",
    "reports/ml",
    "reports/metrics",
    "reports/valuation",
    "reports/market"
]

required_files = [
    "models/best_rent_model.joblib",
    "models/model_metadata.json",
    "data/features/listings_valuated.csv",
    "data/inventory/inventory.csv",
    "reports/market/market_summary.json",
    "reports/metrics/best_model_metrics.json",
    "reports/valuation/valuation_summary.json"
]

for name in required_files:

    path = WORK / name

    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(
            f"Missing or empty required file: {path}"
        )

for name in directories:

    if not (WORK / name).is_dir():
        raise RuntimeError(
            f"Missing directory: {name}"
        )

metrics = json.loads(
    (WORK / "reports/metrics/best_model_metrics.json")
    .read_text()
)

market = json.loads(
    (WORK / "reports/market/market_summary.json")
    .read_text()
)

assert metrics["r2"] >= 0.5
assert metrics["mae"] <= 400
assert market["district_count"] == 12
assert market["total_listings"] >= 1000

print("Publication validation passed")

if args.dry_run:

    for name in directories:
        print(f"WOULD PUBLISH: {name}")

    print("DRY RUN PASSED — no files modified")
    raise SystemExit(0)

publication_lock = (
    ROOT / "automation/.publication.lock"
).open("a+")

portalocker.lock(publication_lock, portalocker.LOCK_EX)

staged = {}
published = []
backed_up = []

try:

    # Prepare all files before changing production.

    for name in directories:

        target = ROOT / name

        temporary = target.parent / (
            target.name + ".staged_" + stamp
        )

        target.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        staged[name] = temporary

        shutil.copytree(
            WORK / name,
            temporary
        )

    # Preserve integration testing figures.

    test_figures = ROOT / "reports/figures/testing"

    if test_figures.exists():

        shutil.copytree(
            test_figures,
            staged["reports/figures"] / "testing",
            dirs_exist_ok=True
        )

    # Publish with rollback support.

    for name in directories:

        target = ROOT / name
        backup = BACKUP / name

        if target.exists():

            backup.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            os.replace(target, backup)
            backed_up.append(name)

        os.replace(staged[name], target)
        published.append(name)

        print(f"PUBLISHED: {name}")

    version_file = (
        ROOT / "reports/automation/data_version.json"
    )

    version_file.parent.mkdir(
        parents=True, exist_ok=True
    )

    temporary_version = version_file.with_suffix(".tmp")

    temporary_version.write_text(
        json.dumps({
            "version": stamp,
            "published_at": datetime.now(
                timezone.utc
            ).isoformat()
        }, indent=2)
    )

    os.replace(
        temporary_version,
        version_file
    )

except BaseException:

    print("Publication failed. Restoring previous version.")

    for name in reversed(published):

        target = ROOT / name

        if target.exists():
            shutil.rmtree(target)

    for name in reversed(backed_up):

        backup = BACKUP / name
        target = ROOT / name

        if backup.exists():
            os.replace(backup, target)

    raise

finally:

    for temporary in staged.values():

        if temporary.exists():
            shutil.rmtree(temporary)

portalocker.unlock(publication_lock)

publication_lock.close()

print("PUBLICATION SUCCESSFUL")
print(f"Backup: {BACKUP}")

