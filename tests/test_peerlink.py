"""SmartLifeLink (cross-group IDF/ODF). Offline: automation.context() is
replaced by a fake snapshot, no IoTtalk, no Discord. Run: py tests\\test_peerlink.py"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB = tmp / "test.db"
st.DATA = tmp
st.init_db()
import os
os.environ["SMARTLIFE_CHANNEL_ID"] = "123"
import peerlink

peerlink.STATE = tmp / "peer_state.json"
ctx = {}
peerlink.context = lambda now: ctx

# numbers: on change, then a heartbeat every 10 s
ctx.update(mode="study", comfort=71.6)
assert peerlink.focus_mode(1000) == 1 and peerlink.comfort(1000) == 72
assert peerlink.focus_mode(1005) is None and peerlink.comfort(1005) is None
assert peerlink.focus_mode(1011) == 1
ctx.update(mode="break")
assert peerlink.focus_mode(1012) == 2
del ctx["comfort"]
assert peerlink.comfort(1013) is None                     # stale M2: nothing sent

# events: first call only records; then changes of mode / pose
ctx.update(mode="study", pose="PRESENT")
assert peerlink.life_event(2000) is None
assert peerlink.life_event(2001) is None
ctx["mode"] = "break"
assert peerlink.life_event(2002) == "BREAK"
ctx["pose"] = "AWAY"
assert peerlink.life_event(2003) == "AWAY"
del ctx["pose"]                                           # heartbeat gap: no fake BACK
assert peerlink.life_event(2004) is None
ctx["pose"] = "PRESENT"
assert peerlink.life_event(2005) == "BACK"
ctx["pose"] = "POSTURE_WARNING"
assert peerlink.life_event(2006) == "POSTURE"


def notices():
    with st.database() as db:
        return [json.loads(r["body"])["text"] for r in
                db.execute("SELECT body FROM timer_events WHERE source = 'peer'")]


# incoming text: trimmed, mentions defused, one notice per text per 60 s
peerlink.receive_message(["  door   opened @everyone "], now=3000)
assert notices() == ["🤝 別組經 IoTtalk 傳來：door opened ＠everyone"], notices()
peerlink.receive_message(["door opened @everyone"], now=3001)
assert len(notices()) == 1
peerlink.receive_message(["door opened @everyone"], now=3062)
assert len(notices()) == 2
peerlink.receive_message(["x" * 500], now=3063)
assert len(notices()[-1]) < 140
peerlink.receive_message([""], now=3064)
assert len(notices()) == 3

# our own LifeEvent coming back through the self-test Join 41: Dashboard only
peerlink.receive_message(["POSTURE"], now=2010)
assert len(notices()) == 3 and peerlink.view()["message"]["loopback"]

# numbers in: finite floats only; stale after 10 minutes
for bad in (["abc"], [float("nan")], [None], []):
    peerlink.receive_value(bad, now=4000)
assert peerlink.peer_value(4000) is None
peerlink.receive_value([23.456], now=4000)
assert peerlink.peer_value(4100) == 23.456 and peerlink.peer_value(4700) is None

print("test_peerlink PASS")
