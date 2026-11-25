"""Calendar reminders from iCalendar (.ics) feeds, sent by PCAgent via IoTtalk.

CALENDAR_ICS in .env: one or more (";"-separated) local .ics paths or URLs,
e.g. Google Calendar "secret address in iCal format". The URL is a secret
(anyone with it can read the calendar): .env only, never printed or logged.

Minimal RFC 5545 reader: VEVENT DTSTART (UTC "Z", TZID=..., floating local,
all-day VALUE=DATE), SUMMARY, UID, RRULE (expanded with dateutil), EXDATE.
All-day events are listed by /calendar but not reminded.
"""

import os
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from dateutil.rrule import rrulestr

import smart_timer as st

LEAD = int(os.getenv("CALENDAR_LEAD", 600))       # remind this many s before
REFRESH = 900
LOCAL = ZoneInfo(os.getenv("TZ_NAME", "Asia/Taipei"))


def unfold(text):
    out = []
    for line in text.replace("\r\n", "\n").split("\n"):
        if line[:1] in (" ", "\t") and out:
            out[-1] += line[1:]
        elif line:
            out.append(line)
    return out


def parse_dt(params, value):
    """-> (aware datetime, all_day)."""
    if "VALUE=DATE" in params or (len(value) == 8 and value.isdigit()):
        d = datetime.strptime(value[:8], "%Y%m%d")
        return d.replace(tzinfo=LOCAL), True
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(
            tzinfo=timezone.utc), False
    tz = LOCAL
    for p in params.split(";"):
        if p.startswith("TZID="):
            try:
                tz = ZoneInfo(p[5:].strip('"'))
            except Exception:
                tz = LOCAL
    return datetime.strptime(value[:15], "%Y%m%dT%H%M%S").replace(tzinfo=tz), False


def parse(text):
    """-> [{"uid", "summary", "start", "all_day", "rrule", "exdates"}]"""
    events, ev = [], None
    for line in unfold(text):
        if line == "BEGIN:VEVENT":
            ev = {"uid": "", "summary": "（無標題）", "start": None,
                  "all_day": False, "rrule": None, "exdates": set()}
            continue
        if line == "END:VEVENT":
            if ev and ev["start"]:
                events.append(ev)
            ev = None
            continue
        if ev is None or ":" not in line:
            continue
        head, value = line.split(":", 1)
        name, _, params = head.partition(";")
        if name == "DTSTART":
            ev["start"], ev["all_day"] = parse_dt(params, value)
        elif name == "SUMMARY":
            ev["summary"] = value.replace("\\,", ",").replace("\\n", " ")[:80]
        elif name == "UID":
            ev["uid"] = value
        elif name == "RRULE":
            ev["rrule"] = value
        elif name == "EXDATE":
            for v in value.split(","):
                ev["exdates"].add(parse_dt(params, v)[0])
    return events


def occurrences(events, start, end):
    """[(when, summary, uid, all_day)] with start <= when < end, sorted."""
    out = []
    for ev in events:
        s = ev["start"]
        if ev["rrule"]:
            try:
                rule = rrulestr(ev["rrule"], dtstart=s)
                times = rule.between(start - timedelta(days=1), end, inc=True)
            except (ValueError, TypeError):
                times = [s]
        else:
            times = [s]
        for t in times:
            if start <= t < end and t not in ev["exdates"]:
                out.append((t, ev["summary"], ev["uid"], ev["all_day"]))
    return sorted(out, key=lambda x: x[0])


_cache = {"t": 0.0, "events": []}


def load(force=False):
    """Fetch all CALENDAR_ICS sources (cached REFRESH s). Errors are shown
    without the URL."""
    if not force and time.time() - _cache["t"] < REFRESH:
        return _cache["events"]
    events, errors = [], []
    for k, src in enumerate(s for s in os.getenv("CALENDAR_ICS", "").split(";")
                            if s.strip()):
        src = src.strip()
        try:
            if src.startswith(("http://", "https://")):
                import requests
                r = requests.get(src, timeout=10)
                r.raise_for_status()
                text = r.text
            else:
                with open(src, encoding="utf-8") as f:
                    text = f.read()
            events += parse(text)
        except Exception as e:
            errors.append(f"第 {k + 1} 個行事曆讀取失敗（{type(e).__name__}）")
    _cache.update(t=time.time(), events=events, errors=errors)
    return events


def due(events, now, sent):
    """Occurrences entering the LEAD window; sent = set of keys already done.
    -> [(key, text)]"""
    out = []
    nowdt = datetime.fromtimestamp(now, LOCAL)
    for when, summary, uid, all_day in occurrences(
            events, nowdt, nowdt + timedelta(seconds=LEAD)):
        key = f"{uid}@{when.isoformat()}"
        if all_day or key in sent:
            continue
        mins = max(0, round((when - nowdt).total_seconds() / 60))
        out.append((key, f"📅 {mins} 分鐘後：{summary}"
                         f"（{when.astimezone(LOCAL):%H:%M}）"))
    return out


def sent_keys():
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS cal_sent (k TEXT PRIMARY KEY, ts REAL)")
        db.execute("DELETE FROM cal_sent WHERE ts < ?", (time.time() - 7 * 86400,))
        return {r["k"] for r in db.execute("SELECT k FROM cal_sent")}


def mark(key):
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS cal_sent (k TEXT PRIMARY KEY, ts REAL)")
        db.execute("INSERT OR REPLACE INTO cal_sent VALUES (?, ?)", (key, time.time()))


def reminders(now=None):
    """Due reminder texts, each returned once (persisted across restarts)."""
    if not os.getenv("CALENDAR_ICS"):
        return []
    out = []
    for key, text in due(load(), now or time.time(), sent_keys()):
        mark(key)
        out.append(text)
    return out


def agenda_items(events, now=None, days=2, limit=8, first_day=0):
    """[["今天"/"明天", "HH:MM"/"整天", summary]] upcoming, sorted."""
    nowdt = datetime.fromtimestamp(now or time.time(), LOCAL)
    midnight = nowdt.replace(hour=0, minute=0, second=0, microsecond=0)
    start = midnight + timedelta(days=first_day)
    items = occurrences(events, start, midnight + timedelta(days=days))
    out = []
    for when, summary, _, all_day in items:
        if not all_day and when < nowdt:
            continue
        w = when.astimezone(LOCAL)
        day = "今天" if w.date() == nowdt.date() else "明天"
        out.append([day, "整天" if all_day else f"{w:%H:%M}", summary])
    return out[:limit]


def agenda(events, now=None, days=2, limit=8):
    items = agenda_items(events, now, days, limit)
    if not os.getenv("CALENDAR_ICS"):
        return "📅 尚未設定行事曆：在 .env 加 CALENDAR_ICS=（.ics 檔路徑或 Google 日曆私密 iCal 網址）。"
    errs = _cache.get("errors") or []
    if not items:
        return "📅 今明兩天沒有行程。" + ("；".join(errs) and "（" + "；".join(errs) + "）")
    lines = ["📅 今明兩天行程："] + [f"・{d} {t} {s}" for d, t, s in items]
    return "\n".join(lines + errs)
