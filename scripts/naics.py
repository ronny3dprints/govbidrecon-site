"""One-time helper: make data/naics.json (code -> title) from the Census Bureau's 2022 list."""
import io, json, os, urllib.request
import openpyxl
URL = "https://www.census.gov/naics/2022NAICS/6-digit_2022_Codes.xlsx"
req = urllib.request.Request(URL, headers={"User-Agent": "GovBidRecon (govbidrecon.com)"})
rows = openpyxl.load_workbook(io.BytesIO(urllib.request.urlopen(req, timeout=120).read()), read_only=True).active.iter_rows(values_only=True)
out = {str(r[0]).strip(): " ".join(str(r[1]).split()) for r in rows if r and r[0] and len(r) > 1 and r[1] and str(r[0]).strip().isdigit() and len(str(r[0]).strip()) == 6}
assert len(out) > 900, len(out)
json.dump(out, open(os.path.join(os.path.dirname(__file__), "..", "data", "naics.json"), "w"), separators=(",", ":"))
print(len(out), "codes")
