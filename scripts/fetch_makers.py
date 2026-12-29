"""Turn DLA's approved-manufacturer (CAGE) codes into company names, with SAM.gov's official public entity API.

Writes data/makers.json: {"00736": ["Company", "City", "ST", "website"]}. An empty list means SAM.gov has no public record.
Known companies are kept and only new codes are asked for. On the 1st of the month everything is refreshed.
"""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request
from datetime import date

API = os.environ.get("SAM_ENTITY_API", "https://api.sam.gov/entity-information/v3/entities")
DATA = os.environ.get("DATA", os.path.join(os.path.dirname(__file__), "..", "data"))
MAX_CALLS = 250
SMALL = {"of", "and", "the", "for"}
WORDS = {"OF", "AND", "THE", "FOR", "INC", "LTD", "AIR", "NEW", "SAN", "BAY", "OAK", "BOX", "TOP", "BIG", "RED", "SEA", "SUN", "VAN", "LOS", "LAS", "LA", "EL", "ST", "FT", "PRO", "ALL", "ONE", "CAR", "GAS", "OIL", "FAN", "CO"}


def neat(text):
    text = " ".join((text or "").split())
    if not text.isupper():
        return text
    words = [w.lower() if w.lower() in SMALL and i else w if re.search(r"[&\d]|\w\.\w", w) or w.strip(",.") == "LLC" or len(w) < 4 and w not in WORDS
             else w.capitalize() for i, w in enumerate(text.split())]
    return " ".join(words)


def site(url):
    url = (url or "").strip()
    if url and not re.match(r"https?://", url, re.I):
        url = "https://" + url
    return url if re.fullmatch(r"https?://[\w.-]+\.[a-z]{2,}(?:[/?#][^\s\"'<>]*)?", url, re.I) else ""


def ask(codes, key):
    q = {"api_key": key, "cageCode": "[" + "~".join(codes) + "]", "includeSections": "entityRegistration,coreData", "size": 10}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q, safe="[]~,"), headers={"User-Agent": "GovBidRecon nightly update (govbidrecon.com)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        rows = json.load(r).get("entityData") or []
    found = {}
    for e in rows:
        g, core = e.get("entityRegistration") or {}, e.get("coreData") or {}
        at = core.get("physicalAddress") or {}
        if g.get("cageCode") in codes and g.get("legalBusinessName"):
            state = (at.get("stateOrProvinceCode") or "") if at.get("countryCode") in ("USA", None) else at["countryCode"]
            found[g["cageCode"]] = [neat(g["legalBusinessName"]), neat(at.get("city")), state, site((core.get("entityInformation") or {}).get("entityURL"))]
    return found


def main():
    key = os.environ.get("SAM_API_KEY", "").strip()
    if not key:
        print("No SAM_API_KEY secret, so manufacturer names were skipped.")
        return
    with open(os.path.join(DATA, "contracts.json"), encoding="utf-8") as f:
        count = {}
        for c in json.load(f)["contracts"]:
            for cage in {m[0] for m in c.get("m", [])}:
                count[cage] = count.get(cage, 0) + 1
    path = os.path.join(DATA, "makers.json")
    old = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
    todo = sorted((c for c in count if c not in old or date.today().day == 1), key=lambda c: -count[c])   # most used first
    for n in range(0, min(len(todo), MAX_CALLS * 10), 10):
        batch = todo[n:n + 10]
        try:
            got = ask(batch, key)
        except urllib.error.HTTPError as e:          # never print the address: it holds the key
            print(f"SAM.gov answered {e.code} after {n} codes: {e.read(200).decode(errors='replace').replace(key, '***')}")
            break
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            print(f"Stopped after {n} codes ({type(e).__name__})")
            break
        for c in batch:
            old[c] = got.get(c) or old.get(c) or []
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(old, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    os.replace(path + ".tmp", path)
    print(f"{sum(c in old for c in count)} of {len(count)} manufacturer codes checked, {sum(bool(old.get(c)) for c in count)} with a company name")


if __name__ == "__main__":
    main()
