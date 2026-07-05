"""Hilton Smythe — hiltonsmythe.com (via WP REST API with EV estimation)"""

import re
from datetime import datetime, timezone, timedelta
import requests
from bs4 import BeautifulSoup
from config import HEADERS

SOURCE_NAME = "hiltonsmythe"
API_URL = "https://www.hiltonsmythe.com/wp-json/wp/v2/business-listing"

EV_MULTIPLE = 4  # typical SME acquisition multiple on EBITDA
MAX_AGE_DAYS = 365


def parse_financials(html_text):
    """Extract turnover and EBITDA from excerpt HTML."""
    text = BeautifulSoup(html_text, "html.parser").get_text()

    turnover = None
    ebitda = None

    # Match patterns like "turnover in the region of £5m" or "turnover of £1.5m"
    t_match = re.search(r"turnover[^£]*£([\d,.]+)\s*(m|k)?", text, re.IGNORECASE)
    if t_match:
        val = float(t_match.group(1).replace(",", ""))
        mult = t_match.group(2)
        if mult and mult.lower() == "m":
            val *= 1_000_000
        elif mult and mult.lower() == "k":
            val *= 1_000
        elif val < 100:
            val *= 1_000_000
        turnover = int(val)

    # Match EBITDA patterns
    e_match = re.search(r"EBITDA[^£]*£([\d,.]+)\s*(m|k)?", text, re.IGNORECASE)
    if e_match:
        val = float(e_match.group(1).replace(",", ""))
        mult = e_match.group(2)
        if mult and mult.lower() == "m":
            val *= 1_000_000
        elif mult and mult.lower() == "k":
            val *= 1_000
        elif val < 1000:
            val *= 1_000
        ebitda = int(val)

    return turnover, ebitda


def estimate_ev(ebitda, turnover):
    """Estimate enterprise value. Prefer EBITDA * multiple, fall back to turnover-based."""
    if ebitda and ebitda > 0:
        return ebitda * EV_MULTIPLE
    if turnover and turnover > 0:
        return int(turnover * 0.8)  # rough proxy: 0.8x revenue for SMEs without EBITDA
    return None


def fetch_listings():
    listings = []
    page = 1
    while page <= 10:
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
        cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
        for item in data:
            # Filter out listings older than 1 year
            date_str = item.get("date", "")
            if date_str:
                try:
                    listed_date = datetime.fromisoformat(date_str).replace(tzinfo=timezone.utc)
                    if listed_date < cutoff:
                        continue
                except ValueError:
                    pass

            title = item.get("title", {}).get("rendered", "").strip()
            url = item.get("link", "")
            excerpt = item.get("excerpt", {}).get("rendered", "")

            turnover, ebitda = parse_financials(excerpt)
            ev = estimate_ev(ebitda, turnover)

            if ev:
                price_str = f"~£{ev:,.0f} EV (EBITDA £{ebitda:,.0f})" if ebitda else f"~£{ev:,.0f} EV (T/O £{turnover:,.0f})"
            else:
                price_str = "POA"

            # Extract location from excerpt
            loc_match = re.search(r"Based in (?:the )?([\w\s]+)\.", BeautifulSoup(excerpt, "html.parser").get_text())
            location = loc_match.group(1).strip() if loc_match else ""

            listed_date = item.get("date", "")[:10]  # YYYY-MM-DD

            listings.append({
                "title": title,
                "url": url,
                "price": price_str,
                "location": location,
                "turnover": turnover,
                "ebitda": ebitda,
                "estimated_ev": ev,
                "listed_date": listed_date,
                "source": SOURCE_NAME,
            })
        total_pages = int(resp.headers.get("X-WP-TotalPages", 1))
        if page >= total_pages:
            break
        page += 1
    return listings
