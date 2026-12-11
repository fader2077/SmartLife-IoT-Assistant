"""Join 42 window advice: the uploaded join function, run here, and the
WeatherReceiver side (one Discord notice per change, then quiet). Offline.
Run: py tests\\test_window.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB = tmp / "test.db"
st.DATA = tmp
st.init_db()
os.environ["SMARTLIFE_CHANNEL_ID"] = "123"
import info

info.DERIVED = tmp / "outdoor_state.json"
ns = {}
exec(info.WINDOW_FN, ns)
run = ns["run"]

assert run(1200, 70.0, 22.0, "陰") == "Window_314833008: 1"
assert run(600, 70.0, 22.0, "陰") == "Window_314833008: 0"          # air inside is fine
assert run(1200, 70.0, 22.0, "陰有雨") == "Window_314833008: 0"      # raining
assert run(1200, 70.0, 33.0, "晴") == "Window_314833008: 0"          # too hot outside
assert run(1200, 90.0, 22.0, "多雲") == "Window_314833008: 0"        # too humid
assert run(1200, 70.0, 22.0, None) == "Window_314833008: 1"          # no weather text yet
assert run(1200, 70.0, None, "陰") is None and run(1200) is None


def notices():
    with st.database() as db:
        return [json.loads(r["body"])["text"] for r in
                db.execute("SELECT body FROM timer_events WHERE source = 'info'")]


for v in ("0", "1", "1", "1", "0", "1"):           # one notice for the first change to 1 (3 h gap)
    info.receive_derived("window_314833008", v)
assert len(notices()) == 1 and "Join 42" in notices()[0], notices()
assert json.loads(info.DERIVED.read_text("utf-8"))["window"]["value"] == 1
# Joins 43-45: station values arrive as "<DF name>: <value>" (M2's IDF function)
for name, v in (("hc_temperature_314833008", " 21.9"), ("hc_humidity_314833008", "89"),
                ("hc_weather_314833008", " 陰"), ("hc_humidity_314833008", "nan"), ("hc_rain_314833008", "1")):
    info.receive_station(name, v)
info.receive_station("hc_station_314833008", " 屏東（C2R17）")             # Join 48: which station
assert info.station() == {"temp": 21.9, "hum": 89.0, "weather": "陰", "station": "屏東（C2R17）"}, info.station()
assert info.station(now=__import__("time").time() + 3600) == {}          # stale after 30 min
# Join 50: compared stations as one JSON string; bad JSON is ignored
info.receive_station("hc_compare_314833008", '{"main":"C0R170","s":[{"id":"C0R170","name":"屏東","series":[]}]}')
info.receive_station("hc_compare_314833008", "not json")
assert info.station()["compare"]["s"][0]["name"] == "屏東"
# Join 49 (variant): a jump right after a station change is not weather -> no Discord notice
ns49 = {}
exec(info.TEMPJUMP_FN, ns49)
assert ns49["run"](-2.5) == "TempJump_314833008: -2.5" and ns49["run"](1.9) is None and ns49["run"](None) is None
info.receive_station("hc_station_314833008", "玉山（南投縣信義鄉）")      # switched from 屏東
before = len(notices())
info.receive_derived("tempjump_314833008", "-24.1")
assert info._load()["temp_jump"]["ignored"] is True and len(notices()) == before
state = info._load(); state["station_switched"] = 0; info._save(state)
info.receive_derived("tempjump_314833008", "-3.0")
assert len(notices()) == before + 1 and "Join 49" in notices()[-1]

import automation
automation.STATE = tmp / "auto_state.json"
automation.init()
ctx = automation.context()
assert ctx["hc_temp"] == 21.9 and ctx["hc_hum"] == 89.0 and ctx["window"] == 1, ctx
assert automation.parse_rule("新竹溫度超過 28 就提醒我")[0]["conds"] == [["hc_temp", ">", 28]]
assert automation.parse_rule("測站溫度超過 28 就提醒我")[0]["conds"] == [["hc_temp", ">", 28]]
print("test_window PASS")
