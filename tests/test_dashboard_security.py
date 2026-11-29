"""Dashboard web security (offline, Flask test client, temp DB).
Run: py tests\\test_dashboard_security.py
"""
import sys
import json
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

st.DB = Path(tempfile.mkdtemp()) / "test.db"
st.init_db()
import gps
gps.init_db()
import dashboard

c = dashboard.app.test_client()
LOCAL = {"base_url": "http://127.0.0.1:5000"}

# secure headers on the page and the API
r = c.get("/", **LOCAL)
csp = r.headers["Content-Security-Policy"]
assert "script-src 'self'" in csp and "unsafe-inline" not in csp.split("style-src")[0], csp
assert "frame-ancestors 'none'" in csp
assert r.headers["X-Content-Type-Options"] == "nosniff"
assert r.headers["X-Frame-Options"] == "DENY"
assert c.get("/api/state", **LOCAL).headers["Cache-Control"] == "no-store"

# the page itself has no inline script left for the CSP to block
html = (st.BASE / "web" / "dashboard.html").read_text("utf-8")
assert "onclick=" not in html and "<script>" not in html

# DNS rebinding: a foreign Host is refused
assert c.get("/api/state", base_url="http://evil.example:5000").status_code == 403

# CSRF: a cross-site POST is refused; a form / text/plain post too
ok = {"intent": "light_on"}
assert c.post("/api/action", json=ok, headers={"Origin": "https://evil.example"}, **LOCAL).status_code == 403
assert c.post("/api/action", data=json.dumps(ok), content_type="text/plain", **LOCAL).status_code == 415
assert c.post("/api/action", json=ok, headers={"Origin": "http://127.0.0.1:5000"}, **LOCAL).status_code == 200

# whitelist: unknown intents never reach the bot
assert c.post("/api/action", json={"intent": "shell", "cmd": "del *"}, **LOCAL).status_code == 400

# SQL injection: the text is stored as data, the table survives
evil = "'); DROP TABLE todos; --"
assert c.post("/api/action", json={"intent": "text", "text": evil}, **LOCAL).status_code == 200
with st.database() as db:
    row = db.execute("SELECT intent FROM ui_requests ORDER BY id DESC LIMIT 1").fetchone()
    assert json.loads(row["intent"])["text"] == evil
    assert db.execute("SELECT COUNT(*) FROM todos").fetchone()[0] >= 0   # still there

# path traversal: only FunHub .png files are served
assert c.get("/fun_out/..%2f.env", **LOCAL).status_code == 404
assert c.get("/fun_out/x.txt", **LOCAL).status_code == 404
assert c.get("/fun_card?n=..%2f.env", **LOCAL).status_code == 404          # only pool card names
assert c.get("/fun_card?n=%E8%AB%96%E6%96%87%E4%B9%8B%E7%A5%9E", **LOCAL).status_code == 200

# oversized body
assert c.post("/api/action", data="x" * 1_100_000, content_type="application/json", **LOCAL).status_code == 413

# phone routes still need their token (and skip the local-Host check)
assert c.get("/phone", base_url="https://phone.example.ts.net").status_code == 403
print("PASS test_dashboard_security")
