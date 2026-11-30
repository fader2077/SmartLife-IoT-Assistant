"""Virtual remote (Remote_control Knob1 / Knob2 / Switch1 -> Join 39) and the
CO2 variant function of Join 38. Offline: IoTtalk is simulated by running the
uploaded function source here. Run: py tests\\test_remote.py"""
import json
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB = tmp / "test.db"
st.DATA = tmp
st.init_db()
import remote

remote.STATE, remote.APPLIED = tmp / "remote_state.json", tmp / "remote_applied.json"


def fn(src):
    ns = {}
    exec(src, ns)
    return ns["run"]


# Dashboard input: validated, clamped, any subset
assert remote.set_controls({}) is None and remote.set_controls({"brightness": "x"}) is None
s = remote.set_controls({"brightness": 150, "volume": 30})
assert s["knob1"] == 1.0 and s["knob2"] == 0.3 and s["seq"] == 1, s
s = remote.set_controls({"light": 1})
assert s["switch1"] == 1 and s["knob1"] == 1.0 and s["seq"] == 2

# IDFs: each sends its current value once per change
assert [remote.idf(f) for f in remote.FIELDS] == [1.0, 0.3, 1]
assert [remote.idf(f) for f in remote.FIELDS] == [None, None, None]
remote.set_controls({"brightness": 40})
assert [remote.idf(f) for f in remote.FIELDS] == [0.4, 0.3, 1]

# Join 39 join function (argument order Knob1, Knob2, Switch1)
run = fn(remote.REMOTE_FN)
assert run(0.4, 0.3, 1) == 'Remote_314833008: {"b": 0.4, "on": 1, "v": 30}'
assert run(None, 0.55, None) == 'Remote_314833008: {"v": 55}'
assert run(None, None, None) is None and run(0.5) is None and run("x", 1, 1) is None
assert run(2, -1, 0) == 'Remote_314833008: {"b": 1.0, "on": 0, "v": 0}'

# WeatherReceiver side: brightness as a silent bot light event, volume once
vols = []
sys.modules["desktop"] = types.SimpleNamespace(volume=lambda v: vols.append(v))
with st.database() as db:
    st.anchor(db, "123", "test")                 # a channel to notify
import os
os.environ["SMARTLIFE_CHANNEL_ID"] = "123"


def light_events():
    with st.database() as db:
        return [json.loads(r[0]) for r in db.execute(
            "SELECT body FROM timer_events WHERE source = 'remote' ORDER BY rowid")]


remote.receive(json.dumps({"b": 0.4, "on": 1, "v": 30}))
ev = light_events()
assert len(ev) == 1 and ev[0]["brightness"] == 0.4 and ev[0]["text"] == "" and vols == [30], (ev, vols)
remote.receive(json.dumps({"b": 0.4, "on": 1, "v": 30}))          # unchanged: nothing
assert len(light_events()) == 1 and vols == [30]
remote.receive(json.dumps({"b": 0.4, "on": 0, "v": 30}))          # switch off
assert light_events()[-1]["brightness"] == 0.0 and vols == [30]
remote.receive("not json")
remote.receive("[1, 2]")
assert remote.view()["applied"]["cmd"] == {"b": 0.4, "on": 0, "v": 30}

# Join 38 IDF function: CO2 change since the previous sample (variant mode)
jump = fn(remote.AIRJUMP_FN)
assert jump(3.2) is None and jump(-14.9) is None and jump(None) is None and jump("x") is None
assert jump(18.25) == "AirJump_314833008: 18.2" or jump(18.25) == "AirJump_314833008: 18.3"
assert jump(-20) == "AirJump_314833008: -20.0"

# WeatherReceiver -> info.receive_derived for the Join 38 result: stored + one notice
import info
info.DERIVED = tmp / "outdoor_state.json"
sys.modules["iottalk_live"] = types.SimpleNamespace(sim_active=lambda: False)
info.receive_derived("airjump_314833008", "18.2")
info.receive_derived("airjump_314833008", "-16.0")
d = json.loads(info.DERIVED.read_text("utf-8"))["co2_jump"]
assert d["value"] == -16.0, d
with st.database() as db:
    n = db.execute("SELECT COUNT(*) FROM timer_events WHERE json_extract(body, '$.kind') = 'co2_jump'").fetchone()[0]
assert n == 1, n                                     # second jump within ALERT_GAP: no new notice
print("PASS test_remote")
