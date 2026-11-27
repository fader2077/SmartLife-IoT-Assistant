"""Habit learning -> rule suggestions, offline (synthetic history).
Run: py tests\\test_habits.py
"""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA, st.BASE = tmp / "test.db", tmp, tmp
st.init_db()
import automation as au
au.init()
import habits

now = time.mktime(time.strptime("2026-11-27 23:00", "%Y-%m-%d %H:%M"))   # a Friday
assert habits.suggestions(now) == []                                     # no history, nothing


def at(day, hhmm):
    return time.mktime(time.strptime(f"2026-11-{day:02d} {hhmm}", "%Y-%m-%d %H:%M"))


with st.database() as db:
    db.execute("CREATE TABLE IF NOT EXISTS weather_history (ts REAL, metric TEXT, value REAL)")
    # weekdays 23-26 Nov + 27: study at 20:05-20:25 (>= 5 min); a demo (60 s) does not count
    for d, hm in [(23, "20:05"), (24, "20:20"), (25, "20:10"), (26, "20:25")]:
        db.execute("INSERT INTO timer_commands (id, body, channel, created) VALUES (?, ?, '1', ?)",
                   (f"s{d}", json.dumps({"action": "study", "seconds": 1500}), at(d, hm)))
    for d in (23, 24, 25):
        db.execute("INSERT INTO timer_commands (id, body, channel, created) VALUES (?, ?, '1', ?)",
                   (f"d{d}", json.dumps({"action": "study", "seconds": 60}), at(d, "09:00")))
        # CO2 over 1000 around 15:xx on 3 days; 2 days at 10:xx (not enough)
        db.execute("INSERT INTO weather_history VALUES (?, 'co2', 1200)", (at(d, "15:20"),))
        db.execute("INSERT INTO weather_history VALUES (?, 'co2', 1100)", (at(d, "15:40"),))
    for d in (23, 24):
        db.execute("INSERT INTO weather_history VALUES (?, 'co2', 1300)", (at(d, "10:10"),))
    db.execute("INSERT INTO weather_history VALUES (?, 'temperature', 30)", (at(25, "14:00"),))

s = habits.suggestions(now)
keys = [x["key"] for x in s]
assert keys == ["study:0:1200", "env:co2:15"], keys
study, co2 = s
assert study["title"] == "平日 19:50 讀書時間快到了" and "4 天" in study["why"]
assert study["rule"]["conds"] == [["weekday", "<=", 5], ["hhmm", ">=", 1950], ["hhmm", "<", 2000],
                                  ["mode", "==", "idle"]]
assert co2["rule"]["conds"] == [["hhmm", ">=", 1430], ["hhmm", "<", 1500], ["co2", ">", 800]]
assert co2["rule"]["flow"] == "air" and "3 天" in co2["why"]

# the exact IoTtalk Join 34 function agrees: true at 19:55 on a weekday when idle
ns = {}
exec(au.RULE_FN, ns)
out = json.loads(ns["run"](json.dumps({"t": 1, "ctx": {"weekday": 5, "hhmm": 1955, "mode": "idle"},
                                       "rules": [[1, study["rule"]["conds"]]]})))
assert out["true"] == [1]

# adopt -> validated rule; it is no longer suggested. dismiss hides the other.
rid = habits.adopt("study:0:1200")
assert rid and any(r["id"] == rid and r["flow"] == "remind" for r in au.rules())
assert habits.adopt("nope") is None
habits.dismiss("env:co2:15")
assert habits.suggestions(now) == []
print("PASS test_habits")
