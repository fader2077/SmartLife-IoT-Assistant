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
# auto-pause flow: away during study, timer paused meanwhile (study False
# now), back is still reported so the scene can resume
ap = pc.Agent()
assert ap.step(s(idle=pc.AWAY + 1), 0, study=True)[0][0] == "pc_away"
assert ap.step(s(), 600, study=False)[0][0] == "pc_back"
assert ap.step(s(idle=pc.AWAY + 1), 700, study=False) == []
assert ap.step(s(), 1300, study=False) == []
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

# break reminder: BREAK_AFTER of continuous use, repeat after BREAK_REPEAT,
# a BREAK_RESET idle gap resets it, never during a study timer
br = pc.Agent()
kinds = lambda ev: [k for k, _ in ev]
assert br.step(s(idle=0), 0, False) == []
assert "pc_break" not in kinds(br.step(s(idle=1), pc.BREAK_AFTER - 10, False))
ev = br.step(s(idle=1), pc.BREAK_AFTER, False)
assert kinds(ev) == ["pc_break"] and "50 分鐘" in ev[0][1], ev
assert "pc_break" not in kinds(br.step(s(idle=1), pc.BREAK_AFTER + 60, False))
assert "pc_break" in kinds(br.step(s(idle=1), pc.BREAK_AFTER + pc.BREAK_REPEAT, False))
br.step(s(idle=pc.BREAK_RESET), pc.BREAK_AFTER + 700, False)          # rested
assert br.active_since is None
br.step(s(idle=0), 10000, False)
assert "pc_break" not in kinds(br.step(s(idle=0), 10000 + pc.BREAK_AFTER - 1, False))
st_ = pc.Agent()
st_.step(s(idle=0), 0, True)
assert "pc_break" not in kinds(st_.step(s(idle=0), pc.BREAK_AFTER * 2, True))

# CPU hog: >= CPU_HOG % of a core for CPU_HOLD s, once per CPU_COOLDOWN;
# system processes and this project never reported
h = pc.Agent()
use = {"busy.exe": 99.0, "svchost.exe": 300.0, "python.exe": 100.0, "calm.exe": 5.0}
assert h.cpu_hogs(use, 0) == [] and h.hogs == set()
assert h.cpu_hogs(use, pc.CPU_HOLD - 1) == []
got = h.cpu_hogs(use, pc.CPU_HOLD)
assert [g[0] for g in got] == ["busy.exe"] and h.hogs == {"busy.exe"}, got
assert h.cpu_hogs(use, pc.CPU_HOLD + 60) == []                   # cooldown
assert h.cpu_hogs({"busy.exe": 10.0}, pc.CPU_HOLD + 120) == [] and h.hogs == set()
assert "busy.exe" not in h.hog_since                              # streak reset
assert h.cpu_hogs({"powershell.exe": 100.0}, 0) == [] and     h.cpu_hogs({"powershell.exe": 100.0}, pc.CPU_HOLD) == []      # terminals never
if sys.platform == "win32":
    assert pc.cpu_by_app() == {} or True                          # primes
    u = pc.cpu_by_app()
    assert u and all(v >= 0 for v in u.values()), u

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
    pc.log_usage(db, s(app="chrome.exe", title="lofi - YouTube - Google Chrome"), 120)
    pc.log_usage(db, s(app="chrome.exe", title="secret plan - YouTube", idle=pc.AWAY), 999)
    cols = [r[1] for r in db.execute("PRAGMA table_info(pc_distract)")]
    assert cols == ["day", "word", "seconds"]                     # no title column
u = pc.usage_today()
assert "📵 分心網站／程式 2 分（youtube 2 分）" in u, u
assert "Code 20 分" in u and "chrome 7 分" in u and "0.5 小時" in u, u

# 7-day usage for the Dashboard chart: oldest first, empty days are zero
from datetime import datetime as _dt
with st.database() as db:
    db.execute("INSERT INTO pc_usage VALUES ('2026-11-20', 'Steam.exe', 5400)")
    db.execute("INSERT INTO pc_usage VALUES ('2026-11-20', 'Code.exe', 1800)")
wk = pc.week_usage(_dt(2026, 11, 26))
assert len(wk) == 7 and wk[0] == ["11/20", 2.0, "Steam"] and wk[-1][0] == "11/26", wk
assert wk[1] == ["11/21", 0, ""]

# study detection reads the focus job
assert not pc.studying()
with st.database() as db:
    st.set_job(db, "focus", "r", "study", 9e9)
assert pc.studying()
with st.database() as db:
    db.execute("UPDATE timer_jobs SET paused_left = 60 WHERE id = 'focus'")
assert not pc.studying()                              # paused is not studying

# real sensors on this PC (read-only; Windows only, CI runs Linux)
assert pc.Agent().describe() == "PCAgent 尚未取得資料。"
if sys.platform == "win32":
    r = pc.sample()
    assert r["idle"] >= 0 and 0 <= r["cpu"] <= 100 and isinstance(r["app"], str)
    a.last = r
    assert "CPU" in a.describe()

# cleanup ranking: biggest idle apps first; KEEP never listed; time counted
# only from when tracking began
apps = {"Steam.exe": {"mem": 3 * 2**30, "started": 0},
        "Code.exe": {"mem": 2**30, "started": 0},
        "notes.exe": {"mem": 50 * 2**20, "started": 9000},
        "explorer.exe": {"mem": 9 * 2**30, "started": 0}}
seen = {"Code.exe": 9900, "Spotify.exe": 5000}           # tracking began at 5000
rows = pc.rank_idle(apps, seen, 10000, min_idle=1800)
assert [r[0] for r in rows] == ["Steam.exe"] and rows[0][2] == 5000, rows
rows = pc.rank_idle(apps, seen, 10000, min_idle=60)
assert [r[0] for r in rows] == ["Steam.exe", "Code.exe", "notes.exe"], rows
t = pc.fmt_idle(rows, 88)
assert "88%" in t and "Steam 3.0 GB" in t and "notes 50 MB" in t and "/pc_close" in t
assert "沒有超過" in pc.fmt_idle([], 40)
assert "記憶體節省" in pc.fmt_idle([("chrome.exe", 2**30, 4000)])

# RAM reminder: only after MEM_HOLD above MEM_HIGH, then cooldown
m = pc.Agent()
assert not m.mem_alert(pc.MEM_HIGH, 0)
assert m.mem_alert(pc.MEM_HIGH + 1, pc.MEM_HOLD)
assert not m.mem_alert(95, pc.MEM_HOLD + 10)
assert not m.mem_alert(50, 99999) and not m.mem_alert(95, 99999)   # reset hold
if sys.platform == "win32":
    assert "為了安全不關閉" in pc.execute("close", "definitely_not_running")

# disk report: places >= 1 GB biggest first, old big downloads, never deletes
info = {"percent": 91, "free": 80 * 2**30,
        "places": [("資源回收筒", 49 * 2**30, "清空"), ("pip 快取", 39 * 2**30, "pip cache purge"),
                   ("npm 快取", 100 * 2**20, "npm cache clean --force")],
        "old": [("ubuntu.iso", 6 * 2**30, 260.4)]}
t = pc.fmt_disk(info)
assert t.startswith("💽 C: 已用 91%，剩 80.0 GB") and "npm" not in t, t
assert t.index("資源回收筒 49.0 GB") < t.index("pip 快取 39.0 GB")
assert "ubuntu.iso 6.0 GB（260 天）" in t and "不會自動刪除" in t
dk = pc.Agent()
assert not dk.disk_alert(pc.DISK_HIGH - 1, 0)
assert dk.disk_alert(pc.DISK_HIGH, 0) and not dk.disk_alert(99, 3600)
assert dk.disk_alert(99, pc.DISK_COOLDOWN)
old = tmp / "dl"
old.mkdir()
(old / "big.bin").write_bytes(b"\0" * pc.BIG_FILE)
(old / "new.bin").write_bytes(b"\0" * pc.BIG_FILE)
(old / "small.txt").write_text("x")
import os
os.utime(old / "big.bin", (0, 1000))
got = pc.old_big_files(str(old), 1000 + 31 * 86400)
assert [g[0] for g in got] == ["big.bin"], got
assert pc.folder_size(str(old)) == 2 * pc.BIG_FILE + 1

# Dashboard / LLM whitelist
assert assistant.validate({"intent": "pc", "action": "disk"})["action"] == "disk"
assert assistant.validate({"intent": "pc", "action": "cleanup"})["action"] == "cleanup"
assert assistant.validate({"intent": "pc", "action": "close", "value": "Steam.exe"}) \
    == {"intent": "pc", "action": "close", "value": "Steam.exe"}
assert assistant.validate({"intent": "pc", "action": "close", "value": ""}) is None
assert assistant.validate({"intent": "pc", "action": "lock"}) == {
    "intent": "pc", "action": "lock"}
assert assistant.validate({"intent": "pc", "action": "shutdown"}) is None
assert pc.execute("guard", "off") == "專注防分心已關閉。" and not pc.agent.guard
assert "不支援" in pc.execute("format_c", None)

# delayed screen off (sleep scene): timer scheduled, not run immediately
calls = []
pc.screen_off = lambda: calls.append(1)
import threading
real_timer = threading.Timer
threading.Timer = lambda d, f: type("T", (), {"start": lambda self: calls.append(("timer", d))})()
assert pc.execute("screen_off", 30).startswith("🌙 30 秒後") and calls == [("timer", 30)]
assert pc.execute("screen_off", None).startswith("🌙 螢幕已關閉") and calls[-1] == 1
threading.Timer = real_timer

print("test_pc: PASS")
