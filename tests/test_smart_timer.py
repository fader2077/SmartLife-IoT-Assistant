"""Offline test of the SmartTimer command/event loop.

IoTtalk is simulated by handing the IDF value to the ODF callback wrapped in
a list, the same shape DAI.on_message passes (samples[0][1]).
Run: py tests\\test_smart_timer.py
"""
import sys
import json
import time
import tempfile
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

st.DB = Path(tempfile.mkdtemp()) / "test.db"
st.init_db()


def hop_command():
    body = st.next_command()          # TimerBridge IDF
    if body:
        st.receive_command([body])    # SmartTimer ODF
    return body


def hop_event():
    body = st.next_event()            # SmartTimer IDF
    if body:
        st.receive_event([body])      # TimerBridge ODF
    return body


def drain():
    rows = st.pending_events()
    for r in rows:
        st.mark_notified(r["id"])
    return [json.loads(r["body"]) for r in rows]


# study: ack event with blue light, command acknowledged
st.submit("study", 123, seconds=1)
assert hop_command()
assert hop_event()
assert hop_command() is None, "acknowledged command must stop being pushed"
ev = drain()
assert len(ev) == 1 and ev[0]["light"] == "blue" and ev[0]["ack"], ev

# duplicate delivery of the same command is ignored
with st.database() as db:
    body = db.execute("SELECT body FROM timer_commands").fetchone()["body"]
st.receive_command([body])
assert hop_event() is None

# timer finishes -> green light event through "IoTtalk"
time.sleep(1.1)
assert hop_event()
ev = drain()
assert len(ev) == 1 and ev[0]["light"] == "green" and not ev[0]["ack"], ev

# un-received event is not visible to the bot (must pass IoTtalk first)
st.submit("timer", 123)
hop_command()
assert st.next_event() and drain() == []
hop_event()
assert "沒有" in drain()[0]["text"]

# tampered command rejected
rid = st.submit("stop", 123)
st.receive_command([json.dumps({"id": rid, "action": "study",
                                "seconds": 5, "due": 0})])
with st.database() as db:
    assert db.execute("SELECT processed FROM timer_commands WHERE id=?",
                      (rid,)).fetchone()[0] == 0
hop_command(); hop_event(); drain()

# water repeats, then stops
st.submit("water", 123, seconds=1)
hop_command(); hop_event(); drain()
time.sleep(1.1)
hop_event()
assert "喝水" in drain()[0]["text"]
with st.database() as db:
    assert db.execute("SELECT COUNT(*) FROM timer_jobs WHERE id='water'").fetchone()[0] == 1
st.submit("water", 123, seconds=0)
hop_command(); hop_event(); drain()
with st.database() as db:
    assert db.execute("SELECT COUNT(*) FROM timer_jobs").fetchone()[0] == 0

# sleep -> light off
st.submit("study", 123, seconds=60)
hop_command(); hop_event(); drain()
st.submit("sleep", 123)
hop_command(); hop_event()
ev = drain()
assert ev[0]["light"] == "off", ev
with st.database() as db:
    assert db.execute("SELECT COUNT(*) FROM timer_jobs").fetchone()[0] == 0

# stale event skipped so the queue is not blocked
with st.database() as db:
    st.emit(db, "x", "old")
    db.execute("UPDATE timer_events SET created = 0 WHERE received = 0")
assert st.next_event() is None

# alarm parsing in Asia/Taipei
now = datetime(2026, 11, 23, 23, 0, tzinfo=st.TZ)
assert st.parse_alarm("07:30", now) == datetime(2026, 11, 24, 7, 30, tzinfo=st.TZ)
assert st.parse_alarm("23:30", now).day == 23
try:
    st.parse_alarm("25:00", now)
    raise AssertionError("bad clock accepted")
except ValueError:
    pass

# todos CRUD, owner isolation
a = st.todo_add(1, "write report")
b = st.todo_add(1, "demo video")
st.todo_add(2, "other user")
assert [r["id"] for r in st.todo_list(1)] == [a, b]
assert st.todo_done(2, a) == 0
assert st.todo_done(1, a) == 1 and st.todo_done(1, a) == 0
assert st.todo_delete(1, b) == 1
assert st.todo_list(1) == []

# pause / resume (PAUSED state): remaining kept, nothing fires while paused
def roundtrip(action, **kw):
    st.submit(action, 123, **kw)
    hop_command()
    while hop_event():
        pass
    return drain()


roundtrip("study", seconds=600)
ev = roundtrip("pause")
assert ev[0]["kind"] == "paused" and "計時已暫停，剩 " in ev[0]["text"], ev
with st.database() as db:
    job = db.execute("SELECT * FROM timer_jobs WHERE id = 'focus'").fetchone()
assert job["due"] == st.PAUSED_DUE and 595 <= job["paused_left"] <= 600
assert "已經是暫停" in roundtrip("pause")[0]["text"]
assert "暫停中" in roundtrip("timer")[0]["text"]
with st.database() as db:
    st.fire_due_jobs(db, time.time() + 3600)      # an hour later: still paused
    assert db.execute("SELECT 1 FROM timer_jobs WHERE id = 'focus'").fetchone()
ev = roundtrip("resume")
assert ev[0]["kind"] == "resumed" and "專注計時繼續" in ev[0]["text"], ev
with st.database() as db:
    job = db.execute("SELECT * FROM timer_jobs WHERE id = 'focus'").fetchone()
assert job["paused_left"] is None and 590 < job["due"] - time.time() <= 600
assert "沒有暫停中" in roundtrip("resume")[0]["text"]
roundtrip("stop")
assert "沒有計時器可以暫停" in roundtrip("pause")[0]["text"]

# command queue round-robin: an unclaimed command (device offline) must not
# block the others; each pending one gets its turn
a1 = st.submit("play", 123, target="music")         # music DA "offline"
a2 = st.submit("status", 123, target="pc")
a3 = st.submit("ping", 123, target="voice")
order = [json.loads(st.next_command())["id"] for _ in range(4)]
assert order == [a1, a2, a3, a1], order
with st.database() as db:
    db.execute("UPDATE timer_commands SET acknowledged = 1 WHERE id IN (?, ?)", (a2, a3))
assert json.loads(st.next_command())["id"] == a1
with st.database() as db:
    db.execute("UPDATE timer_commands SET acknowledged = 1 WHERE id = ?", (a1,))
assert st.next_command() is None

# WAL journal after init_db (readers must not block writers)
with st.database() as db:
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"

print("PASS test_smart_timer")
