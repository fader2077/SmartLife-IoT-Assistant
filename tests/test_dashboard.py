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
scenes.QUIET_HOURS = ""            # speech on regardless of the test's clock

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
            "trip", "location", "pc_week", "pc_idle_apps", "today", "pomodoro"):
    assert key in s, key
assert c.get("/").status_code == 200

# scenes: study mode queues timer + music + pose + speech (all via IoTtalk)
asyncio.run(scenes.study_mode(42, 15))
with st.database() as db:
    got = [(json.loads(b)["target"], json.loads(b)["action"]) for (b,) in
           db.execute("SELECT body FROM timer_commands ORDER BY rowid")]
assert got == [("timer", "study"), ("music", "play"), ("pose", "start"),
               ("pc", "notify")], got

# study_done in study mode -> break music + speech; stale event ignored
import time
asyncio.run(scenes.on_event({"kind": "study_done", "timestamp": time.time()},
                            {"channel": "42"}))
asyncio.run(scenes.on_event({"kind": "sleep", "timestamp": 0},
                            {"channel": "42"}))
with st.database() as db:
    tail = [(json.loads(b)["target"], json.loads(b)["action"]) for (b,) in
            db.execute("SELECT body FROM timer_commands ORDER BY rowid")][4:]
assert tail == [("fun", "reward"), ("music", "play"), ("pc", "notify")], tail
# fresh sleep event -> stop music + pose, screen off after the delay, speech
asyncio.run(scenes.on_event({"kind": "sleep", "timestamp": time.time()},
                            {"channel": "42"}))
with st.database() as db:
    tail = [json.loads(b) for (b,) in
            db.execute("SELECT body FROM timer_commands ORDER BY rowid")][7:]
assert [(b["target"], b["action"]) for b in tail] == [
    ("music", "stop"), ("pose", "stop"), ("pc", "screen_off"), ("pc", "notify")], tail
assert tail[2]["value"] == int(scenes.SLEEP_SCREEN_DELAY)
# PCAgent away during study -> pause, back -> resume; no speech
asyncio.run(scenes.on_event({"kind": "pc_away", "timestamp": time.time()}, {"channel": "42"}))
asyncio.run(scenes.on_event({"kind": "pc_back", "timestamp": time.time()}, {"channel": "42"}))
with st.database() as db:
    tail = [json.loads(b) for (b,) in
            db.execute("SELECT body FROM timer_commands ORDER BY rowid")][11:]
assert [(b["target"], b["action"]) for b in tail] == [("timer", "pause"), ("timer", "resume")], tail
# phone endpoints require the token
# quiet hours: wraps midnight; no speech command inside
scenes.QUIET_HOURS = "23-7"
assert scenes.quiet(23) and scenes.quiet(3) and not scenes.quiet(7) and not scenes.quiet(12)
scenes.QUIET_HOURS = "13-15"
assert scenes.quiet(14) and not scenes.quiet(15)
scenes.QUIET_HOURS = "0-24"
with st.database() as db:
    n0 = db.execute("SELECT COUNT(*) FROM timer_commands").fetchone()[0]
asyncio.run(scenes.say(42, "噓"))
with st.database() as db:
    assert db.execute("SELECT COUNT(*) FROM timer_commands").fetchone()[0] == n0
scenes.QUIET_HOURS = ""

# pomodoro: 2 rounds; study -> short break -> study -> long break -> done;
# every step is a normal SmartTimer command (goes through IoTtalk)
def cmds_since(n):
    with st.database() as db:
        return [(json.loads(b)["action"], json.loads(b)["seconds"], lbl) for (b, lbl) in
                db.execute("SELECT body, label FROM timer_commands ORDER BY rowid")][n:]
with st.database() as db:
    n0 = db.execute("SELECT COUNT(*) FROM timer_commands").fetchone()[0]
asyncio.run(scenes.pomodoro_start(42, 2, 60, 20, 40))
ev = lambda k: asyncio.run(scenes.on_event({"kind": k, "timestamp": time.time()}, {"channel": "42"}))
ev("study_done"); ev("break_done"); ev("study_done")
got = [(a, sec) for a, sec, _ in cmds_since(n0) if a in ("study", "break")]
assert got == [("study", 60), ("break", 20), ("study", 60), ("break", 40)], got
assert "第 2/2 輪休息結束，番茄鐘完成" in [l for x, _, l in cmds_since(n0) if x == "break"][-1]
ev("break_done")
assert scenes.pomo_get() is None and dashboard.pomodoro() is None
asyncio.run(scenes.pomodoro_start(42, 4, 60, 20, 40))
assert dashboard.pomodoro() == {"k": 1, "n": 4}
ev("stopped")
assert scenes.pomo_get() is None
n1 = len(cmds_since(0))
ev("study_done")                                   # no pomodoro: nothing queued
assert [a for a, _, _ in cmds_since(n1) if a in ("study", "break")] == []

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
