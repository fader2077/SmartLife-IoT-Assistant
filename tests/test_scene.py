"""Offline SceneController / LifeAnalytics test (Windows calls stubbed).
Run: py tests\\test_scene.py
"""
import json
import sys
import tempfile
import types
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA, st.BASE = tmp / "test.db", tmp, tmp
st.init_db()
import scene
import life
import assistant

# dry run: nothing executed, full step list
t, light = scene.run_scene("study:dry", "42")
assert "讀書模式（預覽，未執行）" in t and "SmartTimer 讀書 25 分" in t and light is None
assert "開啟 vscode" in t and "Windows 通知" in t
assert "可用情境" in scene.run_scene("party", "42")[0]

# real run with Windows parts stubbed: timer + toast go through the IoTtalk queue
calls = []
sys.modules["desktop"] = types.SimpleNamespace(
    volume=lambda v: calls.append(("volume", v)), launch=lambda a: calls.append(("open", a)),
    media=lambda v: calls.append(("media", v)))
sys.modules["pctools"] = types.SimpleNamespace(focus=lambda v: calls.append(("focus", v)))
t, light = scene.run_scene("study", "42")
assert light == [0, 90, 255] and t.count("✓") == 5, t
assert ("volume", "30") in calls and ("focus", "on") in calls and ("open", "vscode") in calls
with st.database() as db:
    cmds = [json.loads(b) for (b,) in db.execute("SELECT body FROM timer_commands ORDER BY rowid")]
assert (cmds[0]["target"], cmds[0]["action"], cmds[0]["seconds"]) == ("timer", "study", 1500)
assert (cmds[1]["target"], cmds[1]["action"]) == ("pc", "notify")
t, light = scene.run_scene("sleep", "42")
assert light == "off" and ("media", "pause:spotify") in calls
# a failing step is reported, the rest still runs
sys.modules["desktop"].volume = lambda v: 1 / 0
t, _ = scene.run_scene("game", "42")
assert "系統音量 70%✗" in t and "還原視窗✓" in t, t

# workspace layout math (fractions of the work area)
assert scene.layout((0, 0, 1920, 1040), (0.66, 0, 0.34, 1)) == (1267, 0, 652, 1040)
assert "預覽" in scene.workspace("coding:dry")[0]
assert "可用工作區" in scene.workspace("nope")[0]

# LifeAnalytics categories and Defender text
assert life.category("Code.exe") == "開發" and life.category("msedge.exe") == "瀏覽器"
assert life.category("Discord.exe") == "溝通" and life.category("foo.exe") == "其他"
day = datetime.now().strftime("%Y-%m-%d")
with st.database() as db:
    db.execute("CREATE TABLE IF NOT EXISTS pc_usage (day TEXT, app TEXT, seconds REAL, PRIMARY KEY (day, app))")
    db.executemany("INSERT INTO pc_usage VALUES (?, ?, ?)",
                   [(day, "Code.exe", 3600), (day, "msedge.exe", 1800), (day, "Spotify.exe", 600)])
assert list(life.by_category(day)) == ["開發", "瀏覽器", "娛樂"]
text, files = life.report()
assert "開發 60 分（60%）" in text and Path(files[0]).is_file()
ok_text, ok = life.fmt_defender({"AntivirusEnabled": True, "RealTimeProtectionEnabled": True,
                                 "AntivirusSignatureAge": 1, "QuickScanAge": 4294967295})
assert ok and "尚未做過快速掃描" in ok_text
assert not life.fmt_defender({"AntivirusEnabled": True, "RealTimeProtectionEnabled": False,
                              "AntivirusSignatureAge": 9, "QuickScanAge": 2})[1]

v = assistant.validate
assert v({"intent": "scene", "action": "scene", "value": "study"})
assert v({"intent": "scene", "action": "scene", "value": "rm"}) is None
assert v({"intent": "pc", "action": "life"}) and v({"intent": "pc", "action": "defender"})
print("test_scene: PASS")
