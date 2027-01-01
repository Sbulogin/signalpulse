import csv
import datetime
import json
import os
import urllib.request
import xml.etree.ElementTree as ET

REMOTEOK_URL = "https://remoteok.com/api"
WEWORKREMOTELY_URL = "https://weworkremotely.com/categories/remote-programming-jobs.rss"
OUTPUT_DIR = os.path.join("public", "data")
FIELDS = ["detected", "source", "company", "role", "track", "tags", "url", "briefing_note"]
TODAY = datetime.date.today().isoformat()

CATEGORIES = {
    "Engineering & AI": (
        "engineer", "engineering", "developer", "frontend", "backend",
        "full stack", "devops", "artificial intelligence", " ai ",
        "architect", "infrastructure", "programmer", "software",
    ),
    "Design & Creative": (
        "design", "designer", "creative", "ui", "ux", "illustrat",
        "animat", "graphic", "product designer",
    ),
    "Operations": (
        "operation", "ops", "project man", "customer success", "recruit",
        "analyst", "chief of staff", "logistics", "workflow", "people",
        "human resources", "sales", "account executive", "finance",
    ),
    "Product": (
        "product", "growth", "marketing", "partnership", "analytics",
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
            "User-Agent": "SignalPulseFeed/1.1 (+https://signalpulse-sigma-pink.vercel.app)",
        },
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        return response.read()


def clean(value):
    return " ".join(str(value or "").split())


def classify_track(role, tags=""):
    haystack = f" {clean(role).casefold()} {clean(tags).casefold()} "
    for track, keywords in CATEGORIES.items():
        if any(keyword in haystack for keyword in keywords):
            return track
    return "Operations"


def make_briefing(source, company, role, tags, url):
    company = clean(company)
    role = clean(role)
    url = clean(url)
    if not company or not role or not url:
        return None
    if not url.startswith("https://"):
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
        "source": source,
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
        raise ValueError("Remote OK returned an unexpected payload")

    items = []
    for job in jobs[1:]:
        if not isinstance(job, dict):
            continue
        item = make_briefing(
            "Remote OK",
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
        item = make_briefing(
            "We Work Remotely",
            company,
            role,
            categories,
            fields.get("link"),
        )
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
    if not items:
        raise ValueError("Refusing to overwrite public feed files with an empty feed")

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    feed = {
        "updated": TODAY,
        "mode": "public_account_and_market_briefings",
        "total": len(items),
        "items": items,
    }

    csv_path = os.path.join(OUTPUT_DIR, "feed.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(items)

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

    teaser = (
        f"Daily Public Hiring & Market Briefing: {len(items)} public listings "
        f"across {', '.join(companies)} for internal research."
    )
    teaser_path = os.path.join(OUTPUT_DIR, "daily_teaser.txt")
    with open(teaser_path, "w", encoding="utf-8") as output:
        output.write(teaser + "\n")


def load_source(label, url, accept, parser):
    try:
        payload = fetch(url, accept)
        items = parser(payload)
        print(f"{label}: fetched {len(items)} usable listings")
        return items
    except Exception as error:
        print(f"WARNING: {label} fetch/parse failed; continuing with the other source: {error}")
        return []


def main():
    remoteok_items = load_source(
        "Remote OK",
        REMOTEOK_URL,
        "application/json",
        remoteok_briefings,
    )
    wwr_items = load_source(
        "We Work Remotely",
        WEWORKREMOTELY_URL,
        "application/rss+xml, application/xml, text/xml",
        weworkremotely_briefings,
    )

    items = deduplicate(remoteok_items + wwr_items)
    if not items:
        raise SystemExit(
            "ERROR: both sources returned zero usable listings; existing public/data files were left unchanged."
        )

    write_outputs(items)
    print(f"Wrote {len(items)} unique briefings to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
