"""Add attachment links to the contract list, using SAM.gov's official API.

Writes data/files.json: {"notice id": [["file name", "id or url"], ...]}. An empty list means no attachments.
Needs the SAM_API_KEY secret. Without it, this step is skipped and the app points people to SAM.gov.
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from email.message import Message

API = os.environ.get("SAM_API", "https://api.sam.gov/opportunities/v2/search")
DATA = os.environ.get("DATA", os.path.join(os.path.dirname(__file__), "..", "data"))
DAYS, MAX_CALLS, MAX_NAMES = 120, 120, int(os.environ.get("MAX_NAMES", 15000))
NAME_SECONDS = 600
SHORT = re.compile(r"^https://sam\.gov/api/prod/opps/v3/opportunities/resources/files/([0-9a-f]{32})/download$")
AGENT = {"User-Agent": "GovBidRecon nightly update (govbidrecon.com)"}


def pages(key):
    """Every open solicitation of the last few months. Stops early, without failing, if SAM.gov says no."""
    calls = 0
    for kind in ("o", "k"):
        offset = 0
        while calls < MAX_CALLS:
            q = {"api_key": key, "limit": 1000, "offset": offset, "ptype": kind,
                 "postedFrom": (date.today() - timedelta(DAYS)).strftime("%m/%d/%Y"), "postedTo": date.today().strftime("%m/%d/%Y")}
            calls += 1
            try:
                with urllib.request.urlopen(urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers=AGENT), timeout=120) as r:
                    j = json.load(r)
            except urllib.error.HTTPError as e:      # never print the address: it holds the key
                print(f"SAM.gov answered {e.code} on request {calls}: {e.read(200).decode(errors='replace').replace(key, '***')}")
                return
            except (urllib.error.URLError, TimeoutError, ValueError) as e:
                print(f"Request {calls} failed ({type(e).__name__})")
                return
            rows = j.get("opportunitiesData") or []
            print(f"{kind} page {offset}: {len(rows)} of {j.get('totalRecords')}", flush=True)
            yield from rows
            offset += 1
            if len(rows) < 1000:
                break


def title(url):
    """Ask for the file, read its name from the reply, and hang up without downloading it."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=15) as r:
            m = Message()
            m["Content-Disposition"] = r.headers.get("Content-Disposition") or ""
            name = m.get_filename()
        return " ".join(urllib.parse.unquote_plus(name).split())[:120] if name else ""
    except Exception:
        return ""


def main():
    key = os.environ.get("SAM_API_KEY", "").strip()
    if not key:
        print("No SAM_API_KEY secret yet, so attachments were skipped.")
        return
    want = {c["id"] for c in json.load(open(os.path.join(DATA, "contracts.json"), encoding="utf-8"))["contracts"]}
    path = os.path.join(DATA, "files.json")
    old = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    names = {f[1]: f[0] for files in old.values() for f in files if f[0]}
    out = {i: f for i, f in old.items() if i in want}
    for row in pages(key):
        if row.get("noticeId") in want:
            links = [u for u in row.get("resourceLinks") or [] if isinstance(u, str) and u.startswith("https://")]
            ids = [m[1] if (m := SHORT.match(u)) else u for u in links]
            out[row["noticeId"]] = [[names.get(i, ""), i] for i in ids]
    if not out:
        sys.exit("No attachment data came back, so nothing was changed.")

    def save():
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(path + ".tmp", path)

    save()                                       # links first; names are a bonus with a time limit
    todo = [f for files in out.values() for f in files if not f[0]][:MAX_NAMES]
    print(f"Links saved. Looking up {len(todo)} file names", flush=True)
    stop = time.time() + NAME_SECONDS

    def look(f):
        if time.time() < stop:
            f[0] = title(f[1] if f[1].startswith("https") else f"https://sam.gov/api/prod/opps/v3/opportunities/resources/files/{f[1]}/download")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(look, todo))
    save()
    n = [f for files in out.values() for f in files]
    print(f"{len(out)} of {len(want)} contracts checked, {len(n)} attachments, {sum(bool(f[0]) for f in n)} with names")


if __name__ == "__main__":
    main()
