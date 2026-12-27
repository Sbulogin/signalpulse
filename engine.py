import csv
import datetime
import json
import os
import urllib.request
import xml.etree.ElementTree as ET


REMOTEOK_URL = "https://remoteok.com/api"
WEWORKREMOTELY_URL = "https://weworkremotely.com/remote-jobs.rss"
OUTPUT_DIR = os.path.join("public", "data")
FIELDS = ["detected", "company", "role", "category", "tags", "url", "pitch"]
TODAY = datetime.date.today().isoformat()

CATEGORIES = {
    "Engineering & AI": (
        "engineer", "engineering", "developer", "software", "backend",
        "frontend", "full stack", "devops", "data", "machine learning",
        "artificial intelligence", " ai ", "security", "qa ", "quality assurance",
        "architect", "infrastructure",
    ),
    "Design & Creative": (
        "design", "designer", "creative", "ux", "ui ", "product designer",
        "illustrat", "animat", "graphic", "visual",
    ),
    "Growth & Sales": (
        "growth", "sales", "marketing", "account executive", "business development",
        "demand generation", "partnership", "revenue",
    ),
    "Product & Operations": (
        "product", "operation", "project manager", "program manager", "support",
        "customer success", "recruit", "human resources", " hr ", "finance",
        "analyst", "chief of staff",
    ),
}

PITCH_ANGLES = {
    "Engineering & AI": "Offer a faster path from technical hiring needs to qualified engineering talent.",
    "Design & Creative": "Show how to reach proven creative talent before the next launch deadline.",
    "Growth & Sales": "Connect their growth plans with a steady pipeline of sales and marketing talent.",
    "Product & Operations": "Help their team find the operators who can keep product delivery moving.",
}


def fetch(url, accept):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": accept,
            "User-Agent": "SignalPulseFeed/1.0 (+https://github.com/Sbulogin/signalpulse)",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def clean(value):
    return " ".join(str(value or "").split()).strip()


def classify(role):
    title = " " + clean(role).casefold() + " "
    for category, keywords in CATEGORIES.items():
        if any(keyword in title for keyword in keywords):
            return category
    return "Product & Operations"


def make_lead(company, role, tags, url):
    company = clean(company)
    role = clean(role)
    url = clean(url)
    if not company or not role or not url:
        return None

    tag_list = []
    for tag in tags:
        tag = clean(tag)
        if tag and tag.casefold() not in {existing.casefold() for existing in tag_list}:
            tag_list.append(tag)

    category = classify(role)
    return {
        "detected": TODAY,
        "company": company,
        "role": role,
        "category": category,
        "tags": ", ".join(tag_list),
        "url": url,
        "pitch": PITCH_ANGLES[category],
    }


def remoteok_leads(payload):
    jobs = json.loads(payload.decode("utf-8"))
    if not isinstance(jobs, list):
        raise ValueError("Remote OK returned an unexpected JSON payload.")

    leads = []
    for job in jobs[1:]:
        if not isinstance(job, dict):
            continue
        lead = make_lead(
            job.get("company"),
            job.get("position"),
            job.get("tags") or [],
            job.get("url"),
        )
        if lead:
            leads.append(lead)
    return leads


def weworkremotely_leads(payload):
    root = ET.fromstring(payload)
    leads = []
    for item in root.iter():
        if item.tag.rsplit("}", 1)[-1] != "item":
            continue

        fields = {}
        categories = []
        for child in item:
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
        lead = make_lead(company, role, categories, fields.get("link", ""))
        if lead:
            leads.append(lead)
    return leads


def deduplicate(leads):
    unique = []
    seen = set()
    for lead in leads:
        key = (lead["company"].casefold(), lead["role"].casefold())
        if key not in seen:
            seen.add(key)
            unique.append(lead)
    return unique


def write_outputs(leads):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(os.path.join(OUTPUT_DIR, "feed.csv"), "w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(leads)

    feed = {"updated": TODAY, "total": len(leads), "leads": leads}
    with open(os.path.join(OUTPUT_DIR, "feed.json"), "w", encoding="utf-8") as output:
        json.dump(feed, output, ensure_ascii=False, indent=2)
        output.write("\n")

    companies = []
    for lead in leads:
        if lead["company"] not in companies:
            companies.append(lead["company"])
        if len(companies) == 4:
            break

    if companies:
        teaser = (
            f"Today's SignalPulse: {len(leads)} fresh hiring signals from "
            f"{', '.join(companies)}. Find the teams building, designing, and growing "
            "their next big thing. #Hiring #B2B"
        )
    else:
        teaser = "Today's SignalPulse is refreshing. Check back soon for fresh hiring signals. #Hiring #B2B"

    with open("daily_teaser.txt", "w", encoding="utf-8") as output:
        output.write(teaser + "\n")


def main():
    remoteok = fetch(REMOTEOK_URL, "application/json")
    weworkremotely = fetch(WEWORKREMOTELY_URL, "application/rss+xml, application/xml, text/xml")
    leads = deduplicate(remoteok_leads(remoteok) + weworkremotely_leads(weworkremotely))
    write_outputs(leads)
    print(f"Wrote {len(leads)} unique leads for {TODAY}.")


if __name__ == "__main__":
    main()
