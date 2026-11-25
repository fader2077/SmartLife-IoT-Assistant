"""Offline calendar (.ics) test: temp DB, synthetic feed file.
Run: py tests\\test_calendar.py
"""
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import calendar_ics as cal

ICS = """BEGIN:VCALENDAR\r
BEGIN:VEVENT\r
UID:a\r
DTSTART;TZID=Asia/Taipei:20261126T090000\r
SUMMARY:物聯網\\, 期末 Demo 討論會議很長的標題被摺\r
 疊成兩行\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:b\r
DTSTART:20261126T020000Z\r
SUMMARY:UTC 會議\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:c\r
DTSTART;VALUE=DATE:20261127\r
SUMMARY:整天活動\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:d\r
DTSTART;TZID=Asia/Taipei:20261119T200000\r
RRULE:FREQ=WEEKLY;BYDAY=TH\r
EXDATE;TZID=Asia/Taipei:20261203T200000\r
SUMMARY:每週讀書會\r
END:VEVENT\r
END:VCALENDAR\r
"""
evs = cal.parse(ICS)
assert [e["uid"] for e in evs] == ["a", "b", "c", "d"]
assert evs[0]["summary"] == "物聯網, 期末 Demo 討論會議很長的標題被摺疊成兩行"
assert evs[1]["start"].hour == 2 and evs[1]["start"].tzinfo is not None
assert evs[2]["all_day"]

T = cal.LOCAL
day0 = datetime(2026, 11, 26, tzinfo=T)
occ = cal.occurrences(evs, day0, datetime(2026, 12, 5, tzinfo=T))
got = [(o[0].astimezone(T).strftime("%m/%d %H:%M"), o[2]) for o in occ]
assert got == [("11/26 09:00", "a"), ("11/26 10:00", "b"), ("11/26 20:00", "d"),
               ("11/27 00:00", "c")], got           # 12/03 removed by EXDATE

# reminders: inside the 10-minute window only, once, all-day never
t = datetime(2026, 11, 26, 8, 52, tzinfo=T).timestamp()
d = cal.due(evs, t, set())
assert [k.split("@")[0] for k, _ in d] == ["a"] and "📅 8 分鐘後：物聯網" in d[0][1], d
assert "（09:00）" in d[0][1]
assert cal.due(evs, t, {d[0][0]}) == []
assert cal.due(evs, datetime(2026, 11, 26, 8, 40, tzinfo=T).timestamp(), set()) == []

# feed from a file via CALENDAR_ICS, persisted "sent" keys
f = tmp / "cal.ics"
f.write_text(ICS, encoding="utf-8")
os.environ["CALENDAR_ICS"] = str(f)
assert len(cal.load(force=True)) == 4
assert len(cal.reminders(t)) == 1 and cal.reminders(t) == []
a = cal.agenda(cal.load(), datetime(2026, 11, 26, 9, 30, tzinfo=T).timestamp())
assert "今天 10:00 UTC 會議" in a and "今天 20:00 每週讀書會" in a and "明天 整天 整天活動" in a
assert "09:00" not in a                                  # already past
items = cal.agenda_items(cal.load(), datetime(2026, 11, 26, 9, 30, tzinfo=T).timestamp())
assert items == [["今天", "10:00", "UTC 會議"], ["今天", "20:00", "每週讀書會"],
                 ["明天", "整天", "整天活動"]], items
tmr = cal.agenda_items(cal.load(), datetime(2026, 11, 26, 9, 30, tzinfo=T).timestamp(), first_day=1)
assert tmr == [["明天", "整天", "整天活動"]], tmr
os.environ["CALENDAR_ICS"] = str(tmp / "missing.ics")
cal.load(force=True)
assert "讀取失敗" in cal.agenda(cal.load()) and "missing" not in cal.agenda(cal.load())
del os.environ["CALENDAR_ICS"]
assert "尚未設定行事曆" in cal.agenda([])
assert cal.reminders() == []

print("test_calendar: PASS")
