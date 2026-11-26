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
        mk = lambda no, dep, arr: {"TrainInfo": {"TrainNo": no, "TrainTypeName": {"Zh_tw": "自強(3000)"}},
                                   "StopTimes": [{"StationID": "1000", "DepartureTime": dep, "ArrivalTime": dep},
                                                 {"StationID": "1210", "DepartureTime": arr, "ArrivalTime": arr}]}
        return {"TrainTimetables": [mk("152", "19:10", "20:15"), mk("148", "17:00", "18:05"), mk("150", "18:20", "19:25")]}
    if path.startswith("v2/Rail/THSR/DailyTimetable/OD/1000/to/1070/"):
        return [{"DailyTrainInfo": {"TrainNo": "0661"}, "OriginStopTime": {"DepartureTime": "18:31"},
                 "DestinationStopTime": {"ArrivalTime": "20:05"}}]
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

t = info.execute("train", "台北 新竹 18:00")[0]
lines = t.splitlines()
assert lines[1] == "18:20→19:25 自強 150" and lines[2].startswith("19:10") and "17:00" not in t, t
assert "railway.gov.tw" in t
t = info.execute("hsr", "臺北 左營 08:00")[0]
assert "18:31→20:05 高鐵 0661" in t and "thsrc" in t, t
assert "找不到車站" in info.execute("train", "臺北 火星")[0]
t = info.execute("bus", "台北市 307")[0]
assert "去程：西門 3 分" in t and "返程：撫遠街 尚未發車" in t, t
assert "官方" in info.execute("book", "hsr")[0]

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
print("PASS test_info")
