import requests
from pathlib import Path

SOURCES = {
    "immosuchmaschine": "https://www.immosuchmaschine.de",
    "ohne_makler": "https://www.ohne-makler.net",
    "immowelt": "https://www.immowelt.de",
    "rentevi": "https://rentevi.de",
    "kleinanzeigen": "https://www.kleinanzeigen.de"
}

HEADERS = {
    "User-Agent": "RentalPriceEstimatorResearch/1.0"
}

OUTPUT_DIR = (
    Path(__file__).resolve().parents[1]
    / "data/raw/source_checks"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

for name, url in SOURCES.items():

    print("\n" + "=" * 60)
    print("SOURCE:", name)
    print("URL:", url)

    try:
        response = requests.get(
            url + "/robots.txt",
            headers=HEADERS,
            timeout=20
        )

        print("Status:", response.status_code)
        print("Final URL:", response.url)

        if response.status_code == 200:

            file_path = OUTPUT_DIR / f"{name}_robots.txt"

            file_path.write_text(
                response.text,
                encoding="utf-8"
            )

            print(response.text)
            print("Saved to:", file_path)

        else:
            print("Robots.txt unavailable")

    except requests.RequestException as error:
        print("ERROR:", error)

print("\n" + "=" * 60)
print("SOURCE CHECK COMPLETE")