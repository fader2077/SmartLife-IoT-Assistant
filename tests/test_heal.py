"""Offline test of the supervisor's deaf-device detection (no processes killed).
Run: py tests\\test_heal.py
"""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import start_all as sa

now = time.time()


def cmd(i, target, age, sent=True, processed=0, acked=0):
    with st.database() as db:
        db.execute("INSERT INTO timer_commands (id, body, channel, label, created, processed, acknowledged, last_sent) "
                   "VALUES (?, ?, '', '', ?, ?, ?, ?)",
                   (i, json.dumps({"id": i, "target": target}), now - age, processed, acked, now - 1 if sent else None))


cmd("a", "info", 90)                    # sent, never claimed for 90 s: deaf
cmd("b", "fun", 90, processed=1)        # claimed, still working (slow answer): fine
cmd("c", "market", 20)                  # only 20 s: not yet
cmd("d", "pc", 90, sent=False)          # never sent (bridge has not got to it): not the device's fault
cmd("e", "scene", 500)                  # older than COMMAND_TTL: dropped anyway
assert sa.deaf(now) == {"info"}, sa.deaf(now)

names = set(sa.SERVICES)
assert sa.to_heal({"info"}, names, {}, now) == ["info"]
assert sa.to_heal({"info"}, names, {"info": now - 60}, now) == []          # healed a minute ago
assert sa.to_heal({"info", "fun", "market"}, names, {}, now) == ["timerbridge"]  # the sender
assert sa.to_heal({"station"}, names - {"hsinchu"}, {}, now) == []          # not supervised here

# TimerBridge no longer re-sends a command its device already claimed
with st.database() as db:
    db.execute("DELETE FROM timer_commands")
cmd("x", "info", 5, processed=1)
cmd("y", "fun", 4)
assert json.loads(st.next_command())["id"] == "y"
print("test_heal PASS")
