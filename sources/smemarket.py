"""SME Market - smemarket.co.uk (via WP REST API, £1m+ revenue focus)"""

import re
import requests
from bs4 import BeautifulSoup
from config import HEADERS

SOURCE_NAME = "smemarket"
API_URL = "https://www.smemarket.co.uk/wp-json/wp/v2/business-for-sale"

REGIONS = {
    25: "East Midlands", 41: "East of England", 22: "London",
    23: "North East", 29: "North West", 42: "Northern Ireland",
    43: "Scotland", 27: "South East", 28: "South West",
    56: "Undisclosed", 24: "Wales", 26: "West Midlands",
    30: "Yorkshire",
}

INDUSTRIES = {
    45: "Business Services", 46: "Construction", 35: "Engineering",
    48: "Financial Services", 49: "Healthcare", 50: "Manufacturing",
    51: "Property", 52: "Retail & Consumer", 53: "Technology",
    55: "Wholesale & Distribution",
}


def parse_financials(content_html):
    text = BeautifulSoup(content_html, "html.parser").get_text()

    turnover = None
    ebitda = None
    profit = None
    price = None

    t_match = re.search(r"(?:turnover|revenue)[^£]*£([\d,.]+)\s*(m|k|million)?", text, re.I)
    if t_match:
        val = float(t_match.group(1).replace(",", ""))
        mult = (t_match.group(2) or "").lower()
        if mult in ("m", "million"):
            val *= 1_000_000
        elif mult == "k":
            val *= 1_000
        elif val < 100:
            val *= 1_000_000
        turnover = int(val)

    e_match = re.search(r"EBITDA[^£]*£([\d,.]+)\s*(m|k|million)?", text, re.I)
    if e_match:
        val = float(e_match.group(1).replace(",", ""))
        mult = (e_match.group(2) or "").lower()
        if mult in ("m", "million"):
            val *= 1_000_000
        elif mult == "k":
            val *= 1_000
        elif val < 1000:
            val *= 1_000
        ebitda = int(val)

    p_match = re.search(r"(?:net profit|profit)[^£]*£([\d,.]+)\s*(m|k|million)?", text, re.I)
    if p_match:
        val = float(p_match.group(1).replace(",", ""))
        mult = (p_match.group(2) or "").lower()
        if mult in ("m", "million"):
            val *= 1_000_000
        elif mult == "k":
            val *= 1_000
        elif val < 1000:
            val *= 1_000
        profit = int(val)

    price_match = re.search(r"(?:guide price|asking price|price)[^£]*£([\d,.]+)\s*(m|k|million)?", text, re.I)
    if price_match:
        val = float(price_match.group(1).replace(",", ""))
        mult = (price_match.group(2) or "").lower()
        if mult in ("m", "million"):
            val *= 1_000_000
        elif mult == "k":
            val *= 1_000
        elif val < 100:
            val *= 1_000_000
        price = int(val)

    return turnover, ebitda, profit, price


def fetch_listings():
    listings = []
    page = 1
    while True:
        resp = requests.get(
            API_URL,
            params={"per_page": 100, "page": page},
            headers=HEADERS,
            timeout=30,
        )
        if resp.status_code != 200:
            break
        data = resp.json()
        if not data:
            break

        for item in data:
            title = item.get("title", {}).get("rendered", "").strip()
            url = item.get("link", "")
            listed_date = item.get("date", "")[:10]
            content = item.get("content", {}).get("rendered", "")

            region_ids = item.get("region", [])
            region = ", ".join(REGIONS.get(r, "") for r in region_ids if REGIONS.get(r))

            industry_ids = item.get("industry", [])
            industry = ", ".join(INDUSTRIES.get(i, "") for i in industry_ids if INDUSTRIES.get(i))

            turnover, ebitda, profit, price = parse_financials(content)

            price_str = f"£{price:,}" if price else "POA"

            listings.append({
                "title": title,
                "url": url,
                "price": price_str,
                "location": region,
                "turnover": turnover,
                "ebitda": ebitda,
                "profit": profit,
                "industry_from_source": industry,
                "listed_date": listed_date,
                "source": SOURCE_NAME,
            })

        total_pages = int(resp.headers.get("X-WP-TotalPages", 1))
        if page >= total_pages:
            break
        page += 1

    return listings
