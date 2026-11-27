"""Habit learning: suggest AutoEngine rules from what actually happened.

Looks at the last DAYS days of local history and proposes rules the user can
adopt with one click (the rule is then evaluated by IoTtalk Join 34 like any
other):

  study habit   SmartTimer study sessions (>= 5 min) that started in the same
                30-minute slot on >= MIN_DAYS different days, split weekday /
                weekend  ->  remind 10 minutes before the usual start
  environment   M2 hours of the day where CO2 / temperature / humidity went
                over a threshold on >= MIN_DAYS different days  ->  act half
                an hour before that hour, only if the value is already rising

Every suggestion carries its evidence (how many days, which slot). Dismissed
suggestions and ones already adopted (same rule name) are not shown again.
Nothing is sent anywhere: this only reads smartlife.db.
"""
import json
import time
from collections import defaultdict

import smart_timer as st

DAYS = 28
MIN_DAYS = 3
MIN_STUDY = 300                       # seconds; shorter sessions are demos / tests
ENV = [  # metric, op, threshold, flow, earlier condition, label
    ("co2", ">", 1000, "air", ["co2", ">", 800], "CO₂ 超過 1000 ppm"),
    ("temperature", ">", 28, "remind", ["temp", ">", 26], "室溫超過 28 °C"),
    ("humidity", ">", 75, "remind", ["humidity", ">", 70], "濕度超過 75%"),
]
WEEKDAY, WEEKEND = [["weekday", "<=", 5]], [["weekday", ">=", 6]]


def _hhmm(minutes):
    minutes %= 24 * 60
    return minutes // 60 * 100 + minutes % 60


def _clock(minutes):
    minutes %= 24 * 60
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def study_suggestions(now):
    with st.database() as db:
        rows = db.execute(
            "SELECT created, body FROM timer_commands WHERE created > ? "
            "AND json_extract(body, '$.action') = 'study'", (now - DAYS * 86400,)).fetchall()
    slots = defaultdict(set)                         # (weekend, slot start minute) -> days
    for r in rows:
        b = json.loads(r["body"])
        if (b.get("seconds") or 0) < MIN_STUDY:
            continue
        lt = time.localtime(r["created"])
        slot = (lt.tm_hour * 60 + lt.tm_min) // 30 * 30
        slots[(lt.tm_wday >= 5, slot)].add(time.strftime("%Y-%m-%d", lt))
    out = []
    for (weekend, slot), days in sorted(slots.items()):
        if len(days) < MIN_DAYS or slot < 10:      # ponytail: no wrap past midnight
            continue
        kind = "假日" if weekend else "平日"
        start = slot - 10                            # remind 10 minutes before the slot
        name = f"{kind} {_clock(start)} 讀書時間快到了"
        out.append({
            "key": f"study:{int(weekend)}:{slot}", "title": name,
            "why": f"近 {DAYS} 天有 {len(days)} 天在{kind} {_clock(slot)}–{_clock(slot + 30)} 開始讀書",
            "rule": {"name": name, "flow": "remind", "cooldown": 43200,
                     "conds": (WEEKEND if weekend else WEEKDAY) +
                              [["hhmm", ">=", _hhmm(start)], ["hhmm", "<", _hhmm(start + 10)],
                               ["mode", "==", "idle"]]}})
    return out


def env_suggestions(now):
    out = []
    with st.database() as db:
        for metric, op, limit, flow, early, label in ENV:
            rows = db.execute("SELECT ts FROM weather_history WHERE metric = ? AND ts > ? AND value "
                              + op + " ?", (metric, now - DAYS * 86400, limit)).fetchall()
            hours = defaultdict(set)
            for r in rows:
                lt = time.localtime(r["ts"])
                hours[lt.tm_hour].add(time.strftime("%Y-%m-%d", lt))
            hours.pop(0, None)                       # half an hour earlier would wrap midnight
            best = max(hours.items(), key=lambda kv: (len(kv[1]), -kv[0]), default=None)
            if not best or len(best[1]) < MIN_DAYS:
                continue
            h, days = best
            start = h * 60 - 30
            name = f"{label}前先處理（約 {h:02d}:00）"
            out.append({
                "key": f"env:{metric}:{h}", "title": name,
                "why": f"近 {DAYS} 天有 {len(days)} 天在 {h:02d}:00–{h:02d}:59 {label}",
                "rule": {"name": name[:40], "flow": flow, "cooldown": 43200,
                         "conds": [["hhmm", ">=", _hhmm(start)], ["hhmm", "<", _hhmm(h * 60)], early]}})
    return out


def _dismissed():
    with st.database() as db:
        r = db.execute("SELECT v FROM kv WHERE k = 'habit_dismissed'").fetchone()
    return set(json.loads(r["v"])) if r else set()


def dismiss(key):
    keys = _dismissed() | {str(key)[:60]}
    with st.database() as db:
        db.execute("INSERT OR REPLACE INTO kv (k, v) VALUES ('habit_dismissed', ?)", (json.dumps(sorted(keys)),))


def suggestions(now=None):
    """[{"key", "title", "why", "rule"}] not dismissed and not already a rule."""
    import automation as au
    now = time.time() if now is None else now
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS weather_history (ts REAL, metric TEXT, value REAL)")
    have = {r["name"] for r in au.rules()}
    gone = _dismissed()
    return [s for s in study_suggestions(now) + env_suggestions(now)
            if s["key"] not in gone and s["rule"]["name"] not in have]


def adopt(key):
    """Add the suggested rule (validated like any Dashboard rule). Rule id or None."""
    import automation as au
    s = next((x for x in suggestions() if x["key"] == key), None)
    rule = s and au.clean_rule(s["rule"])
    return au.add_rule(rule) if rule else None
