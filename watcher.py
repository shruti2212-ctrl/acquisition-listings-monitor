"""
Core diffing framework.

Fetches business-for-sale listings from competitor sites,
diffs against last run, and reports new/removed listings.
"""

import json
import os
import re
import hashlib
from datetime import datetime, timezone
from config import DATA_DIR

MIN_REVENUE = 500_000


def parse_price(price_str):
    """Extract numeric price from strings like '£1,200,000'."""
    if not price_str:
        return None
    match = re.search(r"£([\d,]+)", price_str)
    if not match:
        return None
    try:
        return int(match.group(1).replace(",", ""))
    except ValueError:
        return None


def in_price_range(listing):
    """Returns True if listing has declared revenue >= £500k."""
    turnover = listing.get("turnover")
    if turnover and turnover >= MIN_REVENUE:
        return True
    price_str = listing.get("price", "")
    if "turnover" in price_str.lower():
        val = parse_price(price_str)
        if val and val >= MIN_REVENUE:
            return True
    return False


def listing_id(source, title, url):
    raw = f"{source}|{title}|{url}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def load_state(source_name):
    path = os.path.join(DATA_DIR, f"{source_name}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {"listings": {}, "last_run": None}


def save_state(source_name, state):
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, f"{source_name}.json")
    with open(path, "w") as f:
        json.dump(state, f, indent=2)


def diff_listings(source_name, new_listings):
    """
    Compare new_listings against saved state.
    Returns (added, removed) as lists of listing dicts.
    """
    state = load_state(source_name)
    old_ids = set(state["listings"].keys())

    new_state = {}
    for listing in new_listings:
        lid = listing_id(source_name, listing["title"], listing["url"])
        new_state[lid] = listing

    new_ids = set(new_state.keys())

    added = [new_state[lid] for lid in new_ids - old_ids]
    removed = [state["listings"][lid] for lid in old_ids - new_ids]

    state["listings"] = new_state
    state["last_run"] = datetime.now(timezone.utc).isoformat()
    save_state(source_name, state)

    return added, removed
