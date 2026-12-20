import requests
from bs4 import BeautifulSoup
from pathlib import Path

URL = "https://www.immosuchmaschine.de/"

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

soup = BeautifulSoup(response.text, "lxml")

print("\nPAGE TITLE:")
print(soup.title.get_text(strip=True) if soup.title else None)

output = Path("data/raw/immosuchmaschine_test.html")
output.write_bytes(response.content)

print("\nLINKS:")

for link in soup.find_all("a", href=True)[:80]:
    print(link.get_text(strip=True), "|", link["href"])

print("\nHTML saved:", output)