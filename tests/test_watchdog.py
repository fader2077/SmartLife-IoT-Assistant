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

assert wd.label("m2") == "M2 氣象資料" and wd.label("cmd:music") == "MusicPlayer 命令"

print("test_watchdog: PASS")
