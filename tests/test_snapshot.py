"""IoTtalk project snapshot / drift detection, offline (fake classgui client).
Run: py tests\\test_snapshot.py
"""
import copy
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st
tmp = Path(tempfile.mkdtemp())
st.DATA = tmp
import iottalk_snapshot as snap
snap.BASELINE, snap.LAST = tmp / "base.json", tmp / "drift.json"

CODE = {1001: "def run(*args):\n    return 1\n", 998: "def run(*args):\n    return 2\n"}


class R:
    def __init__(self, v): self.v = v
    def json(self): return self.v


class Fake:
    def __init__(self):
        self.data = {"in_device": [
            {"p_idf_list": [["Temperature_314833008", 11], ["CO2_314833008", 12]], "p_dm_name": ["m2hw7314833008", 5, False], "in_do_id": 1},
            {"p_idf_list": [["RainProb-I_314833008", 13]], "p_dm_name": ["infohub314833008", 6, False], "in_do_id": 2}],
            "out_device": [{"p_odf_list": [["message-o-314833008-v2", 21]], "p_dm_name": ["weatherreceiver314833008_v2", 7, False], "out_do_id": 3},
                           {"p_odf_list": [["Color-O", 22]], "p_dm_name": ["b9bb.Bulb", 8, False], "out_do_id": 4}],
            "join": [[100, "Join 37", 36], [101, "Join 30", 29]]}
        self.stage = {100: {"all_idfo_id": [12, 11], "all_idf_info": [["sample"], ["sample"]], "all_idf_fn_id": [-1, -1],
                            "join_fn_id": 1001, "join_index": [2, 1], "odf_info": [11]},
                      101: {"all_idfo_id": [13], "all_idf_info": [["sample"]], "all_idf_fn_id": [998],
                            "join_fn_id": None, "join_index": [], "odf_info": [11]}}

    def reload(self): return self.data

    def post(self, path, data):
        if path == "/get_monitor_info":
            return R({"odf_info": [["message-o", 21]]})
        if path == "/get_stage1_info":
            return R(self.stage[json.loads(data["stage1_info"])["id_list"]["na_id"]])
        if path == "/get_function_info":
            return R({"code": CODE[int(data["fn_id"])]})
        raise AssertionError(path)


import iottalk_rebind
iottalk_rebind.P_ID = 1
f = Fake()
s = snap.snapshot(f)
j = s["joins"]["Join 37"]
assert j["inputs"]["m2hw7314833008.Temperature_314833008"]["arg"] == 1 and j["join_fn"]["code"] == CODE[1001]
assert s["joins"]["Join 30"]["inputs"]["infohub314833008.RainProb-I_314833008"]["fn"]["sha"]
assert s["devices"]["Bulb"] == {"out": ["Color-O"]}
assert "pass" not in json.dumps(s) and s["devices"]["m2hw7314833008"]["in"] == ["CO2_314833008", "Temperature_314833008"]

assert "尚未建立基準" in snap.check(f)["changes"][0]
snap.save_baseline(s)
res = snap.check(f)
assert res["changes"] == [] and "都和基準相同" in snap.text(res) and json.loads(snap.LAST.read_text("utf-8"))["joins"] == 2

# drift: join function edited, argument order swapped, a join removed, a bound name changed (ignored)
g = Fake()
CODE[1002] = "def run(*args):\n    return 'edited'\n"
g.stage[100] = {**g.stage[100], "join_fn_id": 1002, "join_index": [1, 2]}
g.data["join"] = [[100, "Join 37", 36]]
g.data["out_device"][0]["p_dm_name"][1] = 99
g.data["out_device"][1]["p_dm_name"][0] = "1cfa.Bulb"                 # Bulb page reloaded: new prefix
g.data["in_device"][0]["p_idf_list"][0][0] = "Temperature_314833008｜CO₂ 800"   # live alias
ch = snap.check(g)["changes"]
assert ch[0].startswith("❌ Join 30 不見了"), ch
assert "⚠️ Join 37 Join 函式被改了" in ch and any("參數順序 1 → 2" in c for c in ch), ch
assert len(ch) == 4, ch                                     # two args reordered + fn + missing join
assert "IoTtalk 設定和基準不同" in snap.text({"changes": ch, "joins": 1})

# watchdog: once a day after 05:20
import watchdog as wd
day = time.strftime("%Y-%m-%d")
t520 = time.mktime(time.strptime(day + " 05:21", "%Y-%m-%d %H:%M"))
t510 = time.mktime(time.strptime(day + " 05:10", "%Y-%m-%d %H:%M"))
assert wd.drift_due("", t520) and not wd.drift_due(day, t520) and not wd.drift_due("", t510)
print("PASS test_snapshot")
