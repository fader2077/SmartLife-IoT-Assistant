"""Offline Dashboard + scene test (Flask test client, temp DB).
Run: py tests\\test_dashboard.py
"""
import sys
import json
import asyncio
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

st.DB = Path(tempfile.mkdtemp()) / "test.db"
st.init_db()
import gps
gps.init_db()
import dashboard
import scenes

c = dashboard.app.test_client()

# whitelist and range clamping
assert dashboard.valid({"intent": "light", "color": "blue"})
assert dashboard.valid({"intent": "light", "color": "black"}) is None
assert dashboard.valid({"intent": "brightness", "value": "250"})["value"] == 100
assert dashboard.valid({"intent": "rm -rf"}) is None
assert dashboard.valid({"intent": "pose_snooze", "minutes": 999})["minutes"] == 240
assert dashboard.valid({"intent": "todo_add", "title": "x" * 101}) is None
assert dashboard.valid({"intent": "timer", "action": "study",
                        "minutes": 999})["minutes"] == 180

assert c.post("/api/action", json={"intent": "hack"}).status_code == 400
r = c.post("/api/action", json={"intent": "music", "action": "next"})
assert r.status_code == 200
with st.database() as db:
    row = db.execute("SELECT intent, done FROM ui_requests").fetchone()
assert json.loads(row["intent"]) == {"intent": "music", "action": "next"}
assert row["done"] == 0, "bot marks done, not the dashboard"

s = c.get("/api/state").get_json()
assert "pose_trend" in s and "pose_score" in s
h = c.get("/api/weather_history").get_json()
assert set(h["series"]) == {"temperature", "humidity", "co2"}
for key in ("bulb", "weather", "timer", "todos", "events", "last_seen",
            "trip", "location", "pc_week", "pc_idle_apps"):
    assert key in s, key
assert c.get("/").status_code == 200

# scenes: study mode queues timer + music + pose + speech (all via IoTtalk)
asyncio.run(scenes.study_mode(42, 15))
with st.database() as db:
    got = [(json.loads(b)["target"], json.loads(b)["action"]) for (b,) in
           db.execute("SELECT body FROM timer_commands ORDER BY rowid")]
assert got == [("timer", "study"), ("music", "play"), ("pose", "start"),
               ("voice", "speak")], got

# study_done in study mode -> break music + speech; stale event ignored
import time
asyncio.run(scenes.on_event({"kind": "study_done", "timestamp": time.time()},
                            {"channel": "42"}))
asyncio.run(scenes.on_event({"kind": "sleep", "timestamp": 0},
                            {"channel": "42"}))
with st.database() as db:
    tail = [(json.loads(b)["target"], json.loads(b)["action"]) for (b,) in
            db.execute("SELECT body FROM timer_commands ORDER BY rowid")][4:]
assert tail == [("music", "play"), ("voice", "speak")], tail
# fresh sleep event -> stop music + pose, screen off after the delay, speech
asyncio.run(scenes.on_event({"kind": "sleep", "timestamp": time.time()},
                            {"channel": "42"}))
with st.database() as db:
    tail = [json.loads(b) for (b,) in
            db.execute("SELECT body FROM timer_commands ORDER BY rowid")][6:]
assert [(b["target"], b["action"]) for b in tail] == [
    ("music", "stop"), ("pose", "stop"), ("pc", "screen_off"), ("voice", "speak")], tail
assert tail[2]["value"] == int(scenes.SLEEP_SCREEN_DELAY)
# PCAgent away during study -> pause, back -> resume; no speech
asyncio.run(scenes.on_event({"kind": "pc_away", "timestamp": time.time()}, {"channel": "42"}))
asyncio.run(scenes.on_event({"kind": "pc_back", "timestamp": time.time()}, {"channel": "42"}))
with st.database() as db:
    tail = [json.loads(b) for (b,) in
            db.execute("SELECT body FROM timer_commands ORDER BY rowid")][10:]
assert [(b["target"], b["action"]) for b in tail] == [("timer", "pause"), ("timer", "resume")], tail
# phone endpoints require the token
dashboard.PHONE_TOKEN = "t0k"
assert c.get("/phone").status_code == 403
assert c.get("/phone?token=bad").status_code == 403
assert c.get("/phone?token=t0k").status_code == 200
assert c.post("/api/phone/fix", json={"lat": 10, "lng": 100}).status_code == 403
r = c.post("/api/phone/fix", json={"lat": 10, "lng": 100, "accuracy": 8},
           headers={"X-Phone-Token": "t0k"})
assert r.get_json()["queued"] is True
assert c.get("/api/phone/state", headers={"X-Phone-Token": "t0k"}).status_code == 200
# phone camera relay: JPEG only, token required
H = {"X-Phone-Token": "t0k", "Content-Type": "image/jpeg"}
assert c.post("/api/phone/frame", data=b"\xff\xd8xx").status_code == 403
assert c.post("/api/phone/frame", data=b"notjpeg", headers=H).status_code == 400
assert c.post("/api/phone/frame", data=b"\xff\xd8" + b"0" * 100, headers=H).status_code == 204
assert dashboard._frame["jpg"].startswith(b"\xff\xd8")
print("PASS test_dashboard")
