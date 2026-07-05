#!/usr/bin/env python3
"""
Acquisition Listings Monitor - main runner.

Scrapes UK business-for-sale sites, diffs against last run,
enriches new listings with Companies House data, outputs to CSV.

Usage:
    python3 run.py                  # Full run - all sources, output to CSV
    python3 run.py --dry-run        # Preview without writing
    python3 run.py --source daltons # Single source only
"""

import sys
import os
import csv
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))

from sources import ALL_SOURCES
from watcher import diff_listings, in_price_range
from enrich import enrich_batch

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")


def write_csv(listings, filepath):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    fieldnames = [
        "date", "listed_date", "source", "title", "price", "turnover",
        "ebitda", "industry", "location", "url", "company_name",
        "company_number", "director", "email", "website",
    ]
    file_exists = os.path.exists(filepath)
    with open(filepath, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        for l in listings:
            info = l.get("enrichment", {})
            turnover = f"£{l['turnover']:,.0f}" if l.get("turnover") else ""
            ebitda = f"£{l['ebitda']:,.0f}" if l.get("ebitda") else ""
            if not ebitda and l.get("profit"):
                ebitda = f"£{l['profit']:,.0f}"
            writer.writerow({
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "listed_date": l.get("listed_date", ""),
                "source": l.get("source", ""),
                "title": l.get("title", ""),
                "price": l.get("price", "POA"),
                "turnover": turnover,
                "ebitda": ebitda,
                "industry": info.get("industry", ""),
                "location": l.get("location", ""),
                "url": l.get("url", ""),
                "company_name": info.get("company_name", ""),
                "company_number": info.get("company_number", ""),
                "director": info.get("director", ""),
                "email": info.get("email", ""),
                "website": info.get("website", ""),
            })


def run(source_filter=None, dry_run=False):
    all_added = []
    total_new = 0
    total_removed = 0
    errors = []

    sources = ALL_SOURCES
    if source_filter:
        sources = [s for s in sources if s.SOURCE_NAME == source_filter]
        if not sources:
            print(f"Unknown source: {source_filter}")
            print(f"Available: {', '.join(s.SOURCE_NAME for s in ALL_SOURCES)}")
            sys.exit(1)

    for source in sources:
        name = source.SOURCE_NAME
        print(f"  Fetching {name}...", end=" ", flush=True)
        try:
            listings = source.fetch_listings()
            print(f"{len(listings)} listings")
            if not listings:
                continue
            added, removed = diff_listings(name, listings)
            total_new += len(added)
            total_removed += len(removed)
            for listing in added:
                all_added.append(listing)
        except Exception as e:
            errors.append(f"{name}: {e}")
            print(f"ERROR: {e}")

    print(f"\n{'='*50}")
    print(f"Total: {total_new} new listings, {total_removed} removed")
    if errors:
        print(f"Errors: {len(errors)}")
        for e in errors:
            print(f"  - {e}")

    in_range = [l for l in all_added if in_price_range(l)]
    print(f"  In range (>=£500k revenue): {len(in_range)} of {len(all_added)} new listings")

    if in_range and not dry_run:
        print(f"\n  Enriching {len(in_range)} listings (Companies House)...", flush=True)
        enriched = enrich_batch(in_range)

        filepath = os.path.join(OUTPUT_DIR, "listings.csv")
        write_csv(enriched, filepath)
        print(f"  Written {len(enriched)} listings to {filepath}")

    elif in_range and dry_run:
        print(f"\nDRY RUN - {len(in_range)} listings would be written")
        for l in in_range[:10]:
            print(f"  - {l['source']}: {l['title']} - {l.get('price', 'POA')}")
        if len(in_range) > 10:
            print(f"  ...and {len(in_range) - 10} more")
    else:
        print("\nNo new listings detected.")

    return in_range


if __name__ == "__main__":
    source_filter = None
    dry_run = "--dry-run" in sys.argv

    if "--source" in sys.argv:
        idx = sys.argv.index("--source")
        if idx + 1 < len(sys.argv):
            source_filter = sys.argv[idx + 1]

    print("Acquisition Listings Monitor")
    print("=" * 50)
    run(source_filter=source_filter, dry_run=dry_run)
