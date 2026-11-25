"""Offline PCAgent test (temp DB, synthetic samples; real sensors read once).
Run: py tests\\test_pc.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import pc
import assistant


def s(idle=0, app="Code.exe", title="pc.py", locked=False, battery=None,
      plugged=None):
    return {"idle": idle, "app": app, "title": title, "locked": locked,
            "cpu": 10, "mem": 50, "disk": 60, "battery": battery,
            "plugged": plugged}


a = pc.Agent()
# away / back only reported during a study session
assert a.step(s(idle=pc.AWAY + 1), 1000, study=True)[0][0] == "pc_away"
assert a.step(s(idle=pc.AWAY + 50), 1050, study=True) == []        # once
back = a.step(s(), 1000 + 600, study=True)
assert back[0][0] == "pc_back" and "分鐘" in back[0][1], back
b = pc.Agent()
assert b.step(s(locked=True), 0, study=False) == [] and b.away_since == 0
assert b.step(s(), 60, study=False) == []

# distraction: same site for DISTRACT_HOLD during study, then cooldown
c = pc.Agent()
yt = s(app="chrome.exe", title="lofi - YouTube")
assert c.step(yt, 0, True) == []
assert c.step(yt, pc.DISTRACT_HOLD - 1, True) == []
ev = c.step(yt, pc.DISTRACT_HOLD, True)
assert ev and ev[0][0] == "pc_distract" and "youtube" in ev[0][1], ev
assert c.step(yt, pc.DISTRACT_HOLD + 5, True) == []                # cooldown
assert c.step(yt, pc.DISTRACT_HOLD + 5, False) == []               # no study
c.guard = False
assert c.step(yt, 0, True) == [] and c.step(yt, 9999, True) == []
assert pc.distracting("Code.exe", "pc.py - SmartLife") is None

# battery: warn once when unplugged and low, re-arm after charging
d = pc.Agent()
assert d.step(s(battery=15, plugged=False), 0, False)[0][0] == "pc_battery"
assert d.step(s(battery=14, plugged=False), 5, False) == []
assert d.step(s(battery=40, plugged=True), 10, False) == []
assert d.step(s(battery=15, plugged=False), 15, False)[0][0] == "pc_battery"

# usage log: only active, unlocked time; app names only
with st.database() as db:
    pc.log_usage(db, s(app="Code.exe"), 600)
    pc.log_usage(db, s(app="Code.exe"), 600)
    pc.log_usage(db, s(app="chrome.exe"), 300)
    pc.log_usage(db, s(app="chrome.exe", idle=pc.AWAY), 999)
    pc.log_usage(db, s(app="chrome.exe", locked=True), 999)
u = pc.usage_today()
assert "Code 20 分" in u and "chrome 5 分" in u and "0.4 小時" in u, u

# study detection reads the focus job
assert not pc.studying()
with st.database() as db:
    st.set_job(db, "focus", "r", "study", 9e9)
assert pc.studying()

# real sensors on this PC (read-only; Windows only, CI runs Linux)
assert pc.Agent().describe() == "PCAgent 尚未取得資料。"
if sys.platform == "win32":
    r = pc.sample()
    assert r["idle"] >= 0 and 0 <= r["cpu"] <= 100 and isinstance(r["app"], str)
    a.last = r
    assert "CPU" in a.describe()

# Dashboard / LLM whitelist
assert assistant.validate({"intent": "pc", "action": "lock"}) == {
    "intent": "pc", "action": "lock"}
assert assistant.validate({"intent": "pc", "action": "shutdown"}) is None
assert pc.execute("guard", "off") == "專注防分心已關閉。" and not pc.agent.guard
assert "不支援" in pc.execute("format_c", None)

print("test_pc: PASS")
