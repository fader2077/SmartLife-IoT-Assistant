"""Offline daily-summary test (temp DB, synthetic rows).
Run: py tests\\test_summary.py
"""
import sys
import json
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import summary

# focus time: a study cut short by stop counts only until the stop
cmds = [(0, "study", 1500), (600, "stop", 0), (1000, "study", 1500),
        (1000 + 1500, "break", 300)]
assert summary.focus_minutes(cmds, 99999) == (2, 35.0)
assert summary.focus_minutes([(0, "study", 1500)], 300) == (1, 5.0)  # still running
# pause ends a segment, resume starts one (ends at the next timer command)
assert summary.focus_minutes([(0, "study", 1500), (600, "pause", 0),
                              (900, "resume", 0), (1800, "stop", 0)], 9999) == (1, 25.0)

# once a day at/after the configured time
d = datetime(2026, 11, 26, 21, 59)
assert not summary.due(d, "22:00", None)
assert summary.due(d.replace(hour=22, minute=0), "22:00", None)
assert not summary.due(d.replace(hour=23), "22:00", "2026-11-26")
assert summary.last_sent() is None
summary.mark_sent("2026-11-26")
assert summary.last_sent() == "2026-11-26"

# collect + format from real tables
day = datetime(2026, 11, 26, 12)
t0, _ = summary.day_bounds(day)
with st.database() as db:
    for i, (a, s, at) in enumerate([("study", 1500, 3600), ("stop", 0, 3600 + 1200)]):
        db.execute("INSERT INTO timer_commands (id, body, channel, label, created, "
                   "processed, acknowledged) VALUES (?, ?, '1', '', ?, 1, 1)",
                   (f"c{i}", json.dumps({"target": "timer", "action": a, "seconds": s}),
                    t0 + at))
    db.execute("CREATE TABLE IF NOT EXISTS pc_usage (day TEXT, app TEXT, seconds REAL, "
               "PRIMARY KEY (day, app))")
    db.execute("INSERT INTO pc_usage VALUES ('2026-11-26', 'Code.exe', 7200)")
    db.execute("INSERT INTO pc_usage VALUES ('2026-11-26', 'chrome.exe', 1800)")
    for k, sc in enumerate((80, 90)):
        db.execute("INSERT INTO timer_events (id, request_id, body, created, source) "
                   "VALUES (?, 'r', ?, ?, 'pose')",
                   (f"p{k}", json.dumps({"kind": "pose_score", "score": sc}), t0 + 100))
    db.execute("CREATE TABLE IF NOT EXISTS weather_history (ts REAL, metric TEXT, value REAL)")
    db.execute("INSERT INTO weather_history VALUES (?, 'co2', 410)", (t0 + 50,))
    db.execute("INSERT INTO weather_history VALUES (?, 'co2', 520)", (t0 + 60,))
    db.execute("INSERT INTO weather_history VALUES (?, 'co2', 999)", (t0 - 60,))  # yesterday
    db.execute("INSERT INTO todos (owner, title, done, created_at) VALUES ('1', '期末報告', 0, 0)")
    db.execute("INSERT INTO todos (owner, title, done, created_at, completed_at) "
               "VALUES ('1', '買牛奶', 1, 0, ?)", (t0 + 10,))
    db.execute("CREATE TABLE IF NOT EXISTS pc_distract (day TEXT, word TEXT, seconds REAL, "
               "PRIMARY KEY (day, word))")
    db.execute("INSERT INTO pc_distract VALUES ('2026-11-26', 'youtube', 1200)")
    db.execute("INSERT INTO pc_distract VALUES ('2026-11-26', 'bilibili', 600)")
c = summary.collect(day, now=t0 + 86000)
assert c["focus"] == (1, 20.0) and c["posture"] == (85.0, 2), c
assert c["weather"]["co2"] == (410, 520) and c["done_today"] == 1
t = summary.fmt(c)
assert "📊 11/26 每日總結" in t and "專注 1 次，共 20 分鐘" in t
assert "使用電腦 2.5 小時（Code 120 分、chrome 30 分）" in t
assert "姿勢平均 85 分" in t and "CO₂ 410–520 ppm" in t and "M2 實際位置未確認" in t
assert "📵 分心網站／程式 30 分（youtube 20 分、bilibili 10 分）" in t, t
assert "今天完成 1 項待辦；還有 1 項：期末報告" in t and "告警" not in t
assert "明天" not in t
c["tomorrow"] = [["明天", "09:00", "期末 Demo"], ["明天", "整天", "校慶"]]
assert "📅 明天：09:00 期末 Demo、整天 校慶" in summary.fmt(c)

empty = summary.fmt(summary.collect(datetime(2026, 1, 1)))
assert "今天沒有專注計時" in empty and "使用電腦" not in empty

# weekly: 7 days ending on the given day, sums and week-wide min/max
wk = summary.collect_week(datetime(2026, 11, 26, 12), now=t0 + 86000)
assert len(wk) == 7 and wk[0]["date"] == "11/20" and wk[-1]["date"] == "11/26"
w = summary.fmt_week(wk)
assert w.startswith("🗓️ 週總結 11/20–11/26"), w
assert "專注 1 次，共 20 分鐘" in w and "電腦 2.5 小時" in w and "最多 11/26 2.5 小時" in w
assert "Code 2.0 小時" in w and "姿勢平均 85 分（1 天有監測）" in w
assert "📵 分心網站／程式 30 分（youtube 20 分、bilibili 10 分）" in w
assert "CO₂ 410–999 ppm" in w and "這週完成 1 項待辦；目前還有 1 項" in w
assert "這週沒有專注計時" in summary.fmt_week(summary.collect_week(datetime(2026, 1, 10)))

assert summary.fmt_distract([("youtube", 25)]) == "📵 分心網站／程式 25 秒（youtube 25 秒）"

# focus score: 50 focus + 25 distraction + 25 posture (rescaled without posture)
base = {"focus": (4, 120.0), "apps": [("Code.exe", 1)], "distract": [], "posture": (80.0, 10), "away": 0}
assert summary.score(base) == (95, "表現很好，保持！")
half = dict(base, focus=(2, 60.0), posture=None)                 # 25 + 25 of 75
assert summary.score(half)[0] == 67 and "離目標 120 分" in summary.score(half)[1]
dis = dict(base, distract=[("youtube", 1800)], away=2)           # 50 + 0 + 20 = 70
sc = summary.score(dis)
assert sc[0] == 70 and "分心網站 30 分" in sc[1] and "離開 2 次" in sc[1], sc
bad_pose = dict(base, posture=(20.0, 5))
assert "姿勢分數偏低" in summary.score(bad_pose)[1]
assert summary.score(dict(base, focus=(0, 0.0), apps=[])) is None
assert "🎯 專注分數 70/100" in summary.fmt(dict(c, **{k: dis[k] for k in ("focus", "apps", "distract", "posture", "away")}))

card = summary.today_card(dis)
assert card == {"score": 70, "tip": card["tip"], "focus_min": 120, "distract_min": 30, "away": 2}, card
assert summary.today_card(dict(base, focus=(0, 0.0), apps=[]))["score"] is None

# morning briefing (inputs injected; M2 reading must be fresh)
import time as _t
mt = summary.morning(datetime(2026, 11, 27, 8, 0),
                     weather={"co2": {"value": 450, "timestamp": _t.time()},
                              "temperature": {"value": 20.04, "timestamp": 0}},
                     forecast_text="今天晴，氣溫 18 到 25 度。",
                     agenda=[["今天", "09:30", "IoT Demo"]])
assert mt.startswith("☀️ 早安！11/27 簡報"), mt
assert "📅 今天：09:30 IoT Demo" in mt and "📝 待辦：期末報告" in mt
assert "CO₂ 450 ppm" in mt and "溫度" not in mt                # stale temp left out
assert "🌦️ 今天晴" in mt

print("test_summary: PASS")
