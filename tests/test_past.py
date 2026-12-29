import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import fetch_past as p

C = {"t": "25--GUARD, BRUSH,VEHICULAR", "ag": "Department of Defense", "n": "336390", "s": ""}
assert p.lookup(C) == "G|GUARD,BRUSH|D|336390"
assert p.lookup({"t": "Janitorial", "ag": "X", "n": "561720", "s": "NY"}) == "S|561720|NY"
assert p.lookup({"t": "x", "ag": "X", "n": "", "s": ""}) is None
row = lambda who, usd, d="GUARD,BRUSH": {"Recipient Name": who, "Award Amount": usd, "Description": "85!" + d, "Start Date": "2026-01-02"}
asked = []
def fake(f):
    asked.append(f)
    return {"results": [] if "keywords" in f and "," in f["keywords"][0] else [row("A", 10), row("A", 30), row("B", 100), row("NOISE", 9e9, "HAIR CLIPPER"), row("REDACTED", 5), row("Z", 0)], "page_metadata": {"hasNext": True}}
p.ask = fake
r = p.find(p.lookup(C))
assert (r["n"], r["c"], r["q"], r["top"][0], r["w"], r["more"]) == (3, 2, [30, 30, 100][:0] or [r["q"][0], 30, r["q"][2]], ["B", 1, 100], 'items named "GUARD"', 1), r
assert len(asked) == 2 and asked[0]["agencies"]
print("past ok", p.shard(p.lookup(C)))
