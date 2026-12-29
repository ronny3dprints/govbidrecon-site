"""Look up past awards ahead of time, so the app can show them at once.

Reads data/contracts.json, asks USAspending.gov (official, no key) and writes 64 small files, data/past/0.json to 63.json:
{"lookup key": {"w": what was searched, "n": awards, "more": more exist, "q": [25%, middle, 75%], "c": winners,
                "top": [[name, awards, dollars]], "last": [[dollars, name, date, agency, item, award id]], "at": day looked up}}
New lookups come first, then the oldest are refreshed. Work is saved as it goes. The app looks up anything missing by itself.
"""
import json, os, re, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

API = os.environ.get("PAST_API", "https://api.usaspending.gov/api/v2/search/spending_by_award/")
DATA = os.environ.get("DATA", os.path.join(os.path.dirname(__file__), "..", "data"))
SECONDS, WORKERS, FRESH_DAYS = int(os.environ.get("SECONDS_MAX", 6000)), 5, 30
FIELDS = ["Award ID", "Recipient Name", "Award Amount", "Description", "Start Date", "Awarding Sub Agency", "generated_internal_id"]


def words(title, parts):
    return ",".join(re.sub(r"\s*,\s*", ",", title).split(",")[:parts])[:40]


def lookup(c):
    """The same key the app works out for a contract (see pastKey in the app), or None."""
    title = re.sub(r"^[A-Z0-9]{1,4}--", "", c["t"])
    if re.match(r"3[1-3]|4[2-5]", c["n"]):
        return "G|" + words(title, 2) + "|" + ("D" if re.match(r"(Department|Dept) of Defense", c["ag"], re.I) else "") + "|" + c["n"]
    return "S|" + c["n"] + "|" + (c["s"] if re.fullmatch(r"[A-Z]{2}", c["s"]) else "") if c["n"] else None


def shard(key):
    h = 7
    for ch in key:
        h = (h * 31 + ord(ch)) % 99991
    return h % 64


def ask(filters):
    today = date.today()
    f = {"award_type_codes": ["A", "B", "C", "D"], "time_period": [{"start_date": f"{today.year - 5}-{today:%m}-01", "end_date": today.isoformat()}], **filters}
    body = json.dumps({"filters": f, "fields": FIELDS, "sort": "Start Date", "order": "desc", "limit": 100, "page": 1}).encode()
    for wait in (3, 15, 0):
        try:
            req = urllib.request.Request(API, body, {"Content-Type": "application/json", "User-Agent": "GovBidRecon nightly update (govbidrecon.com)"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, ValueError, ConnectionError):
            if not wait:
                raise
            time.sleep(wait)


def summary(reply, what, first=""):
    rows = []
    for x in reply.get("results") or []:
        who, usd = x.get("Recipient Name") or "", x.get("Award Amount") or 0
        if who and usd > 0 and not re.match(r"REDACTED|MULTIPLE|MISCELLANEOUS", who, re.I):
            rows.append([round(usd, 2), who, x.get("Start Date") or "", x.get("Awarding Sub Agency") or "",
                         re.sub(r"^\d+!", "", x.get("Description") or "").strip()[:110], x.get("generated_internal_id") or ""])
    rows = [r for r in rows if first and r[4].upper().startswith(first)] or rows
    if not rows:
        return None
    usd, win = sorted(r[0] for r in rows), {}
    for r in rows:
        w = win.setdefault(r[1], [r[1], 0, 0])
        w[1] += 1
        w[2] = round(w[2] + r[0], 2)
    at = lambda q: usd[int((len(usd) - 1) * q + .5)]
    return {"w": what, "n": len(rows), "more": int(bool((reply.get("page_metadata") or {}).get("hasNext"))), "q": [at(.25), at(.5), at(.75)],
            "c": len(win), "top": sorted(win.values(), key=lambda w: -w[2])[:5], "last": rows[:10]}


def find(key):
    kind, a, b = key.split("|", 2)
    out = None
    if kind == "G":
        b, naics = b.split("|")
        dod = {"agencies": [{"type": "awarding", "tier": "toptier", "name": "Department of Defense"}]} if b else {}
        first = a.split(",")[0].strip().upper()
        for kw in dict.fromkeys((a, words(a, 1))):
            if len(kw) > 2 and not out:
                out = summary(ask({"keywords": [kw], **dod}), f'items named "{kw}"', first)
        if not out:
            out = summary(ask({"naics_codes": {"require": [naics]}}), f"work under NAICS {naics}")
    else:
        small = {"naics_codes": {"require": [a]}, "recipient_type_names": ["small_business"]}
        if b:
            out = summary(ask({**small, "place_of_performance_locations": [{"country": "USA", "state": b}]}), f"work under NAICS {a} in {b}, small businesses only")
        if not out:
            out = summary(ask(small), f"work under NAICS {a}, small businesses only")
    return {**(out or {"n": 0}), "at": date.today().isoformat()}


def main():
    with open(os.path.join(DATA, "contracts.json"), encoding="utf-8") as f:
        contracts = json.load(f)["contracts"]
    want = list(dict.fromkeys(k for c in sorted(contracts, key=lambda c: "m" not in c) if (k := lookup(c))))   # named suppliers first
    folder = os.path.join(DATA, "past")
    os.makedirs(folder, exist_ok=True)
    have = {}
    for i in range(64):
        path = os.path.join(folder, f"{i}.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                have.update(json.load(f))
    have = {k: v for k, v in have.items() if k in set(want)}
    today = date.today()
    old = sorted((k for k, v in have.items() if (today - date.fromisoformat(v["at"])).days >= FRESH_DAYS), key=lambda k: have[k]["at"])
    todo = [k for k in want if k not in have] + old
    print(f"{len(want)} lookups needed, {len(todo)} to do", flush=True)

    def save():
        files = [{} for _ in range(64)]
        for k in sorted(have):
            files[shard(k)][k] = have[k]
        for i, part in enumerate(files):
            path = os.path.join(folder, f"{i}.json")
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(part, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(path + ".tmp", path)

    stop, failed = time.time() + SECONDS, 0

    def one(k):
        if time.time() > stop:
            return k, None
        try:
            return k, find(k)
        except Exception as e:
            return k, type(e).__name__

    with ThreadPoolExecutor(WORKERS) as pool:
        for n in range(0, len(todo), 100):
            if time.time() > stop or failed > 60:
                break
            for k, v in pool.map(one, todo[n:n + 100]):
                if isinstance(v, dict):
                    have[k] = v
                elif v:
                    failed += 1
            save()
            print(f"{min(n + 100, len(todo))} done, {failed} failed", flush=True)
    save()
    print(f"{sum(k in have for k in want)} of {len(want)} ready, {sum(bool(v['n']) for v in have.values())} with past awards")


if __name__ == "__main__":
    main()
