"""Selling My Business — sellingmybusiness.co.uk"""

import requests
from bs4 import BeautifulSoup
from config import HEADERS, MAX_PAGES

SOURCE_NAME = "sellingmybusiness"
BASE_URL = "https://www.sellingmybusiness.co.uk/results?industry=0&page={page}"


def fetch_listings():
    listings = []
    for page in range(1, MAX_PAGES + 1):
        url = BASE_URL.format(page=page)
        resp = requests.get(url, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            break
        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.select("div.row.flex-large-up.margin-b20")
        if not cards:
            break
        for card in cards:
            title_el = card.select_one("a.font-size-24")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            business_id = title_el.get("href", "").replace("#business-", "")
            detail_url = f"https://www.sellingmybusiness.co.uk/results?industry=0#business-{business_id}"

            price_el = card.select_one("div.colour-red span.font-weight-400")
            price = price_el.get_text(strip=True) if price_el else "POA"

            loc_el = card.select_one("span.font-size-18 span.font-weight-400")
            location = loc_el.get_text(strip=True) if loc_el else ""

            listings.append({
                "title": title,
                "url": detail_url,
                "price": price,
                "location": location,
                "source": SOURCE_NAME,
            })
    return listings
