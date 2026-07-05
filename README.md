# Acquisition Listings Monitor

Automated competitive intelligence tool for finding high-intent sellers: business owners who have already listed for sale on a broker site. These are not cold leads - they have already decided to sell. The edge is speed: spotting them before the listing broker closes the deal.

Scrapes UK business-for-sale marketplaces, identifies new listings, and enriches them with Companies House data.

## What it does

1. Scrapes 8 UK acquisition marketplace sites for live listings
2. Diffs against previous run state - only new listings proceed
3. Filters to businesses with revenue >= £500k
4. Scrapes each listing's detail page to identify the actual business (website, company name, CH number)
5. Enriches via Companies House API (SIC industry, directors)
6. Scrapes company website for contact email
7. Outputs enriched listings to CSV

## Sources

| Site | URL |
|------|-----|
| Daltons Business | daltonsbusiness.com |
| RightBiz | rightbiz.co.uk |
| Selling My Business | sellingmybusiness.co.uk |
| Hilton Smythe | hiltonsmythe.com |
| Exits | exits.co.uk |
| Sovereign | sovereignbt.co.uk |
| Bizdaq | mybizdaq.com |
| SME Market | smemarket.co.uk |

## Usage

```bash
# Install dependencies
pip install -r requirements.txt

# Set Companies House API key
export COMPANIES_HOUSE_API_KEY="your-key-here"

# Full run - scrape all sources, enrich, output to CSV
python3 run.py

# Dry run - preview without writing
python3 run.py --dry-run

# Single source only
python3 run.py --source daltons
```

## Sources investigated but not viable

| Site | Reason |
|------|--------|
| BusinessesForSale.com | Cloudflare bot protection blocks all access |
| Flippa | Cloudflare blocks even headless browsers |
| Rightmove Commercial | Property-focused, no turnover data |
| Christie & Co | JavaScript SPA, no accessible API |

## How identification works

Most business-for-sale listings are anonymous. The tool scrapes each listing's detail page looking for:
- A company website URL (excluding broker/tracking domains)
- A company name ending in Ltd/Limited/PLC/LLP
- A Companies House registration number

Only ~17% of listings leak an identifiable detail. Those that do get enriched; the rest are skipped.

## Architecture

```
run.py          - Main runner (scrape > diff > filter > enrich > output)
watcher.py      - Diffing logic (state management, deduplication)
enrich.py       - Companies House lookup + website email scraping
config.py       - Configuration (API keys, headers, pagination)
sources/        - One scraper per marketplace site
data/           - Local state (created on first run)
output/         - CSV output (created on first run)
```

## Requirements

- Python 3.9+
- Companies House API key (free at developer.company-information.service.gov.uk)
