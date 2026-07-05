"""Rightbiz — rightbiz.co.uk"""

import re
import requests
from bs4 import BeautifulSoup
from config import HEADERS, MAX_PAGES

SOURCE_NAME = "rightbiz"
BASE_URL = "https://www.rightbiz.co.uk/businesses-for-sale-in-uk.html?page={page}"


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
        cards = soup.select("li.listing-list-item")
        if not cards:
            break
        for card in cards:
            title_el = card.select_one("a.link-title")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            detail_url = title_el.get("href", "")
            if detail_url and not detail_url.startswith("http"):
                detail_url = "https://www.rightbiz.co.uk" + detail_url

            price_el = card.select_one("div.content-body-item-footer-price div.font-semibold")
            price = price_el.get_text(strip=True) if price_el else "POA"

            loc_el = card.select_one("p.location-item")
            location = loc_el.get_text(strip=True) if loc_el else ""

            turnover = None
            profit = None
            for li in card.select("li.turnover"):
                text = li.get_text(strip=True)
                if "turnover" in text.lower():
                    turnover = parse_amount(text)
                elif "profit" in text.lower():
                    profit = parse_amount(text)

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
