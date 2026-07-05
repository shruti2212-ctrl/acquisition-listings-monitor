"""
Enrichment: Identify businesses from listing pages, then get company data via Companies House.

Strategy:
1. Scrape each listing's detail page for identifiers (company website, company name, CH number)
2. Only proceed with listings where the business can be positively identified
3. Use the identifier to find the company on Companies House
4. Get director names and SIC industry from CH
5. Attempt to find contact email from company website
"""

import os
import re
import base64
import requests
import time
from bs4 import BeautifulSoup
from config import HEADERS, CH_API_KEY

CH_AUTH = base64.b64encode(f"{CH_API_KEY}:".encode()).decode() if CH_API_KEY else ""
CH_HEADERS = {"Authorization": f"Basic {CH_AUTH}"} if CH_AUTH else {}

IGNORE_DOMAINS = {
    "daltonsbusiness.com", "rightbiz.co.uk", "hiltonsmythe.com", "mybizdaq.com",
    "smemarket.co.uk", "exits.co.uk", "sovereignbt.com", "sellingmybusiness.co.uk",
    "google.com", "googletagmanager.com", "google-analytics.com", "gstatic.com",
    "googleapis.com", "facebook.com", "twitter.com", "instagram.com", "linkedin.com",
    "youtube.com", "tiktok.com", "pinterest.com", "x.com",
    "cloudflare.com", "cloudflareinsights.com", "jsdelivr.net", "cdnjs.com",
    "wordpress.com", "wp.com", "wixpress.com",
    "ebay.co.uk", "amazon.co.uk", "amazon.com",
    "hotjar.com", "mixpanel.com", "segment.io", "intercom.io",
    "gmail.com", "outlook.com", "hotmail.com", "yahoo.com",
    "schema.org", "w3.org", "trustpilot.com",
}

SIC_DIVISIONS = {
    "01": "Agriculture", "02": "Forestry", "03": "Fishing",
    "10": "Food Manufacturing", "11": "Beverages", "13": "Textiles",
    "14": "Clothing", "16": "Wood Products", "17": "Paper", "18": "Printing",
    "20": "Chemicals", "22": "Rubber & Plastics", "23": "Non-metallic Minerals",
    "24": "Basic Metals", "25": "Fabricated Metals", "26": "Electronics",
    "27": "Electrical Equipment", "28": "Machinery", "29": "Motor Vehicles",
    "31": "Furniture", "32": "Other Manufacturing", "33": "Repair & Installation",
    "35": "Energy", "36": "Water Supply", "38": "Waste Management",
    "41": "Construction", "42": "Civil Engineering", "43": "Specialist Construction",
    "45": "Motor Trade", "46": "Wholesale", "47": "Retail",
    "49": "Land Transport", "52": "Warehousing", "53": "Postal",
    "55": "Accommodation", "56": "Food & Beverage Service",
    "58": "Publishing", "59": "Film & TV", "61": "Telecoms",
    "62": "IT Services", "63": "Information Services",
    "64": "Financial Services", "65": "Insurance",
    "68": "Real Estate", "69": "Legal & Accounting", "70": "Management Consulting",
    "71": "Architecture & Engineering", "72": "R&D", "73": "Advertising",
    "74": "Professional Services", "77": "Rental & Leasing", "78": "Recruitment",
    "80": "Security", "81": "Facilities Management", "82": "Business Support",
    "85": "Education", "86": "Healthcare", "87": "Residential Care",
    "90": "Creative Arts", "92": "Gambling", "93": "Sports & Recreation",
    "96": "Other Personal Services",
}


def sic_to_industry(sic_codes):
    if not sic_codes:
        return ""
    division = sic_codes[0][:2]
    return SIC_DIVISIONS.get(division, "")


def extract_identifiers(listing_url):
    """Scrape a listing's detail page for business-identifying info."""
    result = {}
    try:
        resp = requests.get(listing_url, headers=HEADERS, timeout=12)
        if resp.status_code != 200:
            return result
        html = resp.text
    except Exception:
        return result

    # Find business website URLs
    all_domains = re.findall(
        r'(?:https?://)?(?:www\.)?([a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.(?:co\.uk|com|org\.uk|net|io|uk))',
        html
    )
    for domain in all_domains:
        d = domain.lower()
        if d not in IGNORE_DOMAINS and len(d) > 5 and not d.endswith(".net"):
            result["website"] = d
            break

    # Find company names (ending in Ltd/Limited/PLC/LLP)
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("nav, header, footer, script, style"):
        tag.decompose()
    text = soup.get_text(separator="\n")

    broker_names = ["daltons", "hilton smythe", "rightbiz", "bizdaq",
                    "sme market", "sovereign", "exits"]

    lines = text.split("\n")
    for line in lines:
        line = line.strip()
        if len(line) < 5 or len(line) > 80:
            continue
        match = re.match(r'^([A-Z][A-Za-z0-9\s&\',.-]{2,50}?\s+(?:Ltd|Limited|PLC|LLP))\.?$', line)
        if match:
            name = match.group(1).strip()
            if any(b in name.lower() for b in broker_names):
                continue
            if len(re.findall(r'[A-Za-z]', name)) < 5:
                continue
            result["company_name"] = name
            break

    # Find Companies House numbers
    ch_numbers = re.findall(r'(?:company\s*(?:number|no|reg)[:\s]*|registration[:\s]*)(\d{7,8})', text, re.I)
    if ch_numbers:
        result["company_number"] = ch_numbers[0].zfill(8)

    return result


def search_companies_house(query):
    if not CH_HEADERS:
        return []
    params = {"q": query, "items_per_page": 5}
    try:
        resp = requests.get(
            "https://api.company-information.service.gov.uk/search/companies",
            params=params, headers=CH_HEADERS, timeout=10,
        )
        if resp.status_code == 200:
            results = []
            for item in resp.json().get("items", []):
                if item.get("company_status") == "active":
                    results.append({
                        "company_number": item["company_number"],
                        "title": item["title"],
                    })
            return results
    except Exception:
        pass
    return []


def get_company_profile(company_number):
    if not CH_HEADERS:
        return {}
    try:
        resp = requests.get(
            f"https://api.company-information.service.gov.uk/company/{company_number}",
            headers=CH_HEADERS, timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            return {
                "sic_codes": data.get("sic_codes", []),
                "company_name": data.get("company_name", ""),
            }
    except Exception:
        pass
    return {}


def get_directors(company_number):
    if not CH_HEADERS:
        return []
    try:
        resp = requests.get(
            f"https://api.company-information.service.gov.uk/company/{company_number}/officers",
            headers=CH_HEADERS, timeout=10,
        )
        if resp.status_code == 200:
            directors = []
            for item in resp.json().get("items", []):
                if item.get("resigned_on"):
                    continue
                if item.get("officer_role") in ("director", "managing-director"):
                    directors.append(item.get("name", ""))
            return directors
    except Exception:
        pass
    return []


def scrape_website_email(domain):
    """Attempt to find a contact email from the company's website."""
    if not domain:
        return ""
    domain = domain.lower().strip()
    if domain.startswith("www."):
        domain = domain[4:]
    urls_to_try = [
        f"https://www.{domain}/contact",
        f"https://www.{domain}/contact-us",
        f"https://www.{domain}",
    ]
    junk_patterns = ["example.com", "sentry", "webpack", "wixpress",
                     "noreply", "no-reply", "email@", "your@", "name@"]
    for url in urls_to_try:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=8, allow_redirects=True)
            if resp.status_code == 200:
                emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", resp.text)
                for email in emails:
                    if not any(x in email.lower() for x in junk_patterns):
                        return email
        except Exception:
            continue
    return ""


def parse_ch_name(name_str):
    parts = name_str.split(",", 1)
    if len(parts) == 2:
        lastname = parts[0].strip().title()
        firstname = parts[1].strip().split()[0] if parts[1].strip() else ""
        return firstname, lastname
    words = name_str.strip().split()
    if len(words) >= 2:
        return words[0], words[-1]
    return name_str.strip(), ""


def resolve_company(identifiers):
    """Given extracted identifiers, resolve to a CH company number and name."""
    if "company_number" in identifiers:
        profile = get_company_profile(identifiers["company_number"])
        if profile:
            return identifiers["company_number"], profile.get("company_name", "")

    if "company_name" in identifiers:
        results = search_companies_house(identifiers["company_name"])
        if results:
            return results[0]["company_number"], results[0]["title"]

    if "website" in identifiers:
        domain = identifiers["website"]
        name_part = re.sub(r'\.(co\.uk|com|org\.uk|net|io|uk)$', '', domain)
        name_part = name_part.replace("-", " ").replace(".", " ")
        if len(name_part) >= 3:
            results = search_companies_house(name_part)
            if results:
                ch_lower = results[0]["title"].lower().replace(" ", "")
                domain_slug = name_part.lower().replace(" ", "")
                if domain_slug in ch_lower or ch_lower.replace("ltd", "").replace("limited", "").strip() in domain_slug:
                    return results[0]["company_number"], results[0]["title"]
                domain_words = set(name_part.lower().split()) - {"the", "and", "of", "uk"}
                ch_words = set(re.findall(r'[a-z]+', results[0]["title"].lower())) - {"ltd", "limited", "plc", "llp"}
                if domain_words and len(domain_words & ch_words) / len(domain_words) >= 0.5:
                    return results[0]["company_number"], results[0]["title"]

    return None, None


def enrich_listing(listing):
    """Enrich a listing with Companies House data."""
    url = listing.get("url", "")
    if not url:
        return {}

    identifiers = extract_identifiers(url)
    if not identifiers:
        return {}

    company_number, company_name = resolve_company(identifiers)
    if not company_number:
        if "website" in identifiers:
            email = scrape_website_email(identifiers["website"])
            return {"website": identifiers["website"], "email": email}
        return {}

    profile = get_company_profile(company_number)
    industry = sic_to_industry(profile.get("sic_codes", []))

    directors = get_directors(company_number)
    director_name = ""
    if directors:
        firstname, lastname = parse_ch_name(directors[0])
        director_name = f"{firstname} {lastname}"

    email = scrape_website_email(identifiers.get("website", ""))

    return {
        "company_name": company_name,
        "company_number": company_number,
        "director": director_name,
        "email": email,
        "industry": industry,
        "website": identifiers.get("website", ""),
    }


def enrich_batch(listings, delay=0.5):
    """Enrich a batch of listings. Rate-limits to avoid API throttling."""
    results = []
    for listing in listings:
        info = enrich_listing(listing)
        listing["enrichment"] = info
        results.append(listing)
        if delay:
            time.sleep(delay)
    return results
