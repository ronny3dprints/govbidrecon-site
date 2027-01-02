"""Download SAM.gov's public Contract Opportunities file and write data/contracts.json.

No API key is needed. If anything looks wrong the script stops with an error and
the previous contracts.json stays in place.
Usage: python scripts/fetch_contracts.py [local.csv]
"""
import csv, html, json, os, re, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone

URL = ("https://sam.gov/api/prod/fileextractservices/v1/api/download/"
       "Contract%20Opportunities/datagov/ContractOpportunitiesFullCSV.csv?privacy=Public")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "contracts.json")
MIN_ROWS = 500
TYPES = {"solicitation", "combined synopsis/solicitation"}
NEEDED = {"NoticeId", "Title", "Sol#", "Department/Ind.Agency", "PostedDate", "Type",
          "SetASideCode", "ResponseDeadLine", "NaicsCode", "PopCity", "PopState", "Active", "Description"}
GROUP = {"SBA": "SB", "SBP": "SBP", "8A": "8A", "8AN": "8A", "HZC": "HZ", "HZS": "HZ",
         "SDVOSBC": "SDV", "SDVOSBS": "SDV", "WOSB": "WO", "WOSBSS": "WO",
         "EDWOSB": "ED", "EDWOSBSS": "ED", "": "NO", "NONE": "NO"}
SOLE = {"8AN", "HZS", "SDVOSBS", "WOSBSS", "EDWOSBSS", "VSS"}


def when(text):
    """Parse SAM.gov's date styles. Returns an aware datetime, or None."""
    text = (text or "").strip()
    if not text:
        return None
    if len(text) > 3 and text[-3] in "+-" and ":" in text:   # "...-05" -> "...-05:00"
        text += ":00"
    try:
        d = datetime.fromisoformat(text)
    except ValueError:
        try:
            d = datetime.strptime(text[:10], "%m/%d/%Y")
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def name(text):
    text = " ".join((text or "").split())
    return text.title() if text.isupper() else text


def agency(text):
    """'VETERANS AFFAIRS, DEPARTMENT OF' -> 'Department of Veterans Affairs'"""
    text = name(text)
    m = re.fullmatch(r"(.+), (.+ (?:of|of the))", text, re.I)
    text = f"{m[2]} {m[1]}" if m else text
    return re.sub(r"\b(Of|The|And|For)\b", lambda m: m[0].lower(), re.sub(r"^Dept\b", "Department", text))


def about(text, limit=600):
    """The agency's description as short plain text."""
    text = re.sub(r"<(br|/p|/li|/div)[^>]*>", " ", html.unescape(text or ""), flags=re.I)
    text = " ".join(html.unescape(re.sub(r"<[a-zA-Z/!][^>]*>", "", text)).replace("\ufffd", "").split())
    if text.startswith("http"):
        return ""
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "..."


def makers(text):
    """DLA's approved manufacturers: 'Approved source is 00736 203539-826.' -> [["00736", "203539-826"]]"""
    m = re.search(r"Approved sources? (?:is|are) (.+?)(?:\.?\s*$|\. (?=[A-Z][a-z]))", " ".join((text or "").split()))
    pairs = [s.strip().split(" ", 1) for s in m[1].split(";")] if m else []
    return [[p[0], p[1].strip() if len(p) > 1 else ""] for p in pairs if re.fullmatch(r"[0-9A-Z]{5}", p[0]) and re.search(r"\d", p[0])][:12]


def phone(text):
    """(717) 605-5834 when it is a US number, with any extension. Other numbers stay as the agency typed them."""
    text = " ".join((text or "").split())
    m = re.fullmatch(r"\+?1?[\s.-]*\(?([2-9]\d\d)\)?[\s.-]*(\d{3})[\s.-]*(\d{4})(?:\s*(?:x|ext\.?)\s*(\d+))?(?:\s*\(.*\))?", text, re.I)
    if m:
        return f"({m[1]}) {m[2]}-{m[3]}" + (f" x{m[4]}" if m[4] else "")
    return text[:40] if len(re.sub(r"\D", "", text).strip("0")) >= 7 else ""


def person(text):
    """The name alone. Some agencies type a phone number, an email or instructions in the name box."""
    text = " ".join((text or "").split())
    if re.match(r"(telephone|phone|electronic mail|e-?mail|facsimile|fax|questions)\b", text, re.I):
        return ""
    text = re.split(r"\s*\S+@\S+|,? *N\d{3}\.\d+|,? *(?:Phone|Fax|Email)\b|,? *\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}", text)[0]
    return name(text)[:60].strip(" ,-")


def contacts(r):
    """The contracting people SAM.gov lists: [[name, email, phone, title], ...], the main contact first."""
    out = []
    for who in ("Primary", "Secondary"):
        get = lambda k: " ".join((r.get(f"{who}Contact{k}") or "").split())
        email = re.search(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+", get("Email"))
        typed = re.match(r"(?:tele)?phone: *(.+)", get("Fullname"), re.I)      # the Navy puts the number in the name box
        row = [person(get("Fullname")), email[0].lower() if email else "", phone(get("Phone")) or phone(typed and typed[1]), name(get("Title"))[:80]]
        if (row[1] or row[2]) and not any(row[1] == o[1] and row[2] == o[2] for o in out):
            out.append(row)
    return out


def convert(rows, now):
    best = {}
    for r in rows:
        if (r["Active"] or "").strip().lower() != "yes" or (r["Type"] or "").strip().lower() not in TYPES:
            continue
        due, posted = when(r["ResponseDeadLine"]), when(r["PostedDate"])
        if not due or not posted or due <= now or not (r["NoticeId"] or "").strip():
            continue
        code = (r["SetASideCode"] or "").strip().upper()
        item = {"id": r["NoticeId"].strip(), "sol": (r["Sol#"] or "").strip(), "t": " ".join(r["Title"].split()),
                "ag": agency(r["Department/Ind.Agency"]), "c": name(r["PopCity"]),
                "s": (r["PopState"] or "").strip().upper()[:2], "sa": GROUP.get(code, "OT"),
                "so": int(code in SOLE), "n": (r["NaicsCode"] or "").strip()[:6],
                "p": posted.date().isoformat(), "d": due.isoformat(),
                "pi": int("piee" in (r["Description"] or "").lower()), "x": about(r["Description"])}
        if made := makers(about(r["Description"], 10**6)):
            item["m"] = made
        if people := contacts(r):
            item["k"] = people
        key = item["sol"].lower() or item["id"]          # keep only the newest version of each solicitation
        if key not in best or posted > best[key][0]:
            best[key] = (posted, item)
    return sorted((v[1] for v in best.values()), key=lambda i: i["d"])


def main():
    csv.field_size_limit(10**8)
    path = sys.argv[1] if len(sys.argv) > 1 else None
    if not path:
        path = os.path.join(tempfile.gettempdir(), "sam.csv")
        req = urllib.request.Request(URL, headers={"User-Agent": "GovBidRecon nightly update (govbidrecon.com)"})
        with urllib.request.urlopen(req, timeout=600) as r, open(path, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
    now = datetime.now(timezone.utc)
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        missing = NEEDED - set(reader.fieldnames or [])
        if missing:
            sys.exit(f"SAM.gov changed its file. Missing columns: {sorted(missing)}")
        items = convert(reader, now)
    if len(items) < int(os.environ.get("MIN_ROWS", MIN_ROWS)):
        sys.exit(f"Only {len(items)} open contracts found, so the old list was kept.")
    out = os.environ.get("OUT", OUT)
    with open(out + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"updated": now.isoformat(timespec="seconds"), "contracts": items}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(out + ".tmp", out)
    # A short list for the phone's background check
    since = (now - timedelta(days=4)).date().isoformat()
    with open(os.path.join(os.path.dirname(out), "new.json"), "w", encoding="utf-8") as f:
        json.dump({"updated": now.isoformat(timespec="seconds"), "contracts": [i for i in items if i["p"] >= since]}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Saved {len(items)} open contracts, {os.path.getsize(out)/1e6:.1f} MB, {sum('k' in i for i in items)} with a contact")


if __name__ == "__main__":
    main()
