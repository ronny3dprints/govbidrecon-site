"""Is everything the app reads fresh and complete? Prints OK or PROBLEM lines. Usage: git pull, then python scripts/check.py"""
import glob, json, os, sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from fetch_past import lookup

D = os.path.join(os.path.dirname(__file__), "..", "data")
load = lambda n: json.load(open(os.path.join(D, n), encoding="utf-8"))
bad = 0


def say(ok, text):
    global bad
    bad += not ok
    print(("OK       " if ok else "PROBLEM  ") + text)


j = load("contracts.json")
C, now = j["contracts"], datetime.now(timezone.utc)
hours = (now - datetime.fromisoformat(j["updated"])).total_seconds() / 3600
say(hours < 30, f"contracts updated {hours:.0f} hours ago")
live = [c for c in C if datetime.fromisoformat(c["d"]) > now]
say(len(live) > 2500, f"{len(live)} open contracts")
files = load("files.json")
recent = [c for c in live if (now.date() - datetime.fromisoformat(c["p"]).date()).days <= 7]
seen = sum(c["id"] in files for c in recent)
say(seen >= .7 * len(recent), f"documents checked for {seen} of {len(recent)} contracts from the last 7 days (needs the SAM.gov key)")
makers, codes = load("makers.json"), {m[0] for c in live for m in c.get("m", [])}
say(len(codes) > 100, f"{len(codes)} approved-source codes found in listings")
say(sum(k in makers for k in codes) >= .8 * len(codes), f"{sum(bool(makers.get(k)) for k in codes)} of {len(codes)} approved sources have a company name (needs the SAM.gov key)")
past = {}
for f in glob.glob(os.path.join(D, "past", "*.json")):
    past.update(json.load(open(f, encoding="utf-8")))
want = {k for c in live if (k := lookup(c))}
say(sum(k in past for k in want) >= .7 * len(want), f"past awards ready for {sum(k in past for k in want)} of {len(want)} lookups")
print("ALL GOOD" if not bad else f"{bad} PROBLEM(S)")
