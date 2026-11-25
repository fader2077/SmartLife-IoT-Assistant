"""Offline watchdog test (temp DB + temp weather file).
Run: py tests\\test_watchdog.py
"""
import sys
import json
import time
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import watchdog as wd

now = time.time()
w = tmp / "weather_state.json"

# no weather file at all -> m2 stale
assert "m2" in wd.problems(now)

# fresh M2 data, no commands -> healthy
w.write_text(json.dumps({"co2": {"value": 400, "timestamp": now - 5}}))
assert wd.problems(now) == {}

# M2 stopped 10 minutes ago -> stale with minutes in the text
w.write_text(json.dumps({"co2": {"value": 400, "timestamp": now - 600}}))
assert "10 分鐘" in wd.problems(now)["m2"]

# command not claimed for 90 s -> music path stale; fresh one is not
w.write_text(json.dumps({"co2": {"value": 400, "timestamp": now}}))
rid = st.submit("next", 1, target="music")
with st.database() as db:
    db.execute("UPDATE timer_commands SET created = ? WHERE id = ?", (now - 90, rid))
st.submit("study", 1)                       # 0 s old: still in flight
p = wd.problems(now)
assert list(p) == ["cmd:music"] and "MusicPlayer" in p["cmd:music"], p

# once the device claims it the alert clears
with st.database() as db:
    db.execute("UPDATE timer_commands SET processed = 1 WHERE id = ?", (rid,))
assert wd.problems(now) == {}

# older than COMMAND_TTL: already dropped by the queue, not re-alerted
rid = st.submit("next", 1, target="music")
with st.database() as db:
    db.execute("UPDATE timer_commands SET created = ? WHERE id = ?",
               (now - st.COMMAND_TTL - 5, rid))
assert wd.problems(now) == {}
pid = st.submit("snooze", 1, target="pose")
with st.database() as db:
    db.execute("UPDATE timer_commands SET created = ? WHERE id = ?",
               (now - st.COMMAND_TTL - 5, pid))
assert not wd.delivered("pose")              # expired is not "recovered"
with st.database() as db:
    st.anchor(db, 1, "pose")                 # device notice anchor: not a delivery
assert not wd.delivered("pose")
with st.database() as db:
    db.execute("UPDATE timer_commands SET processed = 1 WHERE id = ?", (pid,))
assert wd.delivered("pose")

assert wd.label("m2") == "M2 氣象資料" and wd.label("cmd:music") == "MusicPlayer 命令"

# CO2 reminder: fresh + high only, with hysteresis; stale data is ignored
w.write_text(json.dumps({"co2": {"value": 1200, "timestamp": now}}))
assert "env:co2" in wd.environment(now)
w.write_text(json.dumps({"co2": {"value": 950, "timestamp": now}}))
assert wd.environment(now) == {} and "env:co2" in wd.environment(now, active=True)
w.write_text(json.dumps({"co2": {"value": 850, "timestamp": now}}))
assert wd.environment(now, active=True) == {}
w.write_text(json.dumps({"co2": {"value": 1500, "timestamp": now - 600}}))
assert wd.environment(now) is None          # unknown, not "back to normal"
assert wd.label("env:co2") == "M2 CO₂"

# health ping: due per target every PING_EVERY; answered silently inside
# claim_command (any device), which marks the command processed + acked
assert wd.ping_due({}, 1000) == wd.PING_TARGETS
assert wd.ping_due({t: 1000 for t in wd.PING_TARGETS}, 1000 + wd.PING_EVERY - 1) == []
pid = st.submit("ping", 1, target="music")
with st.database() as db:
    data = db.execute("SELECT body FROM timer_commands WHERE id = ?",
                      (pid,)).fetchone()["body"]
    db.execute("BEGIN IMMEDIATE")
    assert st.claim_command(db, data, "music") is None       # handled, not passed on
    ev = db.execute("SELECT body FROM timer_events WHERE request_id = ?", (pid,)).fetchone()
assert json.loads(ev["body"])["kind"] == "pong" and json.loads(ev["body"])["text"] == ""
st.receive_event(st.next_event("music"))
assert wd.delivered("music")

# network vs IoTtalk server: which side is broken
assert wd.classify(True, False) == "ok"
assert wd.classify(False, True) == "iottalk_down"
assert wd.classify(False, False) == "offline"
assert "伺服器端" in wd.NET_TEXT["iottalk_down"] and "Wi-Fi" in wd.NET_TEXT["offline"]
wd.IOTTALK_URL = "http://127.0.0.1:9/"          # closed port: fails fast
ok, ms, why = wd.probe_iottalk(timeout=2)
assert not ok and ms is None and why, (ok, ms, why)
wd.NET_HOSTS = [("127.0.0.1", 9)]
assert wd.internet(timeout=2) is False
assert wd.label("net") == "網路／IoTtalk 伺服器"
assert "music" in wd.ping_rtt(0)                 # the pong above
assert "連不上" in wd.status_text() and "本機網路：斷線" in wd.status_text()

# grouping: 3+ data paths at once -> one message each way; others separate
new = {"m2": "x", "cmd:music": "y", "cmd:pc": "z", "env:co2": "CO2 高"}
m = wd.messages(new, [])
assert len(m) == 2 and m[0][2] == "group" and "3 個資料路徑同時中斷" in m[0][0], m
assert "MusicPlayer 命令" in m[0][0] and m[1][1] == "env"
m = wd.messages({"cmd:pc": "z"}, ["m2", "cmd:music", "cmd:pc", "net"])
assert [x[2] for x in m] == ["cmd:pc", "group", "net"], m
assert "✅ 已恢復：3 個資料路徑" in m[1][0] and "連線正常" in m[2][0]
assert [x[2] for x in wd.messages({"m2": "a", "cmd:pc": "b"}, [])] == ["m2", "cmd:pc"]

# announced alerts survive a bot restart
assert wd.load_active() == {}
wd.save_active({"m2": "M2 停了"})
assert wd.load_active() == {"m2": "M2 停了"}
wd.save_active({})

print("test_watchdog: PASS")
