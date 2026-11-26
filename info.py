"""InfoHub: Taiwan daily-life information as an IoTtalk device.

  Discord /info or Dashboard -> smart_timer.submit(target="info")
      -> TimerBridge IDF TimerCommand-I -> IoTtalk Join
      -> InfoHub ODF InfoRequest-O -> receive_command()
  InfoHub IDF InfoResult-I -> IoTtalk Join -> TimerBridge ODF TimerNotify-O
      -> Bot -> Discord / Dashboard

Actions (value in brackets):
  weather  [縣市 or 縣市區]   CWA forecast; township 3-day when a district is
                               given. No CWA key -> Open-Meteo for the county.
  quake    []                  latest felt earthquake (CWA)
  rate     [USD | USD,JPY]     exchange rates vs TWD (open.er-api.com, daily
                               mid rates) + Bank of Taiwan board link
  news     [top|politics|finance|world|tech]   5 headlines with links
  train    [起站 迄站 [HH:MM]]  TRA timetable today (TDX)
  hsr      [起站 迄站 [HH:MM]]  THSR timetable today (TDX)
  bus      [縣市 路線]          bus arrival estimates (TDX)
  book     [tra|hsr]           official booking page (no automated booking:
                               CAPTCHA, ID and payment, and the sites forbid bots)

Keys (free, the user's own, in .env, never logged): CWA_API_KEY,
TDX_CLIENT_ID, TDX_CLIENT_SECRET. Read-only public data; nothing is bought.
"""
import os
import re
import time
from datetime import datetime
from xml.etree import ElementTree

import smart_timer as st

ACTIONS = {"weather", "quake", "rate", "news", "train", "hsr", "bus", "book"}
UA = {"User-Agent": "SmartLife-InfoHub/1.0"}
CWA = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/"
TDX = "https://tdx.transportdata.tw/api/basic/"

# county -> (CWA township 3-day dataset, TDX bus city, county seat lat/lon)
COUNTIES = {
    "宜蘭縣": ("F-D0047-001", "YilanCounty", 24.75, 121.75),
    "桃園市": ("F-D0047-005", "Taoyuan", 24.99, 121.30),
    "新竹縣": ("F-D0047-009", "HsinchuCounty", 24.83, 121.01),
    "苗栗縣": ("F-D0047-013", "MiaoliCounty", 24.56, 120.82),
    "彰化縣": ("F-D0047-017", "ChanghuaCounty", 24.08, 120.54),
    "南投縣": ("F-D0047-021", "NantouCounty", 23.91, 120.68),
    "雲林縣": ("F-D0047-025", "YunlinCounty", 23.71, 120.43),
    "嘉義縣": ("F-D0047-029", "ChiayiCounty", 23.46, 120.25),
    "屏東縣": ("F-D0047-033", "PingtungCounty", 22.67, 120.49),
    "臺東縣": ("F-D0047-037", "TaitungCounty", 22.76, 121.14),
    "花蓮縣": ("F-D0047-041", "HualienCounty", 23.99, 121.60),
    "澎湖縣": ("F-D0047-045", "PenghuCounty", 23.57, 119.58),
    "基隆市": ("F-D0047-049", "Keelung", 25.13, 121.74),
    "新竹市": ("F-D0047-053", "Hsinchu", 24.80, 120.97),
    "嘉義市": ("F-D0047-057", "Chiayi", 23.48, 120.45),
    "臺北市": ("F-D0047-061", "Taipei", 25.04, 121.56),
    "高雄市": ("F-D0047-065", "Kaohsiung", 22.63, 120.30),
    "新北市": ("F-D0047-069", "NewTaipei", 25.01, 121.47),
    "臺中市": ("F-D0047-073", "Taichung", 24.15, 120.67),
    "臺南市": ("F-D0047-077", "Tainan", 22.99, 120.21),
    "連江縣": ("F-D0047-081", "LienchiangCounty", 26.16, 119.95),
    "金門縣": ("F-D0047-085", "KinmenCounty", 24.43, 118.32),
}
NEWS = {"top": "https://news.google.com/rss?hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
        "politics": "https://feeds.feedburner.com/rsscna/politics",
        "finance": "https://feeds.feedburner.com/rsscna/finance",
        "world": "https://feeds.feedburner.com/rsscna/intworld",
        "tech": "https://feeds.feedburner.com/rsscna/technology"}
BOOK = {"tra": "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip121/query",
        "hsr": "https://irs.thsrc.com.tw/IMINT/"}


def get(url, **kw):
    import requests
    r = requests.get(url, headers=kw.pop("headers", UA), timeout=12, **kw)
    r.raise_for_status()
    return r


def tw(s):
    """台 -> 臺 (official spelling in CWA / TDX names), trimmed."""
    return str(s or "").strip().replace("台", "臺")


def split_place(value):
    """'台北市大安區' / '臺北市 大安區' / '大安' -> (county, district or '')."""
    v = tw(value).replace(" ", "")
    for c in COUNTIES:
        if v.startswith(c) or v.startswith(c[:2]):
            rest = v[len(c):] if v.startswith(c) else v[2:]
            return c, rest
    return None, v


def lower_keys(o):
    """CWA has shipped both camelCase and PascalCase JSON; compare lower-case."""
    if isinstance(o, dict):
        return {k.lower(): lower_keys(v) for k, v in o.items()}
    if isinstance(o, list):
        return [lower_keys(x) for x in o]
    return o


# ---------- weather ----------

def cwa_key():
    return os.getenv("CWA_API_KEY", "")


def weather(value):
    county, district = split_place(value or os.getenv("INFO_HOME", "臺北市"))
    if not county:
        return f"找不到縣市「{value}」。例：/info weather 臺北市大安區", None
    if not cwa_key():
        return open_meteo(county) + "（未設定 CWA_API_KEY，暫用 Open-Meteo）", None
    if district:
        return township(county, district), None
    return county_36h(county), None


def county_36h(county):
    d = lower_keys(get(CWA + "F-C0032-001", params={
        "Authorization": cwa_key(), "locationName": county}).json())
    loc = d["records"]["location"][0]
    el = {e["elementname"]: e["time"] for e in loc["weatherelement"]}
    parts = []
    for i in range(min(2, len(el.get("Wx", [])))):
        t = el["Wx"][i]
        when = t["starttime"][5:16].replace("-", "/")
        p = lambda k: el[k][i]["parameter"]["parametername"]
        parts.append(f"{when} 起 {p('Wx')}，{p('MinT')}–{p('MaxT')}°C，降雨 {p('PoP')}%")
    return f"🌤️ {county} 36 小時：" + "；".join(parts)


def township(county, district):
    ds = COUNTIES[county][0]
    # whole county (~30 townships), then match: "前鎮" -> 前鎮區, "竹北" -> 竹北市
    d = lower_keys(get(CWA + ds, params={"Authorization": cwa_key()}).json())
    recs = d["records"]
    groups = recs.get("locations") or recs.get("location") or []
    locs = groups[0].get("location", []) if groups else []
    loc = next((x for x in locs if x.get("locationname") == district), None) or \
        next((x for x in locs if str(x.get("locationname", "")).startswith(district)), None)
    if not loc:
        return f"{county}沒有「{district}」。"
    district = loc["locationname"]
    el = {e["elementname"]: e["time"] for e in loc["weatherelement"]}

    def first(*names):
        for n in names:
            if el.get(n):
                t = el[n][0]
                vals = t.get("elementvalue") or []
                if isinstance(vals, list) and vals:
                    return next(iter(vals[0].values()))
                return t.get("value")
        return "--"
    wx = first("天氣現象", "Wx")
    temp = first("溫度", "T")
    pop = first("3小時降雨機率", "PoP6h", "12小時降雨機率", "PoP12h")
    feel = first("體感溫度", "AT")
    return f"🌤️ {county}{district}：{wx}，{temp}°C（體感 {feel}°C），降雨機率 {pop}%"


def open_meteo(county):
    _, _, lat, lon = COUNTIES[county]
    d = get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon, "timezone": "Asia/Taipei", "forecast_days": 1,
        "current": "temperature_2m,apparent_temperature",
        "daily": "temperature_2m_min,temperature_2m_max,precipitation_probability_max"}).json()
    c, dl = d["current"], d["daily"]
    return (f"🌤️ {county}：現在 {c['temperature_2m']}°C（體感 {c['apparent_temperature']}°C），"
            f"今天 {dl['temperature_2m_min'][0]}–{dl['temperature_2m_max'][0]}°C，"
            f"降雨機率 {dl['precipitation_probability_max'][0]}%")


def quake(_value=None):
    if not cwa_key():
        return "地震資訊需要 CWA_API_KEY（.env）。", None
    d = lower_keys(get(CWA + "E-A0015-001", params={"Authorization": cwa_key(), "limit": 1}).json())
    q = d["records"]["earthquake"][0]
    info = q["earthquakeinfo"]
    mag = info["earthquakemagnitude"]["magnitudevalue"]
    where = info["epicenter"]["location"]
    return (f"🌏 {info['origintime'][5:16]} 規模 {mag}，深度 {info['focaldepth']} 公里，"
            f"{where}。{q.get('reportcontent', '')}"), None


# ---------- money / news ----------

def rate(value):
    codes = [c for c in re.split(r"[,\s，、]+", str(value or "USD,JPY,EUR,CNY").upper()) if c][:6]
    d = get("https://open.er-api.com/v6/latest/TWD").json()
    if d.get("result") != "success":
        return "匯率服務暫時無法使用。", None
    out = []
    for c in codes:
        r = d["rates"].get(c)
        out.append(f"1 {c} ≈ {1 / r:,.3f} TWD" if r else f"{c} 不支援")
    day = datetime.fromtimestamp(d["time_last_update_unix"]).strftime("%m/%d")
    return ("💱 " + "；".join(out) + f"（{day} 中間價，Rates By Exchange Rate API；"
            "臨櫃買賣價看臺銀牌告 https://rate.bot.com.tw/xrt）"), None


def news(value):
    kind = str(value or "top").lower()
    url = NEWS.get(kind, NEWS["top"])
    root = ElementTree.fromstring(get(url).content)
    items = root.findall(".//item")[:5]
    if not items:
        return "目前抓不到新聞。", None
    lines = [f"{i}. {(it.findtext('title') or '').strip()} {(it.findtext('link') or '').strip()}"
             for i, it in enumerate(items, 1)]
    return "📰 近日重點新聞：\n" + "\n".join(lines), None


# ---------- transport (TDX) ----------

_tok = {"v": "", "exp": 0.0}
_stations = {}


def tdx_ready():
    return bool(os.getenv("TDX_CLIENT_ID") and os.getenv("TDX_CLIENT_SECRET"))


def tdx(path, **params):
    import requests
    if time.time() > _tok["exp"]:
        r = requests.post("https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token",
                          data={"grant_type": "client_credentials",
                                "client_id": os.getenv("TDX_CLIENT_ID"),
                                "client_secret": os.getenv("TDX_CLIENT_SECRET")}, timeout=12)
        r.raise_for_status()
        j = r.json()
        _tok.update(v=j["access_token"], exp=time.time() + j.get("expires_in", 3600) - 60)
    return get(TDX + path, params={"$format": "JSON", **params},
               headers={**UA, "Authorization": "Bearer " + _tok["v"]}).json()


def station_id(kind, name):
    """TRA / THSR station name -> id (station list cached per process)."""
    if kind not in _stations:
        if kind == "tra":
            rows = tdx("v3/Rail/TRA/Station")["Stations"]
        else:
            rows = tdx("v2/Rail/THSR/Station")
        _stations[kind] = {tw(r["StationName"]["Zh_tw"]): r["StationID"] for r in rows}
    n = tw(name).removesuffix("站")
    return _stations[kind].get(n) or next((v for k, v in _stations[kind].items() if k.startswith(n)), None)


def parse_trip(value):
    """'臺北 新竹 18:00' -> ('臺北', '新竹', '18:00')"""
    parts = re.split(r"[\s,，→>-]+", str(value or "").strip())
    after = next((p for p in parts if re.fullmatch(r"\d{1,2}:\d{2}", p)), None)
    names = [p for p in parts if p and p != after]
    return (names + [None, None])[:2] + [after or datetime.now().strftime("%H:%M")]


def train(value, kind="tra"):
    if not tdx_ready():
        return "時刻表需要 TDX_CLIENT_ID／TDX_CLIENT_SECRET（.env）。", None
    a, b, after = parse_trip(value)
    if not (a and b):
        return "用法：起站 迄站 [HH:MM]，例：臺北 新竹 18:00", None
    o, d = station_id(kind, a), station_id(kind, b)
    if not (o and d):
        return f"找不到車站：{a if not o else b}", None
    day = datetime.now().strftime("%Y-%m-%d")
    rows = []
    if kind == "tra":
        for t in tdx(f"v3/Rail/TRA/DailyTrainTimetable/OD/{o}/to/{d}/{day}")["TrainTimetables"]:
            st0 = next(s for s in t["StopTimes"] if s["StationID"] == o)
            st1 = next(s for s in t["StopTimes"] if s["StationID"] == d)
            rows.append((st0["DepartureTime"], st1["ArrivalTime"],
                         t["TrainInfo"]["TrainTypeName"]["Zh_tw"].split("(")[0], t["TrainInfo"]["TrainNo"]))
        label, link = "🚆 臺鐵", BOOK["tra"]
    else:
        for t in tdx(f"v2/Rail/THSR/DailyTimetable/OD/{o}/to/{d}/{day}"):
            rows.append((t["OriginStopTime"]["DepartureTime"], t["DestinationStopTime"]["ArrivalTime"],
                         "高鐵", t["DailyTrainInfo"]["TrainNo"]))
        label, link = "🚄 高鐵", BOOK["hsr"]
    rows = sorted(r for r in rows if r[0] >= after)[:6]
    if not rows:
        return f"{label} {a}→{b} 今天 {after} 之後沒有班次。", None
    lines = [f"{dep}→{arr} {typ} {no}" for dep, arr, typ, no in rows]
    return f"{label} {a}→{b}（{after} 後）：\n" + "\n".join(lines) + f"\n訂票（官方）：{link}", None


def bus(value):
    if not tdx_ready():
        return "公車需要 TDX_CLIENT_ID／TDX_CLIENT_SECRET（.env）。", None
    parts = str(value or "").split()
    if len(parts) < 2:
        return "用法：縣市 路線，例：臺北市 307", None
    county, _ = split_place(parts[0])
    if not county:
        return f"找不到縣市「{parts[0]}」。", None
    route = parts[1]
    city = COUNTIES[county][1]
    rows = tdx(f"v2/Bus/EstimatedTimeOfArrival/City/{city}/{route}",
               **{"$filter": f"RouteName/Zh_tw eq '{route.replace(chr(39), '')}'", "$top": 300})
    if not rows:
        return f"{county} 沒有路線 {route} 的即時資料。", None
    status = {1: "尚未發車", 2: "交管不停", 3: "末班已過", 4: "今日停駛"}
    out = {0: [], 1: []}
    for r in sorted(rows, key=lambda r: r.get("StopSequence", 0)):
        sec = r.get("EstimateTime")
        when = f"{sec // 60} 分" if sec is not None else status.get(r.get("StopStatus"), "--")
        out.setdefault(r.get("Direction", 0), []).append(f"{r['StopName']['Zh_tw']} {when}")
    soon = [f"{'去程' if k == 0 else '返程'}：" + "、".join(v[:6]) for k, v in out.items() if v]
    return f"🚌 {county} {route} 預估到站：\n" + "\n".join(soon), None


def book(value):
    k = "hsr" if str(value or "").lower() in ("hsr", "高鐵", "thsr") else "tra"
    name = "高鐵" if k == "hsr" else "臺鐵"
    return (f"🎫 {name}訂票請用官方網站（需身分證字號、驗證碼與付款，系統不代訂）：{BOOK[k]}"), None


def execute(action, value, channel=""):
    try:
        if action == "weather":
            return weather(value)
        if action == "quake":
            return quake(value)
        if action == "rate":
            return rate(value)
        if action == "news":
            return news(value)
        if action in ("train", "hsr"):
            return train(value, "tra" if action == "train" else "hsr")
        if action == "bus":
            return bus(value)
        if action == "book":
            return book(value)
    except Exception as e:                    # network / API change: say so, never crash the DA
        return f"資訊查詢失敗（{action}）：{type(e).__name__}", None
    return f"不支援的資訊指令：{action}", None


def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "info")
        if not cmd:
            return
    text, light = execute(cmd["action"], cmd.get("value"), cmd.get("channel", ""))
    with st.database() as db:
        st.emit(db, cmd["id"], text, light=light, ack=True, source="info")
    print("[Info Command]", cmd["action"], "->", text[:80], flush=True)


# ---------- Discord (one command: the bot is at Discord's 100-command limit) ----------

def register_info(bot):
    import asyncio
    from typing import Literal
    import discord

    @bot.tree.command(name="info", description="生活資訊：天氣、地震、匯率、新聞、臺鐵、高鐵、公車、訂票連結")
    @discord.app_commands.describe(
        kind="查什麼",
        query="天氣：臺北市大安區｜匯率：USD,JPY｜新聞：top/finance/world/tech｜"
              "臺鐵/高鐵：臺北 新竹 18:00｜公車：臺北市 307｜訂票：tra/hsr")
    async def info_cmd(i: discord.Interaction,
                       kind: Literal["weather", "quake", "rate", "news", "train", "hsr", "bus", "book"],
                       query: str = ""):
        await asyncio.to_thread(st.submit, kind, i.channel_id, target="info", value=query[:60])
        await i.response.send_message("已送出命令至 IoTtalk，等待 InfoHub 回應…", ephemeral=True)
