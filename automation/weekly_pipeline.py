from pathlib import Path
from datetime import datetime, timezone
import argparse
import subprocess
import shutil
import sys
import os
import json
import certifi
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--replay", action="store_true")
    modes.add_argument("--resume", type=Path)
    args = parser.parse_args()

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    run = ROOT / "data/history" / stamp
    work = run / "workspace"

    logs = ROOT / "logs"
    logs.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["SSL_CERT_FILE"] = certifi.where()
    env["REQUESTS_CA_BUNDLE"] = certifi.where()
    env["MPLBACKEND"] = "Agg"
    env["PYTHONUTF8"] = "1"
    env["PYTHONUNBUFFERED"] = "1"

    with (logs / f"weekly_{stamp}.log").open(
        "w", encoding="utf-8"
    ) as log:

        def report(message):
            print(message, flush=True)
            log.write(message + "\n")
            log.flush()

        def execute(script, *arguments):
            report(f"RUNNING: {script}")

            with subprocess.Popen(
                [sys.executable, str(script), *map(str, arguments)],
                cwd=work,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace"
            ) as process:

                for line in process.stdout:
                    report(line.rstrip())

                if process.wait() != 0:
                    raise RuntimeError(f"Failed: {script}")

        def read_json(name):
            return json.loads(
                (work / name).read_text(encoding="utf-8")
            )

        def require(condition, message):
            if not condition:
                raise RuntimeError(message)

        try:
            report(f"WEEKLY PIPELINE STARTED: {stamp}")

            for name in [
                "parsers", "src", "automation",
                "data/raw/berlin_full",
                "data/processed", "data/inventory",
                "data/geo", "models", "ontology",
                "reports/automation"
            ]:
                (work / name).mkdir(
                    parents=True, exist_ok=True
                )

            for name in ["parsers", "src"]:
                shutil.copytree(
                    ROOT / name,
                    work / name,
                    dirs_exist_ok=True
                )

            for name in [
                "resolve_weekly_duplicates.py",
                "update_inventory.py"
            ]:
                shutil.copy2(
                    ROOT / "automation" / name,
                    work / "automation" / name
                )

            for path in (ROOT / "data/geo").glob("*.geojson"):
                shutil.copy2(path, work / "data/geo")

            inventory = ROOT / "data/inventory/inventory.csv"

            if inventory.exists():
                shutil.copy2(
                    inventory, work / "data/inventory"
                )

            report("STEP 1: Collection")

            if args.replay or args.resume:
                source = (
                    args.resume.resolve()
                    if args.resume
                    else ROOT / "data/raw/berlin_full"
                )

                shutil.copytree(
                    source,
                    work / "data/raw/berlin_full",
                    dirs_exist_ok=True
                )
            else:
                execute("parsers/collect_berlin.py")

            report("STEP 2: Parse HTML")
            execute("parsers/parse_full_dataset.py")

            report("STEP 3: Validate collection")

            df = pd.read_csv(
                work / "data/processed/berlin_listings_full.csv"
            )

            require(len(df) >= 2000, "Incomplete collection")
            require(df["listing_id"].is_unique, "Duplicate IDs")
            require(df["listing_id"].notna().all(), "Missing IDs")
            require(
                df["rent_eur"].notna().mean() >= 0.95,
                "Missing rents"
            )
            require(
                df["postal_code"].notna().mean() >= 0.95,
                "Missing postal codes"
            )

            report("Collection validation passed")

            report("STEP 4: Inventory")
            execute("automation/update_inventory.py")

            report("STEP 5: Cleaning")

            for script in [
                "src/clean_numeric_errors.py",
                "src/classify_listings.py",
                "src/prepare_candidate_dataset.py",
                "automation/resolve_weekly_duplicates.py",
                "src/prepare_dataset.py"
            ]:
                execute(script)

            report("STEP 6: Geospatial features")
            execute("src/geocode_postal.py")
            execute("src/build_geo_features.py")

            report("STEP 7: Ontology")
            execute("src/build_ontology.py")

            report("STEP 8: EDA")
            execute("src/eda.py")

            report("STEP 9: Machine Learning")
            execute("src/train_models.py")

            report("STEP 10: Fair Price")
            execute("src/estimate_fair_prices.py")

            report("STEP 11: Market Index")
            execute("src/build_market_index.py")

            report("STEP 12: Final validation")

            metrics = read_json(
                "reports/metrics/best_model_metrics.json"
            )

            market = read_json(
                "reports/market/market_summary.json"
            )

            valuation = read_json(
                "reports/valuation/valuation_summary.json"
            )

            require(market["district_count"] == 12, "District count")
            require(market["total_listings"] >= 1000, "Sample size")
            require(metrics["r2"] >= 0.5, "R2 too low")
            require(metrics["mae"] <= 400, "MAE too high")
            require(
                valuation["valuated_listings"]
                == market["total_listings"],
                "Valuation count mismatch"
            )
            require(
                (work / "models/best_rent_model.joblib").is_file(),
                "Model missing"
            )

            report("Final validation passed")

            report("STEP 13: Save historical snapshot")

            for name in [
                "reports/market/market_summary.json",
                "reports/market/district_price_index.csv",
                "reports/market/postal_price_index.csv",
                "reports/metrics/best_model_metrics.json",
                "reports/valuation/valuation_summary.json"
            ]:
                shutil.copy2(work / name, run)

            summary = {
                "status": "validated_candidate",
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "workspace": str(work),
                "published": False
            }

            summary_path = run / "run_summary.json"

            summary_path.write_text(
                json.dumps(summary, indent=2),
                encoding="utf-8"
            )

            report("STEP 14: Publication")

            arguments = ["--workspace", str(work)]

            if args.replay:
                arguments.append("--dry-run")

            execute(
                ROOT / "automation/publish_results.py",
                *arguments
            )

            if args.replay:
                report("REPLAY COMPLETED")
                report("Production files unchanged")
            else:
                summary.update({
                    "status": "published",
                    "published": True,
                    "published_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                })

                summary_path.write_text(
                    json.dumps(summary, indent=2),
                    encoding="utf-8"
                )

                destination = ROOT / "reports/automation/run_summary.json"
                destination.parent.mkdir(
                    parents=True, exist_ok=True
                )

                destination.write_text(
                    json.dumps(summary, indent=2),
                    encoding="utf-8"
                )

                report("WEEKLY PIPELINE COMPLETED")

        except BaseException as error:
            report(f"PIPELINE FAILED: {error}")
            raise


if __name__ == "__main__":
    main()
