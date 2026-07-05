"""Sovereign Business Transfer — sovereignbt.co.uk (WordPress/WP Residence)"""

import requests
from bs4 import BeautifulSoup
from config import HEADERS

SOURCE_NAME = "sovereign"
SITEMAP_URL = "https://www.sovereignbt.co.uk/estate_property-sitemap.xml"
BASE_URL = "https://www.sovereignbt.co.uk/businesses-for-sale/page/{page}/"


def fetch_listings():
    listings = []

    # Try sitemap first — contains all listing URLs
    try:
        resp = requests.get(SITEMAP_URL, headers=HEADERS, timeout=30)
        if resp.status_code == 200 and "<url>" in resp.text:
            soup = BeautifulSoup(resp.text, "xml")
            for url_el in soup.find_all("url"):
                loc = url_el.find("loc")
                if not loc:
                    continue
                url = loc.text.strip()
                slug = url.rstrip("/").split("/")[-1]
                title = slug.replace("-", " ").title()
                listings.append({
                    "title": title,
                    "url": url,
                    "price": "POA",
                    "location": "",
                    "source": SOURCE_NAME,
                })
            if listings:
                return listings
    except Exception:
        pass

    # Fallback: paginate listing pages
    for page in range(1, 5):
        url = BASE_URL.format(page=page)
        resp = requests.get(url, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            break
        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.select("div.property_listing, article.property_listing")
        if not cards:
            break
        for card in cards:
            title_el = card.select_one("h4 a, h3 a, a.listing-title")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            detail_url = title_el.get("href", "")

            price_el = card.select_one(".listing_unit_price_wrapper, .price")
            price = price_el.get_text(strip=True) if price_el else "POA"

            loc_el = card.select_one(".property_location, .location")
            location = loc_el.get_text(strip=True) if loc_el else ""

            listings.append({
                "title": title,
                "url": detail_url,
                "price": price,
                "location": location,
                "source": SOURCE_NAME,
            })
    return listings
