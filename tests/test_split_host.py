"""Offline test: bot in the cloud, devices on the PC, two separate DBs.
IoTtalk is simulated by passing the IDF string to the ODF callback.
Run: py tests\\test_split_host.py
"""
import sys
import json
import time
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
CLOUD, PC = tmp / "cloud.db", tmp / "pc.db"
for db in (CLOUD, PC):
    st.DB = db
    st.init_db()
st.LINK_KEY = b"test-key"


def on(db):
    st.DB = db


def device_claim(body, target="music"):
    """What music.receive_command does, without the player."""
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, [body], target)
        if cmd:
            st.emit(db, cmd["id"], "🎵 播放中", ack=True, source=target)
        return cmd


def pending():
    return [dict(r) for r in st.pending_events()]


# 1. cloud command -> IoTtalk -> PC device -> IoTtalk -> cloud Discord
on(CLOUD)
rid = st.submit("play", 123, target="music")
cmd_body = st.next_command()
on(PC)
assert device_claim(cmd_body)["id"] == rid
assert device_claim(cmd_body) is None              # duplicate push ignored
ev_body = st.next_event("music")
on(CLOUD)
st.receive_event([ev_body])
st.receive_event([ev_body])                        # duplicate ignored
p = pending()
assert len(p) == 1 and p[0]["channel"] == "123", p
with st.database() as db:
    row = db.execute("SELECT processed, acknowledged FROM timer_commands "
                     "WHERE id = ?", (rid,)).fetchone()
assert tuple(row) == (1, 1)                        # watchdog sees it done
assert st.next_command() is None                   # bridge stops resending
st.mark_notified(p[0]["id"])

# 2. device-initiated event (pose / voice F8) reaches the right channel
on(PC)
with st.database() as db:
    st.emit(db, st.anchor(db, 456, "pose"), "久坐提醒", source="pose")
body = st.next_event("pose")
on(CLOUD)
st.receive_event([body])
p = pending()
assert len(p) == 1 and p[0]["channel"] == "456", p
st.mark_notified(p[0]["id"])

# 3. forged, tampered, stale and unsigned messages are rejected
ev = json.loads(ev_body)
forged = dict(ev, event_id="x" * 32, text="假訊息")      # sig no longer matches
st.receive_event([json.dumps(forged)])
assert pending() == []

on(PC)
stale = st.sign(dict(json.loads(cmd_body), id="s" * 32,
                     ts=time.time() - st.COMMAND_TTL - 5))
assert device_claim(json.dumps(stale)) is None

def remote_command(key):
    st.LINK_KEY = key
    on(CLOUD)
    st.submit("pause", 123, target="music")
    with st.database() as db:
        body = db.execute("SELECT body FROM timer_commands "
                          "ORDER BY rowid DESC LIMIT 1").fetchone()["body"]
    st.LINK_KEY = b"test-key"
    on(PC)
    return device_claim(body)

assert remote_command(b"") is None                 # unsigned
assert remote_command(b"other-key") is None        # wrong key
assert remote_command(b"test-key") is not None     # control: valid one works

# 4. pending events rotate, so one lost event cannot block the queue
on(PC)
with st.database() as db:
    a = st.anchor(db, 1, "pose")
    st.emit(db, a, "e1", source="pose")
    st.emit(db, a, "e2", source="pose")
texts = [json.loads(st.next_event("pose"))["text"] for _ in range(4)]
assert texts == ["e1", "e2", "久坐提醒", "e1"], texts

print("PASS test_split_host")
