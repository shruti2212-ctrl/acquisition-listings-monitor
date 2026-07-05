"""Bizdaq - mybizdaq.com (server-rendered HTML with turnover filter)"""

import re
import requests
from bs4 import BeautifulSoup
from config import HEADERS, MAX_PAGES

SOURCE_NAME = "bizdaq"
BASE_URL = "https://www.mybizdaq.com/businesses-for-sale"


def parse_money(text):
    text = text.replace(",", "").replace(" ", "").strip()
    match = re.search(r"£([\d.]+)", text)
    if match:
        return int(float(match.group(1)))
    return None


def fetch_listings():
    listings = []
    for page in range(1, MAX_PAGES + 1):
        resp = requests.get(
            BASE_URL,
            params={
                "minTurnover": "500000",
                "order": "date_instructed-desc",
                "page": str(page),
            },
            headers=HEADERS,
            timeout=30,
        )
        if resp.status_code != 200:
            break

        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.select("a.card.mod-business")
        if not cards:
            break

        for card in cards:
            title_el = card.select_one(".card-title")
            title = title_el.text.strip() if title_el else ""

            url = card.get("href", "")

            price_el = card.select_one(".card-price")
            price_text = price_el.text.replace("Asking Price", "").strip() if price_el else ""
            price = parse_money(price_text) if price_text else None

            turnover = None
            profit = None
            location = ""

            figures = card.select(".card-figure-item")
            for fig in figures:
                txt = fig.text.strip()
                if "Turnover" in txt:
                    turnover = parse_money(txt)
                elif "Profit" in txt:
                    profit = parse_money(txt)

            loc_el = card.select_one(".card-location")
            if loc_el:
                location = loc_el.text.strip()
            elif not location:
                match = re.search(r"for Sale in (.+?)(?:\s*-|\s*\d|$)", title)
                if match:
                    location = match.group(1).strip()

            listings.append({
                "title": title,
                "url": url,
                "price": f"£{price:,}" if price else "POA",
                "location": location,
                "turnover": turnover,
                "profit": profit,
                "source": SOURCE_NAME,
            })

        if len(cards) < 12:
            break

    return listings
