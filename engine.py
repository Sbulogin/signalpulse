import csv
import datetime
import json
import os
import urllib.request
import xml.etree.ElementTree as ET

REMOTEOK_URL = "https://remoteok.com/api"
WEWORKREMOTELY_URL = "https://weworkremotely.com/categories/remote-programming-jobs.rss"
OUTPUT_DIR = os.path.join("public", "data")
FIELDS = ["detected", "company", "role", "track", "tags", "url", "briefing_note"]
TODAY = datetime.date.today().isoformat()

CATEGORIES = {
    "Engineering & AI": (
        "engineer",
        "engineering",
        "developer",
        "frontend",
        "backend",
        "full stack",
        "devops",
        "artificial intelligence",
        " ai ",
        "architect",
        "infrastructure",
    ),
    "Design & Creative": (
        "design",
        "designer",
        "creative",
        "ui",
        "ux",
        "illustrat",
        "animat",
        "graphic",
        "product designer",
    ),
    "Operations": (
        "operation",
        "ops",
        "project man",
        "customer success",
        "recruit",
        "analyst",
        "chief of staff",
        "logistics",
        "workflow",
    ),
    "Product": (
        "product",
        "growth",
        "marketing",
        "partnership",
        "analytics",
    ),
}

BRIEFING_NOTES = {
    "Engineering & AI": "Public posting indicates technical team expansion and infrastructure work.",
    "Design & Creative": "Public listing points to interface, brand, or creative system updates.",
    "Operations": "Public role reflects workflow, reporting, or regional operational investment.",
    "Product": "Public opening signals roadmap, adoption, or market-research priorities.",
}


def fetch(url, accept):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": accept,
            "User-Agent": "SignalPulseFeed/1.0 (+https://signalpulse-sigma-pink.vercel.app)",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def clean(value):
    return " ".join(str(value or "").split())


def classify_track(role, tags=""):
    haystack = f" {clean(role).casefold()} {clean(tags).casefold()} "
    for track, keywords in CATEGORIES.items():
        if any(keyword in haystack for keyword in keywords):
            return track
    return "Operations"


def make_briefing(company, role, tags, url):
    company = clean(company)
    role = clean(role)
    url = clean(url)
    if not company or not role or not url:
        return None

    tag_list = []
    seen_tags = set()
    for tag in tags or []:
        cleaned_tag = clean(tag)
        key = cleaned_tag.casefold()
        if cleaned_tag and key not in seen_tags:
            seen_tags.add(key)
            tag_list.append(cleaned_tag)

    track = classify_track(role, " ".join(tag_list))
    note = f"{company} listed {role} ({track}). {BRIEFING_NOTES[track]}"

    return {
        "detected": TODAY,
        "company": company,
        "role": role,
        "track": track,
        "tags": ", ".join(tag_list),
        "url": url,
        "briefing_note": note,
    }


def remoteok_briefings(payload):
    jobs = json.loads(payload.decode("utf-8", errors="replace"))
    if not isinstance(jobs, list):
        raise ValueError("Remote OK returned unexpected payload")

    items = []
    for job in jobs[1:]:
        if not isinstance(job, dict):
            continue
        item = make_briefing(
            job.get("company"),
            job.get("position") or job.get("role"),
            job.get("tags") or [],
            job.get("url"),
        )
        if item:
            items.append(item)
    return items


def weworkremotely_briefings(payload):
    root = ET.fromstring(payload)
    items = []
    for elem in root.iter():
        if elem.tag.rsplit("}", 1)[-1] != "item":
            continue

        fields = {}
        categories = []
        for child in elem:
            name = child.tag.rsplit("}", 1)[-1]
            text = clean(child.text)
            if name == "category" and text:
                categories.append(text)
            elif name not in fields and text:
                fields[name] = text

        title = fields.get("title", "")
        if ":" not in title:
            continue
        company, role = title.split(":", 1)
        item = make_briefing(company, role, categories, fields.get("link"))
        if item:
            items.append(item)
    return items


def deduplicate(items):
    unique = []
    seen = set()
    for item in items:
        key = (item["company"].casefold(), item["role"].casefold(), item["url"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def write_outputs(items):
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    csv_path = os.path.join(OUTPUT_DIR, "feed.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(items)

    feed = {
        "updated": TODAY,
        "mode": "public_account_and_market_briefings",
        "total": len(items),
        "items": items,
    }
    json_path = os.path.join(OUTPUT_DIR, "feed.json")
    with open(json_path, "w", encoding="utf-8") as output:
        json.dump(feed, output, ensure_ascii=False, indent=2)
        output.write("\n")

    companies = []
    for item in items:
        if item["company"] not in companies:
            companies.append(item["company"])
        if len(companies) == 4:
            break

    if companies:
        teaser = (
            f"Daily Public Hiring & Market Briefing: {len(items)} public listings "
            f"across {', '.join(companies)} for internal research."
        )
    else:
        teaser = "Daily Public Hiring & Market Briefing is refreshing public listings."

    teaser_path = os.path.join(OUTPUT_DIR, "daily_teaser.txt")
    with open(teaser_path, "w", encoding="utf-8") as output:
        output.write(teaser + "\n")


def main():
    remoteok_payload = fetch(REMOTEOK_URL, "application/json")
    wwr_payload = fetch(WEWORKREMOTELY_URL, "application/rss+xml, application/xml, text/xml")
    items = deduplicate(
        remoteok_briefings(remoteok_payload) + weworkremotely_briefings(wwr_payload)
    )
    write_outputs(items)
    print(f"Wrote {len(items)} unique briefings")


if __name__ == "__main__":
    main()
