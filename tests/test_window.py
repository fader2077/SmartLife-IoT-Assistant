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
print("test_window PASS")
