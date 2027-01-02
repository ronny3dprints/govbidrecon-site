import os, sys, unittest
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from fetch_contracts import about, agency, convert, when

NOW = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
BASE = {"NoticeId": "a1", "Title": " Janitorial  services ", "Sol#": "W1", "Department/Ind.Agency": "DEPT OF DEFENSE",
        "PostedDate": "2026-12-20 13:01:52.123-05", "Type": "Solicitation", "SetASideCode": "SBA",
        "ResponseDeadLine": "2027-01-10T16:00:00-05:00", "NaicsCode": "561720", "PopCity": "West Point",
        "PopState": "NY", "Active": "Yes", "Description": "Submit offers in PIEE."}
run = lambda *changes: convert([{**BASE, **c} for c in changes], NOW)

class T(unittest.TestCase):
    def test_basic(self):
        r = run({})[0]
        self.assertEqual((r["t"], r["ag"], r["sa"], r["n"], r["s"], r["p"], r["pi"]),
                         ("Janitorial services", "Department of Defense", "SB", "561720", "NY", "2026-12-20", 1))
    def test_skips(self):
        self.assertEqual(run({"Active": "No"}, {"Type": "Award Notice"}, {"ResponseDeadLine": ""},
                             {"ResponseDeadLine": "2026-12-31T10:00:00-05:00"}), [])
    def test_newest_version_wins(self):
        r = run({}, {"NoticeId": "a2", "PostedDate": "2026-12-28 09:00:00-05", "ResponseDeadLine": "2027-01-20T16:00:00-05:00"})
        self.assertEqual([x["id"] for x in r], ["a2"])
    def test_set_asides(self):
        for code, g, sole in [("8AN", "8A", 1), ("SDVOSBC", "SDV", 0), ("", "NO", 0), ("ISBEE", "OT", 0), ("EDWOSB", "ED", 0)]:
            r = run({"SetASideCode": code})[0]
            self.assertEqual((r["sa"], r["so"]), (g, sole))
    def test_text(self):
        self.assertEqual(agency("VETERANS AFFAIRS, DEPARTMENT OF"), "Department of Veterans Affairs")
        self.assertEqual(agency("INTERIOR, DEPARTMENT OF THE"), "Department of the Interior")
        self.assertEqual(about("<p>Buy&nbsp;5 &amp; ship</p><p>Now</p>"), "Buy 5 & ship Now")
        self.assertTrue(len(about("word " * 500)) < 610); self.assertEqual(about("https://x"), "")
    def test_dates(self):
        self.assertIsNone(when("soon")); self.assertEqual(when("01/05/2027").day, 5)
    def test_contacts(self):
        a = {"PrimaryContactFullname": "JANE  DOE", "PrimaryContactEmail": "Jane.Doe@army.mil ", "PrimaryContactPhone": "845-555-0100", "PrimaryContactTitle": None}
        self.assertEqual(run(a)[0]["k"], [["Jane Doe", "jane.doe@army.mil", "845-555-0100", ""]])
        b = {"SecondaryContactFullname": "Al Roe", "SecondaryContactEmail": "", "SecondaryContactPhone": "000-000-0000"}
        self.assertEqual(len(run({**a, **b})[0]["k"]), 1)
        self.assertNotIn("k", run({})[0]); self.assertNotIn("k", run({"PrimaryContactFullname": "No way to reach"})[0])
    def test_sorted_by_due(self):
        r = run({"Sol#": "x", "ResponseDeadLine": "2027-03-01T10:00:00-05:00"}, {"Sol#": "y"})
        self.assertEqual([x["sol"] for x in r], ["y", "x"])

if __name__ == "__main__":
    unittest.main()
