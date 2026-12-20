
from bs4 import BeautifulSoup
from pathlib import Path

HTML_FILE = Path("data/raw/berlin_listings_test.html")

soup = BeautifulSoup(
    HTML_FILE.read_bytes(),
    "lxml"
)

cards = soup.select("li.block_item")

for card in cards:

    link = card.select_one(".data_title a")

    if link and link.get("href"):
        continue

    print("\n" + "=" * 70)

    print("ID:", card.get("id"))

    print("\nTITLE HTML:")
    print(card.select_one(".data_title"))

    print("\nAVAILABLE LINKS:")

    for a in card.select("a[href]"):

        print({
            "text": a.get_text(" ", strip=True),
            "class": a.get("class"),
            "href": a.get("href"),
            "data-site": a.get("data-site")
        })

    break

print("\nPAGINATION ELEMENTS:")

for element in soup.select(
    ".pagination, [class*='pagination'], "
    "[class*='paging'], a[rel='next']"
):
    print(element.prettify()[:3000])
