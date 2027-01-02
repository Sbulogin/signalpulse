import datetime
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

REMOTEOK_URL = "https://remoteok.com/api"
WEWORKREMOTELY_URL = "https://weworkremotely.com/categories/remote-programming-jobs.rss"
TODAY = datetime.date.today().isoformat()

CATEGORIES = {
    "Engineering & AI": (
        r"\b(engineer|engineering|developer|frontend|backend|full[ -]?stack|devops|"
        r"artificial intelligence|ai|architect|infrastructure|programmer|software|"
        r"machine learning|security engineer|data engineer)\b",
    ),
    "Design & Creative": (
        r"\b(design|designer|creative|ui|ux|illustrator|animator|graphic|visual|"
        r"art director|motion design)\b",
    ),
    "Product": (
        r"\b(product manager|product owner|product management|growth manager|"
        r"product operations|product marketing|marketing)\b",
    ),
    "Operations": (
        r"\b(operations|ops|project manager|customer success|recruiter|recruiting|"
        r"analyst|chief of staff|logistics|workflow|people operations|human resources|"
        r"sales|account executive|account director|business development|finance|"
        r"administration|support)\b",
    ),
}

def fetch(url, accept):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": accept,
            "User-Agent": "SignalPulseFeed/2.0 (+https://signalpulse-sigma-pink.vercel.app)",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()

def clean(value):
    return " ".join(str(value or "").split())

def classify_track(role, tags=""):
    # Match whole words in the role first. Avoid substring collisions such as
    # the letters "ui" inside "acquisition". Tags are only a secondary signal.
    role_text = clean(role).casefold()
    tag_text = clean(tags).casefold()
    for track, patterns in CATEGORIES.items():
        if any(re.search(pattern, role_text, re.IGNORECASE) for pattern in patterns):
            return track
    for track, patterns in CATEGORIES.items():
        if any(re.search(pattern, tag_text, re.IGNORECASE) for pattern in patterns):
            return track
    return "Operations"

def make_briefing(source, company, role, tags, url):
    company, role, url = clean(company), clean(role), clean(url)
    if not company or not role or not url or not url.startswith("https://"):
        return None
    tag_list, seen = [], set()
    for tag in tags or []:
        value = clean(tag)
        key = value.casefold()
        if value and key not in seen:
            seen.add(key)
            tag_list.append(value)
    track = classify_track(role, " ".join(tag_list))
    note = (
        f"Public listing: {company} is advertising a {role} role. "
        "This is a hiring signal only; it does not establish purchasing intent "
        "or confirm the company's internal plans."
    )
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
            "Remote OK", job.get("company"), job.get("position") or job.get("role"),
            job.get("tags") or [], job.get("url")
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
        fields, categories = {}, []
        for child in elem:
            name = child.tag.rsplit("}", 1)[-1]
            value = clean(child.text)
            if name == "category" and value:
                categories.append(value)
            elif name not in fields and value:
                fields[name] = value
        title = fields.get("title", "")
        if ":" not in title:
            continue
        company, role = title.split(":", 1)
        item = make_briefing("We Work Remotely", company, role, categories, fields.get("link"))
        if item:
            items.append(item)
    return items

def deduplicate(items):
    unique, seen = [], set()
    for item in items:
        key = (item["company"].casefold(), item["role"].casefold(), item["url"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique

def publish_to_supabase(items):
    base = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    key = os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or ""
    if not base or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY GitHub secrets are required")
    records = []
    for item in items:
        record = dict(item)
        record["id"] = hashlib.sha256(item["url"].encode("utf-8")).hexdigest()
        records.append(record)
    headers = {"apikey": key, "Content-Type": "application/json"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    request = urllib.request.Request(
        base + "/rest/v1/rpc/replace_briefings",
        data=json.dumps({"p_items": records}).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            if response.status not in (200, 204):
                raise RuntimeError(f"Supabase returned HTTP {response.status}")
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Supabase publishing failed ({error.code}): {detail}") from error
    print(f"Published {len(records)} private briefings to Supabase")

def load_source(label, url, accept, parser):
    try:
        payload = fetch(url, accept)
        items = parser(payload)
        print(f"{label}: fetched {len(items)} usable listings")
        return items
    except Exception as error:
        print(f"WARNING: {label} fetch/parse failed; continuing with other source: {error}")
        return []

def main():
    remoteok_items = load_source("Remote OK", REMOTEOK_URL, "application/json", remoteok_briefings)
    wwr_items = load_source(
        "We Work Remotely", WEWORKREMOTELY_URL,
        "application/rss+xml, application/xml, text/xml", weworkremotely_briefings
    )
    items = deduplicate(remoteok_items + wwr_items)
    if not items:
        raise SystemExit("ERROR: no usable listings; existing private feed was left unchanged.")
    publish_to_supabase(items)

if __name__ == "__main__":
    main()
