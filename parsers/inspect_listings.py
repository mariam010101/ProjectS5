
import requests
from bs4 import BeautifulSoup
from pathlib import Path
from collections import Counter

URL = "https://www.immosuchmaschine.de/b/berlin/wohnung-mieten"

HEADERS = {
    "User-Agent": "RentalPriceEstimatorResearch/1.0"
}

response = requests.get(
    URL,
    headers=HEADERS,
    timeout=30
)

print("HTTP Status:", response.status_code)
print("Final URL:", response.url)
print("HTML size:", len(response.content), "bytes")

response.raise_for_status()

soup = BeautifulSoup(response.content, "lxml")

# Save HTML
output = Path("data/raw/berlin_listings_test.html")
output.write_bytes(response.content)

# Page title
print("\nPAGE TITLE:")
print(soup.title.get_text(strip=True) if soup.title else None)

# Main headings
print("\nHEADINGS:")

for tag in soup.find_all(["h1", "h2", "h3"])[:40]:
    print(tag.name, "|", tag.get_text(" ", strip=True))

# HTML classes
print("\nMOST COMMON CSS CLASSES:")

classes = Counter()

for tag in soup.find_all(True):
    classes.update(tag.get("class", []))

for name, count in classes.most_common(50):
    print(name, ":", count)

# Structured data
print("\nJSON-LD DATA:")

scripts = soup.find_all(
    "script",
    type="application/ld+json"
)

print("JSON-LD blocks:", len(scripts))

for script in scripts[:3]:
    print(script.get_text()[:2000])

# Page links
print("\nLINKS:")

for link in soup.find_all("a", href=True)[:150]:
    text = link.get_text(" ", strip=True)

    if text:
        print(text[:150], "|", link["href"])

print("\nHTML saved:", output)
