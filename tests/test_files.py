import json, os, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "fetch_files.py")
A = "https://sam.gov/api/prod/opps/v3/opportunities/resources/files/" + "a" * 32 + "/download"
CODE = [200]
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        rows = [{"noticeId": "n1", "resourceLinks": [A]}, {"noticeId": "n2", "resourceLinks": None}, {"noticeId": "zz", "resourceLinks": [A]}] if "ptype=o" in self.path else []
        self.send_response(CODE[0]); self.end_headers()
        self.wfile.write(json.dumps({"totalRecords": 3, "opportunitiesData": rows}).encode() if CODE[0] == 200 else b"bad SECRETKEY")
    def log_message(self, *a): pass
class T(unittest.TestCase):
    def run_it(self, code, old=None, key="SECRETKEY"):
        CODE[0] = code; s = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
        d = tempfile.mkdtemp(); json.dump({"contracts": [{"id": "n1"}, {"id": "n2"}]}, open(d + "/contracts.json", "w"))
        if old: json.dump(old, open(d + "/files.json", "w"))
        r = subprocess.run([sys.executable, SCRIPT], env={**os.environ, "SAM_API": f"http://127.0.0.1:{s.server_port}/", "DATA": d, "SAM_API_KEY": key, "MAX_NAMES": "0"}, capture_output=True, text=True)
        s.shutdown(); self.assertNotIn("SECRETKEY", r.stdout + r.stderr)
        return r.returncode, json.load(open(d + "/files.json")) if os.path.exists(d + "/files.json") else None
    def test_links(self): self.assertEqual(self.run_it(200), (0, {"n1": [["", "a" * 32]], "n2": []}))
    def test_keeps_names(self): self.assertEqual(self.run_it(200, {"n1": [["SOW.pdf", "a" * 32]], "gone": []})[1]["n1"], [["SOW.pdf", "a" * 32]])
    def test_refused_keeps_old(self): self.assertEqual(self.run_it(403, {"n1": [["SOW.pdf", "b"]]}), (0, {"n1": [["SOW.pdf", "b"]]}))
    def test_no_key(self): self.assertEqual(self.run_it(200, key=""), (0, None))
if __name__ == "__main__": unittest.main()
