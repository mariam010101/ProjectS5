
import requests
from bs4 import BeautifulSoup
from pathlib import Path
from datetime import datetime
import time
import logging
from urllib.robotparser import RobotFileParser

# Configuration

BASE_DIR = Path(__file__).resolve().parents[1]

BASE_URL = (
    "https://www.immosuchmaschine.de/b/berlin/wohnung-mieten"
)

OUTPUT_DIR = BASE_DIR / "data/raw/berlin_full"
LOG_DIR = BASE_DIR / "logs"

TARGET_LISTINGS = 2000
MAX_PAGES = 220
DELAY = 10

USER_AGENT = "RentalPriceEstimatorResearch/1.0"

HEADERS = {
    "User-Agent": USER_AGENT
}

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "berlin_collection.log",
            encoding="utf-8"
        ),
        logging.StreamHandler()
    ]
)

# Extract listing IDs

def extract_ids(html):

    soup = BeautifulSoup(html, "lxml")

    cards = soup.select("li.block_item")

    ids = {
        card["id"].removeprefix("item_")
        for card in cards
        if card.get("id")
    }

    return ids


# Check robots.txt

robots = RobotFileParser()
robots.set_url(
    "https://www.immosuchmaschine.de/robots.txt"
)

try:
    robots_response = requests.get(
        "https://www.immosuchmaschine.de/robots.txt",
        headers=HEADERS,
        timeout=30
    )

    robots_response.raise_for_status()

    robots.parse(
        robots_response.text.splitlines()
    )

    logging.info("Robots.txt successfully verified")

except requests.RequestException as error:
    raise SystemExit(
        f"Cannot verify robots.txt: {error}"
    )

if not robots.can_fetch(USER_AGENT, BASE_URL):
    raise SystemExit("Collection disallowed by robots.txt")

crawl_delay = robots.crawl_delay(USER_AGENT)
request_rate = robots.request_rate(USER_AGENT)

if crawl_delay:
    DELAY = max(DELAY, crawl_delay)

if request_rate and request_rate.requests > 0:
    DELAY = max(
        DELAY,
        request_rate.seconds / request_rate.requests
    )


# Restore previous progress

all_ids = set()

existing_files = list(
    OUTPUT_DIR.glob("berlin_page_*.html")
)

for file in existing_files:

    ids = extract_ids(file.read_bytes())

    all_ids.update(ids)

logging.info(
    f"Existing pages: {len(existing_files)}"
)

logging.info(
    f"Existing unique listings: {len(all_ids)}"
)

# Start collection

session = requests.Session()
session.headers.update(HEADERS)

start_time = time.time()

logging.info("COLLECTION STARTED")
logging.info(f"Target: {TARGET_LISTINGS} listings")

try:

    for page in range(1, MAX_PAGES + 1):

        if len(all_ids) >= TARGET_LISTINGS:
            logging.info("TARGET REACHED")
            break

        output_file = (
            OUTPUT_DIR / f"berlin_page_{page}.html"
        )

        # Skip downloaded pages

        if output_file.exists():
            continue

        params = {"site": page} if page > 1 else {}

        request_url = requests.Request(
            "GET",
            BASE_URL,
            params=params
        ).prepare().url

        if not robots.can_fetch(USER_AGENT, request_url):
            logging.warning("URL disallowed by robots.txt")
            break

        time.sleep(DELAY)

        try:

            response = session.get(
                BASE_URL,
                params=params,
                timeout=30
            )

        except requests.RequestException as error:

            logging.error(f"Request error: {error}")
            break

        if response.status_code != 200:

            logging.warning(
                f"HTTP {response.status_code}. Stopping."
            )

            break

        ids = extract_ids(response.content)

        if not ids:

            logging.warning(
                "No listings found. Stopping."
            )

            break

        new_ids = ids - all_ids
        duplicates = ids & all_ids

        if not new_ids:

            logging.warning(
                "No new listings. Stopping."
            )

            break

        # Save original HTML

        output_file.write_bytes(response.content)

        all_ids.update(new_ids)

        progress = len(all_ids) / TARGET_LISTINGS * 100

        logging.info(
            f"Page {page:03d} | "
            f"Found: {len(ids)} | "
            f"New: {len(new_ids)} | "
            f"Duplicates: {len(duplicates)} | "
            f"Total: {len(all_ids)}/{TARGET_LISTINGS} | "
            f"Progress: {progress:.2f}%"
        )

except KeyboardInterrupt:

    logging.info("Collection stopped by user")

finally:

    session.close()

    elapsed = (time.time() - start_time) / 60

    logging.info("=" * 60)
    logging.info("COLLECTION SUMMARY")
    logging.info(f"Unique listings: {len(all_ids)}")
    logging.info(f"Elapsed time: {elapsed:.2f} minutes")
    logging.info(f"HTML directory: {OUTPUT_DIR}")
    logging.info("=" * 60)
