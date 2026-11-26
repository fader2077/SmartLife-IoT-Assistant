"""Offline pctools test (temp DB and sandbox files; no Windows API calls).
Run: py tests\\test_pctools.py
"""
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import pctools as t
import summary
import assistant

# clean: preview never deletes, confirm on the sandbox deletes
box = t.test_dir()
(box / "big.bin").write_bytes(os.urandom(3 * 2**20))
pre = t.clean("test")
assert "預覽" in pre and "3 MB" in pre and (box / "big.bin").exists(), pre
done = t.clean("test:confirm")
assert "釋放 3 MB" in done and not (box / "big.bin").exists(), done
assert "已經是空的" in t.clean("test:confirm")
assert "可清理的項目" in t.clean("rm -rf")
# Temp: only files older than TEMP_AGE, and never the live session dirs
temp = tmp / "temp"
(temp / "claude").mkdir(parents=True)
for name in ("old.tmp", "new.tmp", "claude/old.tmp"):
    (temp / name).write_bytes(b"x")
old = time.time() - 2 * t.TEMP_AGE
os.utime(temp / "old.tmp", (old, old))
os.utime(temp / "claude/old.tmp", (old, old))
assert [Path(p).name for p, _ in t._files(temp, t.TEMP_AGE)] == ["old.tmp"]

# distraction limit
assert t.over_limit([("bilibili", 1900), ("youtube", 60)], 30, set()) == ["bilibili"]
assert t.over_limit([("bilibili", 1900)], 30, {"bilibili"}) == []
assert t.over_limit([("bilibili", 9999)], 0, set()) == []
day = datetime.now().strftime("%Y-%m-%d")
with st.database() as db:
    db.execute("CREATE TABLE IF NOT EXISTS pc_distract "
               "(day TEXT, word TEXT, seconds REAL, PRIMARY KEY (day, word))")
    db.execute("INSERT INTO pc_distract VALUES (?, 'bilibili', ?)",
               (day, t.LIMIT_MIN * 60 + 5))
ev = t.limit_events({"app": "Code.exe", "title": "x"})
assert ev and ev[0][0] == "pc_limit" and "bilibili" in ev[0][1], ev
assert t.limit_events({"app": "Code.exe", "title": "x"}) == []      # once a day
assert "已超過" in t.limit_report()

# focus matching: exe names exactly, other words inside titles
assert t.matches("Discord.exe", "general", ["discord.exe"])
assert not t.matches("Code.exe", "discord.py notes", ["discord.exe"])
assert t.matches("python.exe", "smartlife-test-window", [t.TEST_TITLE])

# downloads: duplicates by content, oldest copy kept
data = os.urandom(2 * 2**20)
(box / "a.pdf").write_bytes(data)
(box / "a (1).pdf").write_bytes(data)
(box / "b.pdf").write_bytes(os.urandom(2 * 2**20))       # same size, other bytes
os.utime(box / "a.pdf", (old, old))
info = t.downloads_scan(box)
assert len(info["dups"]) == 1, info
keep, dups, b = info["dups"][0]
assert Path(keep).name == "a.pdf" and [Path(p).name for p in dups] == ["a (1).pdf"]
inst = box / "setup.exe"
inst.write_bytes(os.urandom(11 * 2**20))
very_old = time.time() - 40 * 86400
os.utime(inst, (very_old, very_old))
assert [n for n, _, _ in t.downloads_scan(box)["old"]] == ["setup.exe"]
text = t.downloads("test")
assert "重複檔 1 個" in text and "沒有移動任何檔案" in text, text

# assistant whitelist: real deletes are Discord-only
v = assistant.validate
assert v({"intent": "pc", "action": "clean", "value": "pip"})["value"] == "pip"
assert v({"intent": "pc", "action": "clean", "value": "test:confirm"})
assert v({"intent": "pc", "action": "clean", "value": "pip:confirm"}) is None
assert v({"intent": "pc", "action": "clean", "value": "recycle:confirm"}) is None
assert v({"intent": "pc", "action": "downloads", "value": "confirm"}) is None
assert v({"intent": "pc", "action": "focus", "value": "on"})
assert v({"intent": "pc", "action": "startup"}) and v({"intent": "pc", "action": "limit"})
print("test_pctools: PASS")

# desktop controller: pure parts only (Windows APIs are tested live)
import desktop
ss = [("MSEdge", "some video"), ("Spotify.exe", "Song"), ("python.exe", "smartlife-test-audio")]
assert desktop.pick(ss, "spotify") == 1
assert desktop.pick(ss, "test") == 2
assert desktop.pick(ss[:2], "test") is None              # never falls back to a real app
assert "允許清單" in desktop.launch("cmd.exe /c del")
assert "媒體指令" in desktop.media("rm:spotify")
assert v({"intent": "pc", "action": "media", "value": "next:spotify"})
assert v({"intent": "pc", "action": "media", "value": "next;spotify"}) is None
assert v({"intent": "pc", "action": "volume", "value": "101"}) is None
assert v({"intent": "pc", "action": "volume", "value": "35"})["value"] == "35"
# ls / cd stay inside real folders and never fail on bad input
import pctools as t2
assert "找不到資料夾" in t2.cd("no/such/folder")
t2.cd(str(tmp))
assert t2.cwd() == tmp and str(tmp) in t2.ls("")
print("test_pctools desktop: PASS")

# study scene: focus workspace on with PC_FOCUS_AUTO, restored when study ends
import asyncio
import json
import time as _time
import scenes
scenes.FOCUS_AUTO = "test"
asyncio.run(scenes.study_mode(42, 30))
with st.database() as db:
    tail = [(b["target"], b["action"], b.get("value")) for b in (
        json.loads(r["body"]) for r in db.execute(
            "SELECT body FROM timer_commands ORDER BY created"))][-5:]
assert ("pc", "focus", "test") in tail, tail
asyncio.run(scenes.on_event({"kind": "study_done", "timestamp": _time.time()},
                            {"channel": "42"}))
with st.database() as db:
    tail = [(b["target"], b["action"], b.get("value")) for b in (
        json.loads(r["body"]) for r in db.execute(
            "SELECT body FROM timer_commands ORDER BY created"))][-4:]
assert ("pc", "focus", "off") in tail, tail
print("test_pctools focus scene: PASS")
