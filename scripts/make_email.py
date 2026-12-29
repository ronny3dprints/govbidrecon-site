"""Make the Recon Report emails from the same file the app reads.

Usage: python scripts/make_email.py report.json out_folder banner_address [app_link]
Writes free.html and premium.html. The sending service must fill in {{unsubscribe}} and {{address}} (the law requires both).
Closed leads are left out, and deadlines are SAM.gov's current ones, shown in Eastern time.
"""
import html, json, os, re, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(__file__)
E = lambda s: html.escape(str(s), quote=True)
bare = lambda s: re.sub(r"[^A-Z0-9]", "", s.upper())
KIND = {"SB": "Small business set-aside", "SBP": "Partial small business set-aside", "8A": "8(a) set-aside", "HZ": "HUBZone set-aside",
        "SDV": "SDVOSB set-aside", "WO": "WOSB set-aside", "ED": "EDWOSB set-aside", "NO": "Open to all", "OT": "Other set-aside"}
LOOK = {"free": dict(page="#eef0f3", bg="#ffffff", ink="#1a1a1a", soft="#555d66", line="#d9dde2", hot="#b8321f", link="#1f4fa3", strip="#0d1626", on="#ffffff", card="#f5f6f8", btn="#0d1626", btnon="#ffffff",
                    tag="REAL CONTRACTS. REAL OPPORTUNITIES. STRAIGHT TO YOU.", name="FREE EDITION"),
        "premium": dict(page="#070b14", bg="#0d1626", ink="#eeeeee", soft="#aeb7c4", line="#2a3850", hot="#c9a227", link="#8fb5ff", strip="#c9a227", on="#0d1626", card="#14203a", btn="#c9a227", btnon="#0d1626",
                       tag="DEEPER INSIGHTS. SMARTER DECISIONS. A COMPETITIVE EDGE.", name="PREMIUM EDITION")}


def due(c):
    d = datetime.fromisoformat(c["d"])
    if "T00:00" in c["d"]:
        return f"{d:%A, %B} {d.day}, {d.year}"
    d = d.astimezone(ZoneInfo("America/New_York"))
    return f"{d:%A, %B} {d.day}, {d.year}, {d.strftime('%I:%M %p').lstrip('0')} ET"


def build(r, contracts, kind, banner, app):
    k = LOOK[kind]
    now, paid = datetime.now(timezone.utc), kind == "premium"
    by = {bare(c["sol"]): c for c in contracts if datetime.fromisoformat(c["d"]) > now}
    leads = [(l, by[bare(l["sol"])]) for l in r["leads"] if bare(l["sol"]) in by]
    show = [x for x in leads if paid or x[0]["free"]]
    extra = len(leads) - len(show)
    p = lambda t, css="": f'<p style="margin:0 0 12px;{css}">{t}</p>'
    a = lambda u, t: f'<a href="{E(u)}" style="color:{k["link"]};font-weight:bold">{E(t)}</a>'
    h2 = lambda t: f'<tr><td style="padding:26px 24px 10px"><div style="border-top:3px solid {k["hot"]};padding-top:14px;font-size:20px;font-weight:bold">{E(t)}</div></td></tr>'
    btn = lambda u, t: (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr><td bgcolor="{k["btn"]}" style="border-radius:8px"><a href="{E(u)}" '
                        f'style="display:inline-block;padding:13px 22px;color:{k["btnon"]};font-weight:bold;text-decoration:none">{E(t)}</a></td></tr></table>')
    points = lambda t, x: (p(f'<b>{t}</b>', "margin-bottom:4px") + f'<ul style="margin:0 0 12px;padding-left:20px">{"".join(f"<li>{E(i)}</li>" for i in x)}</ul>') if x else ""

    def lead(n, l, c):
        body = (p(f'<b style="font-size:17px">{n}. {E(l["t"])}</b>', "margin-bottom:6px") + p(f'<b style="color:{k["hot"]}">Due {E(due(c))}</b><br>{E(KIND[c["sa"]])} &middot; {E(c["sol"])}', f'color:{k["soft"]};font-size:14px')
                + p(E(l["why"])) + (points("Bid if", l.get("go")) + points("Skip if", l.get("skip")) if paid else "") + a(f'https://sam.gov/opp/{c["id"]}/view', "See it on SAM.gov"))
        return f'<tr><td style="padding:0 24px 14px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td bgcolor="{k["card"]}" style="padding:16px;border-radius:10px">{body}</td></tr></table></td></tr>'

    story = lambda x: f'<tr><td style="padding:0 24px 16px">{p("<b>" + E(x["h"]) + "</b>", "margin-bottom:4px")}{p(E(x["p"][:1].upper() + x["p"][1:]), "margin-bottom:6px")}{a(x["u"], "Read the source") if x["u"] else ""}</td></tr>'
    rows = [f'<tr><td><img src="{E(banner)}" width="600" alt="The Recon Report by GovBidRecon" style="display:block;width:100%;height:auto;border:0"></td></tr>',
            f'<tr><td align="center" style="padding:28px 16px 22px"><div style="font-weight:bold;letter-spacing:7px"><span style="color:{k["hot"]}">&mdash;</span> THE <span style="color:{k["hot"]}">&mdash;</span></div>'
            f'<div style="font-family:\'Arial Black\',Arial,sans-serif;font-size:36px;font-weight:900;line-height:1.15">RECON REPORT</div><div style="font-size:11px;letter-spacing:2px;color:{k["hot"]};margin-top:8px">{k["tag"]}</div></td></tr>',
            f'<tr><td align="center" bgcolor="{k["strip"]}" style="padding:18px 16px;color:{k["on"]}"><div style="font-size:20px;font-weight:bold;letter-spacing:5px">{k["name"]}</div>'
            f'<div style="font-size:12px;letter-spacing:1px;margin-top:6px">Issue {E(r["no"])} &middot; {E(r["week"])}</div></td></tr>',
            f'<tr><td style="padding:24px 24px 0">{p(E(r["intro"]))}</td></tr>', h2(f"{len(show)} open contracts" if len(show) != 1 else "1 open contract")]
    rows += [lead(n, l, c) for n, (l, c) in enumerate(show, 1)]
    if not paid:
        more = [f"{extra} more open lead{'s' if extra != 1 else ''} this week"] if extra else []
        more += ["Bid or skip advice on every lead", "Past awards: who won and what they were paid", f"{len(r['ahead'])} upcoming opportunities"]
        rows.append(f'<tr><td style="padding:8px 24px 6px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td bgcolor="#0d1626" style="padding:20px;border-radius:10px;color:#ffffff">'
                    f'<b style="font-size:18px;color:#c9a227">Get the Premium Edition</b><ul style="margin:8px 0 14px;padding-left:20px">{"".join(f"<li>{E(x)}</li>" for x in more)}</ul>'
                    f'<p style="margin:0 0 14px">It comes with the GovBidRecon app membership, $1.99 a month.</p><a href="{E(app)}" style="display:inline-block;background:#c9a227;color:#0d1626;padding:13px 22px;border-radius:8px;font-weight:bold;text-decoration:none">Open the app</a></td></tr></table></td></tr>')
    elif r["ahead"]:
        rows += [h2("Coming up")] + [story(x) for x in r["ahead"]]
    rows += [h2("News that affects you")] + [story(x) for x in r["news"]]
    if r["more"]:
        rows += [h2("Also worth knowing")] + [story(x) for x in r["more"]]
    if paid:
        rows.append(f'<tr><td style="padding:10px 24px">{p("Open any lead in the app to see past awards, suppliers and subcontractors.")}{btn(app, "Open the app")}</td></tr>')
    rows.append(f'<tr><td style="padding:24px;font-size:13px;color:{k["soft"]}">{p("Always check the deadline and requirements on SAM.gov before you bid. GovBidRecon is an independent service and is not part of the U.S. government.")}'
                + p("Iron Vanguard Group LLC, d/b/a GovBidRecon<br>{{address}}") + f'<a href="{{{{unsubscribe}}}}" style="color:{k["link"]}">Unsubscribe</a></td></tr>')
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>The Recon Report, Issue {E(r["no"])}</title></head>'
            f'<body style="margin:0;padding:0;background:{k["page"]}"><div style="display:none;max-height:0;overflow:hidden">{len(show)} open contracts and the news that affects small contractors this week.</div>'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{k["page"]}"><tr><td align="center"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{k["bg"]}" '
            f'style="max-width:600px;font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.55;color:{k["ink"]}">{"".join(rows)}</table></td></tr></table></body></html>')


if __name__ == "__main__":
    report, out, banner = sys.argv[1:4]
    app = sys.argv[4] if len(sys.argv) > 4 else "https://govbidrecon.com"
    r = json.load(open(report, encoding="utf-8"))
    contracts = json.load(open(os.path.join(HERE, "..", "data", "contracts.json"), encoding="utf-8"))["contracts"]
    os.makedirs(out, exist_ok=True)
    for kind in LOOK:
        page = build(r, contracts, kind, banner, app)
        with open(os.path.join(out, kind + ".html"), "w", encoding="utf-8") as f:
            f.write(page)
        print(kind, len(page) // 1024, "KB")
