"""InfoHub offline test: parsers with canned API replies (no network, no keys).
Run: py tests\\test_info.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import info
import assistant


class R:
    def __init__(self, j=None, content=b""):
        self._j, self.content = j, content

    def json(self):
        return self._j


calls = []


def fake_get(url, **kw):
    calls.append((url, kw.get("params", {})))
    if url.endswith("F-C0032-001"):
        p = lambda v: {"parameter": {"parameterName": v}}
        t = lambda v: [dict(startTime="2026-11-27 06:00:00", **p(v)), dict(startTime="2026-11-27 18:00:00", **p(v))]
        return R({"records": {"location": [{"locationName": "臺北市", "weatherElement": [
            {"elementName": "Wx", "time": t("多雲")}, {"elementName": "PoP", "time": t("20")},
            {"elementName": "MinT", "time": t("17")}, {"elementName": "MaxT", "time": t("24")}]}]}})
    if url.endswith("F-D0047-061"):         # 2024+ PascalCase, Chinese element names
        ev = lambda k, v: {"Time": [{"ElementValue": [{k: v}]}]}
        return R({"records": {"Locations": [{"Location": [{"LocationName": "大安區", "WeatherElement": [
            {"ElementName": "天氣現象", **ev("Weather", "晴")}, {"ElementName": "溫度", **ev("Temperature", "21")},
            {"ElementName": "3小時降雨機率", **ev("ProbabilityOfPrecipitation", "10")},
            {"ElementName": "體感溫度", **ev("ApparentTemperature", "22")}]}]}]}})
    if url.endswith("F-D0047-065"):         # older camelCase, code names
        return R({"records": {"locations": [{"location": [{"locationName": "前鎮區", "weatherElement": [
            {"elementName": "Wx", "time": [{"elementValue": [{"value": "陰"}]}]},
            {"elementName": "T", "time": [{"elementValue": [{"value": "25"}]}]},
            {"elementName": "PoP6h", "time": [{"elementValue": [{"value": "30"}]}]}]}]}]}})
    if "er-api" in url:
        return R({"result": "success", "time_last_update_unix": 1795651351, "rates": {"USD": 0.03, "JPY": 4.8}})
    if "rss" in url or "feedburner" in url:
        return R(content="<rss><channel><item><title>新聞一</title><link>https://a.tw/1</link></item>"
                         "<item><title>新聞二</title><link>https://a.tw/2</link></item></channel></rss>".encode())
    raise AssertionError(url)


def fake_tdx(path, **params):
    if path == "v3/Rail/TRA/Station":
        return {"Stations": [{"StationName": {"Zh_tw": "臺北"}, "StationID": "1000"},
                             {"StationName": {"Zh_tw": "新竹"}, "StationID": "1210"}]}
    if path == "v2/Rail/THSR/Station":
        return [{"StationName": {"Zh_tw": "台北"}, "StationID": "1000"}, {"StationName": {"Zh_tw": "左營"}, "StationID": "1070"}]
    if path.startswith("v3/Rail/TRA/DailyTrainTimetable/OD/1000/to/1210/"):
        mk = lambda no, dep, arr: {"TrainInfo": {"TrainNo": no, "TrainTypeName": {"Zh_tw": "自強(3000)"},
                                                 "TrainTypeCode": "11", "Direction": 1, "TripHeadSign": "往新左營",
                                                 "TripLine": 2, "BikeFlag": 1, "WheelChairFlag": 1},
                                   "StopTimes": [{"StationID": "1000", "DepartureTime": dep, "ArrivalTime": dep, "StopSequence": 1},
                                                 {"StationID": "1210", "DepartureTime": arr, "ArrivalTime": arr, "StopSequence": 5}]}
        return {"TrainTimetables": [mk("152", "19:10", "20:15"), mk("148", "17:00", "18:05"), mk("150", "18:20", "19:25")]}
    if path == "v3/Rail/TRA/ODFare/1000/to/1210":
        return {"ODFares": [{"TrainType": 11, "Direction": 1, "Fares": [{"TicketType": 1, "FareClass": 3, "Price": 127},
                                                                        {"TicketType": 1, "FareClass": 1, "Price": 253}]},
                            {"TrainType": 11, "Direction": 0, "Fares": [{"TicketType": 1, "FareClass": 1, "Price": 1932}]}]}
    if path == "v3/Rail/TRA/TrainLiveBoard":
        return {"TrainLiveBoards": [{"TrainNo": "150", "DelayTime": 4}, {"TrainNo": "152", "DelayTime": 0}]}
    if path.startswith("v2/Rail/THSR/DailyTimetable/OD/1000/to/1070/"):
        return [{"DailyTrainInfo": {"TrainNo": "0661", "EndingStationName": {"Zh_tw": "左營"}},
                 "OriginStopTime": {"DepartureTime": "18:31", "StopSequence": 1},
                 "DestinationStopTime": {"ArrivalTime": "20:05", "StopSequence": 3}}]
    if path == "v2/Rail/THSR/ODFare/1000/to/1070":
        return [{"Fares": [{"TicketType": 1, "FareClass": 1, "CabinClass": c, "Price": p}
                           for c, p in ((1, 1490), (2, 2440), (3, 1445))]}]
    if path == "v2/Rail/THSR/AvailableSeatStatusList/1000":
        return {"AvailableSeats": [{"TrainNo": "0661", "StopStations": [
            {"StationID": "1070", "StandardSeatStatus": "L", "BusinessSeatStatus": "O"}]}]}
    if path == "v2/Bus/EstimatedTimeOfArrival/City/Taipei/307":
        assert params["$filter"] == "RouteName/Zh_tw eq '307'"
        return [{"StopName": {"Zh_tw": "西門"}, "EstimateTime": 180, "Direction": 0, "StopSequence": 2},
                {"StopName": {"Zh_tw": "撫遠街"}, "StopStatus": 1, "Direction": 1, "StopSequence": 1}]
    raise AssertionError(path)


info.get, info.tdx = fake_get, fake_tdx
os.environ.update(CWA_API_KEY="k", TDX_CLIENT_ID="i", TDX_CLIENT_SECRET="s")

# places: 台/臺, with or without 市, district optional
assert info.split_place("台北市大安區") == ("臺北市", "大安區")
assert info.split_place("高雄 前鎮") == ("高雄市", "前鎮")
assert info.split_place("火星") == (None, "火星")

t = info.execute("weather", "台北市")[0]
assert "臺北市 36 小時" in t and "多雲，17–24°C，降雨 20%" in t, t
t = info.execute("weather", "臺北市大安區")[0]
assert t == "🌤️ 臺北市大安區：晴，21°C（體感 22°C），降雨機率 10%", t
t = info.execute("weather", "高雄 前鎮")[0]
assert "前鎮區：陰，25°C" in t and "30%" in t, t

t = info.execute("rate", "usd jpy")[0]
assert "1 USD ≈ 33.333 TWD" in t and "1 JPY ≈ 0.208 TWD" in t, t
t = info.execute("news", "finance")[0]
assert "1. 新聞一 https://a.tw/1" in t and "2. 新聞二" in t

t, _, table = info.execute("train", "台北 新竹 18:00")
lines = t.splitlines()
assert lines[1] == "18:20→19:25（1時05分・最快）・自強3000 150 往新左營・海線・經 3 站・$253・誤點 4 分・🚲♿", lines[1]
assert lines[2].startswith("19:10") and "準點" in lines[2] and "17:00" not in t, t
assert "railway.gov.tw" in t and table["rows"][0][:4] == ["18:20", "19:25", "1時05分", "自強3000 150"]
assert table["rows"][0][6] == "$253" and table["links"][0][1].startswith("https://www.railway")
t, _, table = info.execute("hsr", "臺北 左營 08:00")
assert "18:31→20:05（1時34分・最快）・高鐵 0661 往左營・經 1 站・$1490・標準 少量／商務 有位" in t, t
assert "全票：標準 $1490・商務 $2440・自由座 $1445" in t and "thsrc" in t and table["rows"][0][7] == "少量／有位"
assert "找不到車站" in info.execute("train", "臺北 火星")[0]

# dates: 明天 / 12/05 / 2026-12-05; another day starts at 00:00 unless a time is given
from datetime import datetime as _dt
now = _dt(2026, 12, 28, 15, 0)
assert info.parse_trip("臺北 新竹", now) == ["臺北", "新竹", "15:00", "2026-12-28"]
assert info.parse_trip("臺北 新竹 明天", now) == ["臺北", "新竹", "00:00", "2026-12-29"]
assert info.parse_trip("臺北 新竹 1/2 8:30", now) == ["臺北", "新竹", "08:30", "2027-01-02"]   # next year
assert info.parse_trip("臺北 新竹 2026-12-30 18:00", now)[3] == "2026-12-30"
assert info.parse_trip("臺北 新竹 2/30", now)[:2] == ["臺北", "新竹"]                        # not a date: ignored as a name
# another day: whole-day seat levels from the OD endpoint (THSR publishes levels, not counts)
from datetime import date, timedelta
tomorrow = (date.today() + timedelta(days=1)).isoformat()
seen = []
real_tdx = info.tdx


def tdx_tomorrow(path, **params):
    seen.append(path)
    if path == f"v2/Rail/THSR/AvailableSeatStatus/Train/OD/1000/to/1070/TrainDate/{tomorrow}":
        return {"AvailableSeats": [{"TrainNo": "0661", "StandardSeatStatus": "X", "BusinessSeatStatus": "L"}]}
    return real_tdx(path, **params)


info.tdx = tdx_tomorrow
t, _, table = info.execute("hsr", "臺北 左營 明天")
assert "標準 售完／商務 少量" in t and "（" + str(int(tomorrow[5:7])) + "/" + str(int(tomorrow[8:])) in t, t
assert f"v2/Rail/THSR/DailyTimetable/OD/1000/to/1070/{tomorrow}" in seen
assert not any("AvailableSeatStatusList" in p for p in seen)            # no "leaving soon" fallback for tomorrow
t = info.execute("train", "臺北 新竹 明天 18:00")[0]
assert "誤點" not in t and "準點" not in t and "臺鐵不公開剩餘座位" in t, t   # no live delays for another day
info.tdx = real_tdx
t = info.execute("bus", "台北市 307")[0]
assert "去程：西門 3 分" in t and "返程：撫遠街 尚未發車" in t, t
assert "官方" in info.execute("book", "hsr")[0] and "kktix.com" in info.execute("book", "kktix")[0]
assert all(u in info.execute("book", "")[0] for u in ("tixcraft.com", "ticket.ibon.com.tw", "opentix"))

# concerts: Ministry of Culture open data + KKTIX Atom, merged, filtered, soonest first
real_get = info.get
CULT = [{"title": "星光巡迴演唱會 ", "webSales": "https://ticket.com.tw/x", "showInfo": [
            {"time": "2099/05/08 19:30:00", "locationName": "台中中興大學惠蓀堂", "location": "台中市南區興大路145號",
             "price": "3600、800"},
            {"time": "2000/01/01 19:30:00", "locationName": "過去場", "location": "臺北市", "price": ""}]},
        {"title": "海邊音樂會", "sourceWebPromote": "https://culture.tw/y", "showInfo": [
            {"time": "2099/03/01 18:00:00", "locationName": "臺北小巨蛋", "location": "臺北市松山區南京東路四段2號", "price": ""}]}]
ATOM = ('''<feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>夏日搖滾 LIVE</title><link href="https://a.kktix.cc/events/1"/>
<content>時間：2099/04/02 19:00(+0800) ~ 2099/04/02 22:00(+0800)
地點：Legacy Taipei / 臺北市中正區八德路一段1號</content></entry>
<entry><title>周邊商品販售頁面</title><link href="https://a.kktix.cc/events/2"/>
<content>時間：2099/01/01 12:00(+0800) ~ 2099/12/31 23:59(+0800)
地點：</content></entry></feed>''').encode()


def concert_get(url, **kw):
    calls.append((url, kw.get("params", {})))
    if "culture.tw" in url:
        return R(CULT if kw["params"]["category"] == 17 else [])
    if "kktix" in url:
        return R(content=ATOM)
    raise AssertionError(url)


info.get = concert_get
info._cache.clear()
t, _, table = info.execute("concert", "")
assert [r[1] for r in table["rows"]] == ["海邊音樂會", "夏日搖滾 LIVE", "星光巡迴演唱會"], table["rows"]
assert table["rows"][2] == ["2099-05-08 19:30", "星光巡迴演唱會", "台中中興大學惠蓀堂", "3600、800", "文化部"]
assert table["rows"][1][2] == "Legacy Taipei" and "周邊" not in t and "過去場" not in t
assert table["urls"][0] == "https://culture.tw/y" and any("kktix" in u for _, u in table["links"])
t, _, table = info.execute("concert", "台中")
assert [r[1] for r in table["rows"]] == ["星光巡迴演唱會"], table["rows"]
t, _, table = info.execute("concert", "搖滾 臺北市")
assert [r[1] for r in table["rows"]] == ["夏日搖滾 LIVE"], table["rows"]
assert "找不到「不存在的團」" in info.execute("concert", "不存在的團")[0]
info.get = lambda *a, **k: (_ for _ in ()).throw(TimeoutError())
info._cache.clear()
assert "文化部、KKTIX 讀取失敗" in info.execute("concert", "")[0]
info.get = real_get
assert assistant.validate({"intent": "info", "action": "concert", "value": "五月天 臺北市"})

# no keys: clear messages, never a crash
os.environ.pop("TDX_CLIENT_ID")
info.KEY_FILES = {k: "no-such-key-file.txt" for k in info.KEY_FILES}   # ignore real key files
assert "TDX_CLIENT_ID" in info.execute("bus", "台北市 307")[0]
info.get = lambda *a, **k: (_ for _ in ()).throw(TimeoutError())
assert info.execute("news", "")[0] == "資訊查詢失敗（news）：TimeoutError"

# Dashboard / LLM whitelist
assert assistant.validate({"intent": "info", "action": "weather", "value": "臺北市大安區"})
assert assistant.validate({"intent": "info", "action": "train", "value": "臺北 新竹 18:00"})
assert assistant.validate({"intent": "info", "action": "weather", "value": "<img src=x>"}) is None
assert assistant.validate({"intent": "info", "action": "shell", "value": ""}) is None
# values computed by IoTtalk Join 30 / 31 arriving at WeatherReceiver
import json
import tempfile
import smart_timer as st
tmp = Path(tempfile.mkdtemp())
st.DB = tmp / "t.db"
st.init_db()
info.DERIVED = tmp / "outdoor_state.json"
os.environ["SMARTLIFE_CHANNEL_ID"] = "123"
info.receive_derived("rainprob_314833008", "20")
info.receive_derived("tempdiff_314833008", "5.6")
d = json.loads(info.DERIVED.read_text("utf-8"))
assert d["rain"]["value"] == 20 and d["rain"]["alert"] is False and d["temp_diff"]["value"] == 5.6
info.receive_derived("rainalert_314833008", "75")
info.receive_derived("rainalert_314833008", "80")          # within 3 h: no second notice
with st.database() as db:
    notes = [json.loads(r["body"]) for r in db.execute("SELECT body FROM timer_events WHERE source = 'info'")]
assert len(notes) == 1 and "降雨機率 75%" in notes[0]["text"] and notes[0]["channel"] == "123", notes
d = json.loads(info.DERIVED.read_text("utf-8"))
assert d["rain"]["alert"] is True and d["rain"]["value"] == 80
info.receive_derived("tempdiff_314833008", "nan")           # ignored
assert json.loads(info.DERIVED.read_text("utf-8"))["temp_diff"]["value"] == 5.6
# games: pull planner (pure) and official video feed (stubbed)
assert info.parse_game("鳴潮 10 1600 大保底") == ("wuwa", [10, 1600], True)
assert info.parse_game("星鐵 小保底 70")[0] == "hsr" and info.parse_game("星鐵 小保底 70")[2] is False
text, _, table = info.game("星鐵 0 0 0")
assert "可抽 0 抽" in text and table["rows"][-1][:2] == ["100%（最差）", "180"]
text, _, table = info.game("星鐵 70 12000 5 大保底")
assert "可抽 80 抽" in text and "100%" in text and table["rows"][-1][3] == "夠了"
info.youtube_feed = lambda ch: [{"title": "PV", "when": "2026-11-27", "url": "https://www.youtube.com/watch?v=x"}]
info._cache.clear()
text, _, table = info.game("鳴潮")
assert "鳴潮" in text and table["urls"] == ["https://www.youtube.com/watch?v=x"]
info.youtube_feed = lambda ch: [
    {"title": "Resonator Preview | A (Excerpt 1)", "when": "2026-11-22", "url": "https://www.youtube.com/watch?v=e"},
    {"title": "Resonator Preview | A", "when": "2026-11-21", "url": "https://www.youtube.com/watch?v=a"},
    {"title": "Music Vol.4", "when": "2026-11-20", "url": "https://www.youtube.com/watch?v=m"}]
info._cache.clear()
assert [x["url"][-1] for x in info.banner_videos("wuwa")] == ["a"]       # full trailer, not the excerpt
text, _, table = info.game("鳴潮 10 1600")
assert "最新角色／版本影片" in text and table["links"][-1][1].endswith("=a")
assert info.game("鳴潮")[2]["rows"][2][2] == ""
print("PASS test_info")
