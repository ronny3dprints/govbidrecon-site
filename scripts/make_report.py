"""Turn a Recon Report (the Premium edition's HTML) into the file the app reads.

Usage: python scripts/make_report.py premium.html edits.json report.json
edits.json (optional facts and corrections, by solicitation number): {"intro": "...", "leads": {"SOL": {"why": "...", "st": "MA", "go": ["..."], "skip": ["..."]}}}
Deadlines are not copied: the app shows SAM.gov's current ones. Only links to government sites are kept.
"""
import html, json, re, sys


def text(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split()).replace(" ,", ",").replace(" .", ".")


def gov(s):
    m = re.search(r'href="(https://[\w.-]+\.(?:gov|mil)/[^"]*)"', s)
    return html.unescape(m[1]) if m else ""


def convert(page, edits):
    head = re.search(r"Issue #(\d+)", page)
    week = re.search(r"(Week of [A-Z][a-z]+ \d+, \d{4})", page)
    split = page.find("PREMIUM EDITION — ")
    leads = []
    for m in re.finditer(r"<p><strong>(\d+)\. (.+?)</strong><br>(.+?)</p>", page, re.S):
        body = m[3]
        sol = re.search(r"Solicitation ([\w-]+)", body)
        why = re.search(r"Why it matters:</em>(.+?)(?:<br>|$)", body, re.S)
        if not sol or not why:
            sys.exit(f"Lead {m[1]} is missing its solicitation number or its 'Why it matters'.")
        lead = {"sol": sol[1], "t": re.sub(r"\s*\([^)]*(?:TODAY|EXTENDED)[^)]*\)", "", text(m[2])), "why": text(why[1]), "free": int(m.start() < split)}
        lead.update((edits.get("leads") or {}).get(sol[1]) or {})
        leads.append(lead)
    unknown = set(edits.get("leads") or {}) - {l["sol"] for l in leads}
    if unknown:
        sys.exit(f"Edits for leads that are not in the report: {unknown}")

    def items(part, tag):
        out = []
        for m in re.finditer(rf"<{tag}><strong>(.+?)</strong>(.+?)</{tag}>", part, re.S):
            body = text(re.sub(r"<a .*?</a>", "", m[2], flags=re.S)).lstrip("| ")
            body = re.sub(r"[;,]?\s*(?:Verify on SAM\.gov; )?secondary listing:\s*$", "", body, flags=re.I)
            out.append({"h": text(m[1]).rstrip("."), "p": body, "u": gov(m[2])})
        return out

    ahead = page[page.find("On the horizon"):page.find("</ul>")] + "</ul>"
    news = page[page.rfind("news affecting contractors"):]
    radar = re.search(r"<em>Also on the radar:</em>(.+?)</p>", news, re.S)
    more = [{"h": text(m[1]), "p": text(m[2]).lstrip("— ,"), "u": ""} for m in re.finditer(r"<strong>(.+?)</strong>(.*?)(?=<strong>|$)", radar[1], re.S)] if radar else []
    out = {"no": int(head[1]), "week": week[1], "intro": edits.get("intro") or text(re.search(r"<p>(Hey.+?)</p>", page, re.S)[1]),
           "leads": leads, "ahead": items(ahead, "li"), "news": items(news, "p"), "more": more}
    if len(leads) < 5 or not out["news"]:
        sys.exit(f"Only {len(leads)} leads and {len(out['news'])} news items found. Is this the Premium edition?")
    return out


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        page = f.read()
    with open(sys.argv[2], encoding="utf-8") as f:
        edits = json.load(f)
    r = convert(page, edits)
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    print(f"Issue {r['no']}: {len(r['leads'])} leads, {len(r['ahead'])} upcoming, {len(r['news'])} news, {len(r['more'])} short items")
