"""Exits.co.uk (VEXUS group) — server-rendered Wix site"""

import re
import requests
from bs4 import BeautifulSoup
from config import HEADERS

SOURCE_NAME = "exits"
LISTINGS_URLS = [
    "https://www.exits.co.uk/confidential-business-sales",
    "https://www.exits.co.uk/live-projects",
]


def fetch_listings():
    listings = []
    seen_urls = set()

    for page_url in LISTINGS_URLS:
        try:
            resp = requests.get(page_url, headers=HEADERS, timeout=30)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")

            # Wix blog posts use data-hook attributes and specific patterns
            # Look for links to /post/ pages (individual listings)
            for link in soup.find_all("a", href=True):
                href = link.get("href", "")
                if "/post/" in href and href not in seen_urls:
                    seen_urls.add(href)
                    title = link.get_text(strip=True)
                    if not title or len(title) < 5:
                        # Try parent elements for title
                        parent = link.find_parent(["article", "div", "li"])
                        if parent:
                            h_el = parent.find(["h2", "h3", "h4"])
                            if h_el:
                                title = h_el.get_text(strip=True)
                    if not title or len(title) < 5:
                        slug = href.rstrip("/").split("/")[-1]
                        title = slug.replace("-", " ").title()

                    full_url = href if href.startswith("http") else f"https://www.exits.co.uk{href}"
                    listings.append({
                        "title": title,
                        "url": full_url,
                        "price": "Confidential",
                        "location": "",
                        "source": SOURCE_NAME,
                    })

            # Also look for any structured listing content (reference numbers like EX00342)
            for el in soup.find_all(string=re.compile(r"EX\d{4,5}")):
                parent = el.find_parent(["article", "div", "li", "a"])
                if parent:
                    link_el = parent.find("a", href=True)
                    if link_el:
                        href = link_el.get("href", "")
                        if href and href not in seen_urls:
                            seen_urls.add(href)
                            full_url = href if href.startswith("http") else f"https://www.exits.co.uk{href}"
                            title = parent.get_text(strip=True)[:100]
                            listings.append({
                                "title": title,
                                "url": full_url,
                                "price": "Confidential",
                                "location": "",
                                "source": SOURCE_NAME,
                            })
        except Exception:
            continue

    return listings
