"""Offline IoTtalk re-bind test (fake GUI client; no network, no password).
Run: py tests\\test_rebind.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["IOTTALK_PROJECT_PWD"] = "x"
import iottalk_rebind as rb

DATA = {"in_device": [
    {"p_idf_list": [["CO2_314833008"]], "p_dm_name": ["M2_314833008", None, False],
     "in_do_id": 5863, "dm_type": "other"},
    {"p_idf_list": [["PCStatus-I_314833008"]], "p_dm_name": ["pcagent314833008", 28990, False],
     "in_do_id": 6083, "dm_type": "other"},
    {"p_idf_list": [["Geolocation"]], "p_dm_name": ["GPS", None, 1],
     "in_do_id": 5922, "dm_type": "other"}],
    "out_device": [
    {"p_odf_list": [["Color-O"], ["Luminance-O"]], "p_dm_name": ["Bulb", None, False],
     "out_do_id": 5862, "dm_type": "other"}], "join": []}

assert rb.blocks(DATA)[0] == ("5863", ["CO2_314833008"], None, "M2_314833008")
assert rb.choose([["m2hw7314833008", False, 7], ["someone_else", False, 8]]) == ("m2hw7314833008", 7)
assert rb.choose([["1a2b.Bulb", False, 9], ["9163.Bulb", False, 10]]) is None   # not ours
assert rb.choose([["pcagent314833008", False, 1], ["pcagent314833008", False, 2]]) is None


class Fake:
    def __init__(self):
        self.bound, self.restarted = [], 0

    def login(self, pwd):
        return pwd == "x"

    def reload(self):
        return DATA

    def candidates(self, do_id, feats):
        return {"5863": [["m2hw7314833008", False, 77]], "5922": [],
                "5862": [["1a2b.Bulb", False, 9]]}[do_id]

    def bind(self, *a):
        self.bound.append(a)

    def restart(self):
        self.restarted += 1

    stopped = False

    def ensure_on(self):
        was, self.stopped = self.stopped, False
        return was


f = Fake()
b, sk = rb.rebind(client=f)
assert b == ["m2hw7314833008"] and f.bound == [("5863", "m2hw7314833008", 77)] and f.restarted == 1
assert sorted(sk) == ["Bulb", "GPS"]
t = rb.text(b, sk)
assert "已自動重新綁定 1 個" in t and "Bulb 請重新整理" in t
assert "專案原本是停止" not in t
f3 = Fake(); f3.stopped = True
b3, sk3 = rb.rebind(client=f3)
assert f3.stopped is False and "已重新開啟" in rb.text(b3, sk3)
f2 = Fake()
assert rb.rebind(dry_run=True, client=f2)[0] == ["m2hw7314833008"] and f2.bound == [] and f2.restarted == 0
assert "沒有需要重新綁定" in rb.text([], ["GPS"]) and "Bulb" not in rb.text([], ["GPS"])
os.environ["IOTTALK_PROJECT_PWD"] = "wrong"
try:
    rb.rebind(client=Fake())
    raise AssertionError("login should fail")
except RuntimeError as e:
    assert "登入失敗" in str(e)

# watchdog trigger: several command paths (or M2 + one) dead, rate-limited
import watchdog as wd
three = {"cmd:timer": "", "cmd:music": "", "cmd:pc": ""}
assert wd.should_rebind(three, 0, 1000)
assert not wd.should_rebind(three, 900, 1000)                 # within 10 min
assert wd.should_rebind({"m2": "", "cmd:pc": ""}, 0, 1000)
assert not wd.should_rebind({"cmd:pc": ""}, 0, 1000)          # one DA down: no
assert not wd.should_rebind({"m2": ""}, 0, 1000)
# every DA in this repo is rebound after the 05:00 reset (2026-12-12: the outdoor
# station and PowerMeter were missing here and stayed unbound for 18 hours)
import re
ROOT = Path(__file__).resolve().parent.parent
for sa in ROOT.glob("*/SA.py"):
    m = re.search(r"^device_name\s*=\s*['\"]([^'\"]+)", sa.read_text("utf-8"), re.M)
    assert m and m.group(1) in rb.OURS, f"{sa.parent.name}: {m and m.group(1)} not in iottalk_rebind.OURS"
print("test_rebind: PASS")
