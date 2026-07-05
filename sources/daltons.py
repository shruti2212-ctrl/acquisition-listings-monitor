"""Daltons Business — daltonsbusiness.com"""

import re
import requests
from bs4 import BeautifulSoup
from config import HEADERS, MAX_PAGES

SOURCE_NAME = "daltons"
# sortby=a_added sorts newest first
BASE_URL = "https://www.daltonsbusiness.com/listing-businesses-for-sale/page/{page}/?sortby=a_added"


def parse_amount(text):
    match = re.search(r"£([\d,]+)", text)
    if match:
        return int(match.group(1).replace(",", ""))
    return None


def fetch_listings():
    listings = []
    for page in range(1, MAX_PAGES + 1):
        url = BASE_URL.format(page=page)
        resp = requests.get(url, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            break
        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.select("div.item-listing-wrap")
        if not cards:
            break
        for card in cards:
            title_el = card.select_one("h2.item-title a")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            detail_url = title_el.get("href", "")

            price_el = card.select_one("li.item-price")
            price = price_el.get_text(strip=True) if price_el else "POA"

            loc_el = card.select_one("div.loc-urls-wrap p a")
            location = loc_el.get_text(strip=True) if loc_el else ""

            turnover = None
            profit = None
            for li in card.select("li.item-annual-price"):
                text = li.get_text(strip=True)
                if "turnover" in text.lower():
                    turnover = parse_amount(text.split("Turnover")[-1])
                if "profit" in text.lower():
                    profit = parse_amount(text.split("Profit")[-1])

            listings.append({
                "title": title,
                "url": detail_url,
                "price": price,
                "location": location,
                "turnover": turnover,
                "profit": profit,
                "source": SOURCE_NAME,
            })
    return listings
