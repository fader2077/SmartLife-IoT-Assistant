"""Dashboard 設定: validation, fallback order, all-or-nothing save, endpoints.
Run: py tests\test_settings.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "t.db", tmp
st.init_db()
import settings
settings.FILE = tmp / "settings.json"
settings.tracks = lambda: ["04_Beethoven_Moonlight_Sonata_III", "05_Chopin_Waltz_Op69_No1"]

# fallback: saved > .env > default
os.environ.pop("AUTO_TRAIN", None)
os.environ["QUIET_HOURS"] = "22-6"
assert settings.get("AUTO_TRAIN") == "" and settings.get("QUIET_HOURS") == "22-6"

v = settings.validate
assert v("INFO_HOME", "台北市 大安區") == "臺北市大安區"
for bad in ("大安", "臺北市", "臺北市<script>"):
    try:
        v("INFO_HOME", bad); raise AssertionError(bad)
    except ValueError:
        pass
assert v("AUTO_TRAIN", "臺北 桃園") == "臺北 桃園" and v("AUTO_TRAIN", "") == ""
assert v("AUTO_BUS", "臺北市 307 捷運西門站") == "臺北市 307 捷運西門站"
assert v("QUIET_HOURS", "23-7") == "23-7" and v("QUIET_HOURS", "") == ""
assert v("FOCUS_TRACK", "Moonlight") == "Moonlight"
for k, bad in (("AUTO_TRAIN", "rm -rf"), ("AUTO_BUS", "臺北市 307"), ("AUTO_BUS", "火星市 1 站"),
               ("QUIET_HOURS", "25-7"), ("QUIET_HOURS", "a-b"), ("FOCUS_TRACK", "../../x")):
    try:
        v(k, bad); raise AssertionError((k, bad))
    except ValueError:
        pass

# all or nothing; unknown keys refused
assert settings.save({"AUTO_TRAIN": "臺北 桃園", "QUIET_HOURS": "99-1"}) == {"QUIET_HOURS": "開始與結束時間"}
assert not settings.FILE.exists()
assert settings.save({"PHONE_TOKEN": "x"}) == {"PHONE_TOKEN": "未知設定"}
assert settings.save("nope") == {"_": "格式錯誤"}
assert settings.save({"AUTO_TRAIN": "臺北 桃園", "QUIET_HOURS": ""}) == {}
assert settings.get("AUTO_TRAIN") == "臺北 桃園" and settings.get("QUIET_HOURS") == ""   # saved "" beats .env
view = settings.view()
assert view["values"]["AUTO_TRAIN"]["saved"] and not view["values"]["AUTO_BUS"]["saved"]

# scenes reads quiet hours from settings when not overridden
import scenes
scenes.QUIET_HOURS = None
assert scenes.quiet(3) is False                      # "" saved: never quiet
settings.save({"QUIET_HOURS": "23-7"})
assert scenes.quiet(3) and not scenes.quiet(12)

# Dashboard endpoints
import dashboard
c = dashboard.app.test_client()
h = {"Host": "127.0.0.1:5000"}
r = c.get("/api/settings", headers=h)
assert r.status_code == 200 and r.json["values"]["QUIET_HOURS"]["value"] == "23-7"
assert c.post("/api/settings", json={"QUIET_HOURS": "x"}, headers=h).status_code == 400
assert c.post("/api/settings", json={"AUTO_TRAIN": ""}, headers={**h, "Origin": "http://evil.example"}).status_code == 403
assert c.post("/api/settings", data="AUTO_TRAIN=", headers=h).status_code == 415
assert c.post("/api/settings", json={"AUTO_TRAIN": ""}, headers=h).json == {"saved": True}
assert json.loads(settings.FILE.read_text("utf-8"))["AUTO_TRAIN"] == ""
r = c.get("/", headers=h)
assert r.status_code == 200 and b'id="root"' in r.data and "script-src 'self'" in r.headers["Content-Security-Policy"]
assert c.get("/classic", headers=h).status_code == 200
print("PASS test_settings")
