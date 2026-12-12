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
  train    [起站 迄站 [HH:MM]]  TRA timetable today (TDX): duration, train
                               type and heading, mountain / coast line, stops,
                               adult fare, live delay, bike / wheelchair / dining
  hsr      [起站 迄站 [HH:MM]]  THSR timetable today (TDX): duration, standard /
                               business / non-reserved fares, seats left
  bus      [縣市 路線]          bus arrival estimates (TDX)
  concert  [關鍵字] [縣市]       concerts and live music: Ministry of Culture
                               open data (venue, prices, official ticket page)
                               + KKTIX public Atom feed (keyword search)
  book     [tra|hsr|tixcraft|kktix|era|kham|ibon|opentix]   official booking /
                               ticketing page (no automated booking: CAPTCHA,
                               ID and payment, and the sites forbid bots)

Timetables and concert lists also go out as a small table (event field
"table": {"cols", "rows", "links"}) that the Dashboard shows; Discord gets the
text.

Keys (free, the user's own, never logged): .env CWA_API_KEY / TDX_CLIENT_ID /
TDX_CLIENT_SECRET, else the git-ignored files openweatherapi.txt (CWA),
"Client Id.txt" and "Client Secret.txt" (TDX). Read-only public data.
"""
import bisect
import json
import os
import re
import threading
import time
from datetime import datetime
from xml.etree import ElementTree

import settings
import smart_timer as st

ACTIONS = {"weather", "quake", "rate", "news", "train", "hsr", "bus", "book", "concert", "game"}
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
BOOK = {"tra": ("臺鐵", "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip121/query"),
        "hsr": ("高鐵", "https://irs.thsrc.com.tw/IMINT/"),
        "tixcraft": ("拓元售票", "https://tixcraft.com/activity"),
        "kktix": ("KKTIX", "https://kktix.com/events"),
        "era": ("年代售票", "https://ticket.com.tw/"),
        "kham": ("寬宏售票", "https://www.kham.com.tw/"),
        "ibon": ("ibon 售票", "https://ticket.ibon.com.tw/"),
        "opentix": ("OPENTIX 兩廳院", "https://www.opentix.life/")}


KEY_FILES = {"CWA_API_KEY": "openweatherapi.txt", "TDX_CLIENT_ID": "Client Id.txt",
             "TDX_CLIENT_SECRET": "Client Secret.txt"}


def secret(name):
    """.env value, else the first line of its txt file in the project folder."""
    v = os.getenv(name)
    if v:
        return v.strip()
    f = st.BASE / KEY_FILES[name]
    try:
        return f.read_text("utf-8-sig").splitlines()[0].strip()
    except (OSError, IndexError):
        return ""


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
    return secret("CWA_API_KEY")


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
    v = township_values(county, district)
    if not v:
        return f"{county}沒有「{district}」。"
    return (f"🌤️ {county}{v['name']}：{v['wx']}，{v['temp']}°C（體感 {v['feel']}°C），"
            f"降雨機率 {v['pop']}%")


def township_values(county, district):
    """-> {name, wx, temp, pop, feel} (strings as CWA sends them) or None."""
    ds = COUNTIES[county][0]
    # whole county (~30 townships), then match: "前鎮" -> 前鎮區, "竹北" -> 竹北市
    d = lower_keys(get(CWA + ds, params={"Authorization": cwa_key()}).json())
    recs = d["records"]
    groups = recs.get("locations") or recs.get("location") or []
    locs = groups[0].get("location", []) if groups else []
    loc = next((x for x in locs if x.get("locationname") == district), None) or \
        next((x for x in locs if str(x.get("locationname", "")).startswith(district)), None)
    if not loc:
        return None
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
    return {"name": loc["locationname"], "wx": first("天氣現象", "Wx"), "temp": first("溫度", "T"),
            "pop": first("3小時降雨機率", "PoP6h", "12小時降雨機率", "PoP12h"),
            "feel": first("體感溫度", "AT")}


_districts = {}


def districts(county):
    """Township names of a county (CWA), cached per process; [] without a key."""
    if county not in COUNTIES or not cwa_key():
        return []
    if county not in _districts:
        d = lower_keys(get(CWA + COUNTIES[county][0], params={"Authorization": cwa_key()}).json())
        groups = d["records"].get("locations") or d["records"].get("location") or []
        _districts[county] = [x["locationname"] for x in (groups[0].get("location", []) if groups else [])]
    return _districts[county]


# ---------- numeric IDFs (RainProb-I int, OutdoorTemp-I float) ----------
HOME_DEFAULT = "臺北市中正區"
_home = {"t": 0.0, "v": None}


def home():
    """(rain %, outdoor °C) for INFO_HOME (a township), refreshed every 10 min;
    None without a CWA key or on failure (the IDFs then send nothing)."""
    place = settings.get("INFO_HOME")
    if time.time() - _home["t"] < 600 and _home.get("place") == place:
        return _home["v"]
    _home["t"], _home["place"] = time.time(), place
    county, district = split_place(settings.get("INFO_HOME") or HOME_DEFAULT)
    try:
        v = township_values(county, district) if cwa_key() and county and district else None
        _home["v"] = (int(float(v["pop"])), float(v["temp"])) if v else None
    except Exception as e:                       # keep the DA alive; retry in 10 min
        print("[InfoHub home]", type(e).__name__, flush=True)
        _home["v"] = None
    return _home["v"]


DERIVED = st.DATA / "outdoor_state.json"
ALERT_GAP = 3 * 3600                 # one rain notice per 3 h at most

# Join 42 join function (uploaded as-is; tests run it here). Indoor M2 CO2 vs
# the Hsinchu cyber station (HW10, CWA 46757): open the window only when the
# air inside is stale and outside is mild, not too humid and not raining.
# Argument order as IoTtalk delivers it (checked 2026-12-09 with a probe function
# on the Monitor): CO2 (ppm), outdoor humidity (%), outdoor temperature (C), weather text.
WINDOW_FN = '''def run(*args):
    # SmartLife window advice (Join 42): M2 CO2 + Hsinchu station
    if len(args) < 4 or args[0] is None or args[1] is None or args[2] is None:
        return None
    co2, h, t = float(args[0]), float(args[1]), float(args[2])
    w = args[3] or u''
    mild = 15 <= t <= 30 and h < 85 and u'\\u96e8' not in w
    return "Window_314833008: {}".format(1 if co2 >= 1000 and mild else 0)
'''


def receive_derived(name, value):
    """WeatherReceiver ODF got a value computed by an IoTtalk function:
    rainprob / rainalert (Join 30 IDF function), tempdiff (Join 31 join
    function). Stored for the Dashboard; a RainAlert also goes to Discord."""
    import json
    import math
    try:
        v = float(value)
    except ValueError:
        return
    if not math.isfinite(v):
        return
    state = _load()
    now = time.time()
    import iottalk_live
    if iottalk_live.sim_active() and name.startswith("rain"):   # SimPanel rain (Join 33)
        key = "rain"
        old = state.get(key, {})
        state[key] = {**old, "value": int(v), "timestamp": now,
                      "sim": True, "alert": name.startswith("rainalert"), "place": home_place()}
        if name.startswith("rainalert") and not old.get("sim_notified"):
            state[key]["sim_notified"] = True
            with st.database() as db:
                r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                               "ORDER BY created DESC LIMIT 1").fetchone()
                ch = os.getenv("SMARTLIFE_CHANNEL_ID") or (r["channel"] if r else "")
                if ch:
                    st.notify_direct(db, ch, f"🧪 IoTtalk Simulation：模擬降雨 {int(v)}% → IoTtalk Join 函式判定"
                                             "要帶傘（模擬資料，非真實天氣）。", "info", kind="rain_alert_sim")
    elif name.startswith("tempjump"):   # Join 49: station temperature in variant mode
        last = state.get("temp_jump", {}).get("alerted", 0)
        switched = now - state.get("station_switched", 0) < 1200     # a station change, not weather
        alert = not switched and now - last > ALERT_GAP
        state["temp_jump"] = {"value": round(v, 1), "timestamp": now, "ignored": switched,
                              "alerted": now if alert else last}
        if alert:
            with st.database() as db:
                r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                               "ORDER BY created DESC LIMIT 1").fetchone()
                ch = os.getenv("SMARTLIFE_CHANNEL_ID") or (r["channel"] if r else "")
                if ch:
                    where = state.get("hsinchu", {}).get("station", {}).get("value", "戶外測站")
                    st.notify_direct(db, ch, f"🌡️ IoTtalk Join 49（variant）：{where} 10 分鐘內氣溫變化 {v:+.1f}°C，"
                                             "天氣突然改變（鋒面、陣雨或日落），出門注意。", "info", kind="temp_jump")
    elif name.startswith("temp"):
        state["temp_diff"] = {"value": round(v, 1), "timestamp": now}
    elif name.startswith("comfort"):                # Join 37 join function (3 M2 inputs)
        state["comfort"] = {"value": round(v), "timestamp": now}
    elif name.startswith("window"):                 # Join 42: M2 CO2 + Hsinchu station
        old = state.get("window", {})
        last = old.get("alerted", 0)
        alert = v >= 1 and old.get("value") != 1 and now - last > ALERT_GAP
        state["window"] = {"value": int(v), "timestamp": now, "alerted": now if alert else last}
        if alert:
            with st.database() as db:
                r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                               "ORDER BY created DESC LIMIT 1").fetchone()
                ch = os.getenv("SMARTLIFE_CHANNEL_ID") or (r["channel"] if r else "")
                if ch:
                    st.notify_direct(db, ch, "🪟 IoTtalk Join 42：室內 CO₂ 偏高，戶外測站溫濕度適中、沒有下雨，"
                                             "建議開窗通風。", "info", kind="window")
    elif name.startswith("airjump"):    # Join 38: CO2 in variant mode, |change| >= 15 ppm
        last = state.get("co2_jump", {}).get("alerted", 0)
        state["co2_jump"] = {"value": round(v, 1), "timestamp": now,
                             "alerted": now if now - last > ALERT_GAP else last}
        if now - last > ALERT_GAP:
            with st.database() as db:
                r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                               "ORDER BY created DESC LIMIT 1").fetchone()
                ch = os.getenv("SMARTLIFE_CHANNEL_ID") or (r["channel"] if r else "")
                if ch:
                    st.notify_direct(db, ch, f"🌬️ IoTtalk Join 38（variant）：M2 CO₂ 兩筆之間變化 {v:+.1f} ppm，"
                                             "空氣突然改變（開窗或有人靠近感測器）。", "info", kind="co2_jump")
    else:
        alert = name.startswith("rainalert")
        last = state.get("rain", {}).get("alerted", 0)
        state["rain"] = {"value": int(v), "alert": alert, "timestamp": now, "place": home_place(),
                         "alerted": now if alert and now - last > ALERT_GAP else last}
        if alert and now - last > ALERT_GAP:
            with st.database() as db:
                r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                               "ORDER BY created DESC LIMIT 1").fetchone()
                ch = os.getenv("SMARTLIFE_CHANNEL_ID") or (r["channel"] if r else "")
                if ch:
                    st.notify_direct(db, ch, f"☔ IoTtalk Join 30 判定：{home_place()} 未來 3 小時"
                                             f"降雨機率 {int(v)}%，出門帶傘。", "info", kind="rain_alert")
    _save(state)
    print("[Derived]", name, v, flush=True)


def _load():
    import json
    try:
        return json.loads(DERIVED.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _save(state):
    import json
    tmp = DERIVED.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False), "utf-8")
    for i in range(10):                  # Windows: replace fails while being read
        try:
            os.replace(tmp, DERIVED)
            break
        except PermissionError:
            time.sleep(0.05 * (i + 1))


STATION = {"hc_temperature": "temp", "hc_humidity": "hum", "hc_weather": "weather",
           "hc_station": "station",     # "屏東（屏東縣屏東市）", Join 48
           "hc_compare": "compare"}     # JSON: chosen + compared stations, 24 h series, Join 50
STATION_TTL = 1800                   # the station posts every 10 min; older is stale
# Join 49 IDF function (Join set to variant: IoTtalk hands over the change
# since the station's previous value, i.e. over one 10-minute fetch)
TEMPJUMP_FN = '''def run(*args):
    # SmartLife: outdoor station temperature change since the previous fetch
    if not args or args[0] is None:
        return None
    try:
        d = float(args[0])
    except (TypeError, ValueError):
        return None
    if abs(d) < 2:
        return None
    return "TempJump_314833008: {:.1f}".format(d)
'''


def receive_station(name, value):
    """Hsinchu cyber station value (Joins 43-45, via IoTtalk) -> outdoor_state.json
    "hsinchu": {temp, hum, weather: {"value", "timestamp"}}."""
    import math
    key = next((k for p, k in STATION.items() if name.startswith(p)), None)
    if not key:
        return
    value = value.strip()
    if key == "compare":
        try:
            value = json.loads(value)
            assert isinstance(value.get("s"), list) and len(value["s"]) <= 4
        except (ValueError, AttributeError, AssertionError):
            return
    elif key not in ("weather", "station"):
        try:
            value = float(value)
        except ValueError:
            return
        if not math.isfinite(value):
            return
    elif not value or len(value) > 30:
        return
    state = _load()
    h = state.setdefault("hsinchu", {})
    if key == "station" and h.get("station", {}).get("value") not in (None, value):
        state["station_switched"] = time.time()     # Join 49 ignores the jump this causes
    h[key] = {"value": value, "timestamp": time.time()}
    _save(state)
    print("[Station]", key, str(value)[:80], flush=True)


def station(now=None):
    """Fresh Hsinchu values {temp, hum, weather} (missing keys when stale)."""
    now = time.time() if now is None else now
    h = _load().get("hsinchu", {})
    return {k: v["value"] for k, v in h.items() if now - v.get("timestamp", 0) < STATION_TTL}


def home_place():
    county, district = split_place(settings.get("INFO_HOME") or HOME_DEFAULT)
    return f"{county or ''}{district}"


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
    return (f"🌏 {info['origintime'][5:16].replace('T', ' ')} 規模 {mag}，深度 {info['focaldepth']} 公里，"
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
_tdx_lock = threading.Lock()
_stations = {}


def tdx_ready():
    return bool(secret("TDX_CLIENT_ID") and secret("TDX_CLIENT_SECRET"))


def tdx(path, **params):
    import requests
    if time.time() > _tok["exp"]:
        r = requests.post("https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token",
                          data={"grant_type": "client_credentials",
                                "client_id": secret("TDX_CLIENT_ID"),
                                "client_secret": secret("TDX_CLIENT_SECRET")}, timeout=12)
        r.raise_for_status()
        j = r.json()
        _tok.update(v=j["access_token"], exp=time.time() + j.get("expires_in", 3600) - 60)
    import requests
    for wait in (2, 5, 10, 0):            # free tier: a few calls per second -> 429
        with _tdx_lock:                   # ponytail: one call at a time, >= 0.6 s apart
            time.sleep(max(0.0, _tok.get("last", 0) + 0.6 - time.time()))
            _tok["last"] = time.time()
        try:
            return get(TDX + path, params={"$format": "JSON", **params},
                       headers={**UA, "Authorization": "Bearer " + _tok["v"]}).json()
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code != 429 or not wait:
                raise
            time.sleep(wait)


def station_id(kind, name):
    """TRA / THSR station name -> id (station list cached per process)."""
    if kind not in _stations:
        # stations rarely change: kept on disk a week, saves a TDX call per process start
        f = st.DATA / f"tdx_stations_{kind}.json"
        try:
            if time.time() - f.stat().st_mtime < 7 * 86400:
                _stations[kind] = json.loads(f.read_text("utf-8"))
        except (OSError, ValueError):
            pass
    if kind not in _stations:
        if kind == "tra":
            rows = tdx("v3/Rail/TRA/Station")["Stations"]
        else:
            rows = tdx("v2/Rail/THSR/Station")
        _stations[kind] = {tw(r["StationName"]["Zh_tw"]): r["StationID"] for r in rows}
        try:
            f.write_text(json.dumps(_stations[kind], ensure_ascii=False), "utf-8")
        except OSError:
            pass
    n = tw(name).removesuffix("站")
    return _stations[kind].get(n) or next((v for k, v in _stations[kind].items() if k.startswith(n)), None)


def trip_day(word, today=None):
    """'明天' / '12/05' / '2026/12/05' -> 'YYYY-MM-DD', or None if not a date."""
    from datetime import date, timedelta
    today = today or date.today()
    rel = {"今天": 0, "明天": 1, "後天": 2}
    if word in rel:
        return (today + timedelta(days=rel[word])).isoformat()
    m = re.fullmatch(r"(?:(\d{4})/)?(\d{1,2})/(\d{1,2})", word)
    if not m:
        return None
    y, mo, d = int(m.group(1) or today.year), int(m.group(2)), int(m.group(3))
    try:
        day = date(y, mo, d)
    except ValueError:
        return None
    if not m.group(1) and day < today:          # '1/05' in December means next January
        day = date(y + 1, mo, d)
    return day.isoformat()


def parse_trip(value, now=None):
    """'臺北 新竹 [明天|12/05|2026-12-05] [18:00]' -> ('臺北', '新竹', '18:00', 'YYYY-MM-DD').
    No time: from now today, from 00:00 on another day."""
    now = now or datetime.now()
    v = re.sub(r"(\d{4})-(\d{1,2})-(\d{1,2})", r"\1/\2/\3", str(value or "").strip())
    parts = [p for p in re.split(r"[\s,，→>-]+", v) if p]
    after = next((p for p in parts if re.fullmatch(r"\d{1,2}:\d{2}", p)), None)
    days = [(p, trip_day(p, now.date())) for p in parts if p != after]
    day = next((d for _, d in days if d), now.strftime("%Y-%m-%d"))
    names = [p for p, d in days if not d]
    if after is None:
        after = now.strftime("%H:%M") if day == now.strftime("%Y-%m-%d") else "00:00"
    return (names + [None, None])[:2] + [after.zfill(5), day]


_cache = {}


def cached(key, seconds, fn):
    """fn() result kept `seconds` (TDX free tier is a few calls a second)."""
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < seconds:
        return hit[1]
    v = fn()
    _cache[key] = (time.time(), v)
    return v


def mins(a, b):
    """'HH:MM' -> minutes from a to b (next day if b < a)."""
    m = lambda t: int(t[:2]) * 60 + int(t[3:5])
    return (m(b) - m(a)) % (24 * 60)


def dur(n):
    return f"{n // 60}時{n % 60:02d}分" if n >= 60 else f"{n}分"


LINE = {1: "山線", 2: "海線", 3: "成追線"}
SEAT = {"O": "有位", "L": "少量", "X": "售完"}   # THSR levels; seat counts are not published


def tra_rows(o, d, day):
    tts = cached(("tra", o, d, day), 3600,
                 lambda: tdx(f"v3/Rail/TRA/DailyTrainTimetable/OD/{o}/to/{d}/{day}")["TrainTimetables"])
    fares = {}
    try:
        for f in cached(("trafare", o, d), 86400, lambda: tdx(f"v3/Rail/TRA/ODFare/{o}/to/{d}")["ODFares"]):
            adult = next((x["Price"] for x in f["Fares"] if x["TicketType"] == 1 and x["FareClass"] == 1), None)
            fares[(str(f["TrainType"]), f["Direction"])] = adult
    except Exception:
        pass                                     # fares are extra: the timetable still shows
    live = {}
    if day == datetime.now().strftime("%Y-%m-%d"):          # delays only exist for today's running trains
        try:
            live = {b["TrainNo"]: b.get("DelayTime", 0) for b in
                    cached("tralive", 60, lambda: tdx("v3/Rail/TRA/TrainLiveBoard")["TrainLiveBoards"])}
        except Exception:
            pass
    rows = []
    for t in tts:
        info_, stops = t["TrainInfo"], t["StopTimes"]
        s0 = next(x for x in stops if x["StationID"] == o)
        s1 = next(x for x in stops if x["StationID"] == d)
        typ = info_["TrainTypeName"]["Zh_tw"]
        no = info_["TrainNo"]
        flags = "".join(m for k, m in (("BikeFlag", "🚲"), ("WheelChairFlag", "♿"), ("DiningFlag", "🍱"),
                                       ("BreastFeedFlag", "🍼")) if info_.get(k))
        delay = live.get(no)
        rows.append({
            "dep": s0["DepartureTime"][:5], "arr": s1["ArrivalTime"][:5],
            "min": mins(s0["DepartureTime"][:5], s1["ArrivalTime"][:5]),
            "type": typ.split("(")[0] + ("3000" if "3000" in typ else ""), "no": no,   # 自強3000 / 自強 / 區間快
            "head": info_.get("TripHeadSign") or "往" + info_.get("EndingStationName", {}).get("Zh_tw", "?"),
            "line": LINE.get(info_.get("TripLine"), ""),
            "stops": (s1.get("StopSequence", 0) - s0.get("StopSequence", 0)) or None,
            "fare": fares.get((str(info_.get("TrainTypeCode")), info_.get("Direction"))),
            "flags": flags, "suspended": bool(info_.get("SuspendedFlag")),
            "live": None if delay is None else ("準點" if not delay else f"誤點 {delay} 分")})
    return rows


def hsr_rows(o, d, day):
    tts = cached(("hsr", o, d, day), 3600, lambda: tdx(f"v2/Rail/THSR/DailyTimetable/OD/{o}/to/{d}/{day}"))
    fare = {}
    try:
        for f in cached(("hsrfare", o, d), 86400, lambda: tdx(f"v2/Rail/THSR/ODFare/{o}/to/{d}")):
            for x in f["Fares"]:
                if x["TicketType"] == 1 and x["FareClass"] == 1:
                    fare[x["CabinClass"]] = x["Price"]      # 1 standard, 2 business, 3 non-reserved
    except Exception:
        pass
    seats = {}
    try:   # every train of the day, this origin -> destination (THSR publishes levels, not counts)
        for t in cached(("hsrseat", o, d, day), 300, lambda: tdx(
                f"v2/Rail/THSR/AvailableSeatStatus/Train/OD/{o}/to/{d}/TrainDate/{day}"))["AvailableSeats"]:
            seats[t["TrainNo"]] = (SEAT.get(t.get("StandardSeatStatus"), "?"), SEAT.get(t.get("BusinessSeatStatus"), "?"))
    except Exception:
        pass
    if not seats and day == datetime.now().strftime("%Y-%m-%d"):
        try:   # fallback: trains leaving this station soon
            for t in cached(("hsrseatst", o), 120, lambda: tdx(f"v2/Rail/THSR/AvailableSeatStatusList/{o}"))["AvailableSeats"]:
                stop = next((x for x in t["StopStations"] if x["StationID"] == d), None)
                if stop:
                    seats[t["TrainNo"]] = (SEAT.get(stop["StandardSeatStatus"], "?"),
                                           SEAT.get(stop["BusinessSeatStatus"], "?"))
        except Exception:
            pass
    rows = []
    for t in tts:
        dep, arr = t["OriginStopTime"]["DepartureTime"][:5], t["DestinationStopTime"]["ArrivalTime"][:5]
        no = t["DailyTrainInfo"]["TrainNo"]
        rows.append({"dep": dep, "arr": arr, "min": mins(dep, arr), "type": "高鐵", "no": no,
                     "head": "往" + t["DailyTrainInfo"].get("EndingStationName", {}).get("Zh_tw", "?"),
                     "stops": (t["DestinationStopTime"].get("StopSequence", 0) -
                               t["OriginStopTime"].get("StopSequence", 0)) or None,
                     "fare": fare.get(1), "seat": seats.get(no)})
    return rows, fare


def train(value, kind="tra"):
    if not tdx_ready():
        return "時刻表需要 TDX_CLIENT_ID／TDX_CLIENT_SECRET（.env）。", None
    a, b, after, day = parse_trip(value)
    if not (a and b):
        return "用法：起站 迄站 [明天|12/05] [HH:MM]，例：臺北 新竹 明天 18:00", None
    o, d = station_id(kind, a), station_id(kind, b)
    if not (o and d):
        return f"找不到車站：{a if not o else b}", None
    name, link = BOOK[kind]
    label = "🚆 臺鐵" if kind == "tra" else "🚄 高鐵"
    today = datetime.now().strftime("%Y-%m-%d")
    when = "今天" if day == today else f"{int(day[5:7])}/{int(day[8:])}（{'一二三四五六日'[datetime.strptime(day, '%Y-%m-%d').weekday()]}）"
    if kind == "tra":
        rows, fare = tra_rows(o, d, day), {}
    else:
        rows, fare = hsr_rows(o, d, day)
    rows = sorted((r for r in rows if r["dep"] >= after), key=lambda r: r["dep"])[:8]
    if not rows:
        return f"{label} {a}→{b} {when} {after} 之後沒有班次（時刻表通常只開放到約一個月內）。", None
    fastest = min(r["min"] for r in rows)
    lines = []
    for r in rows:
        bits = [f"{r['dep']}→{r['arr']}（{dur(r['min'])}{'・最快' if r['min'] == fastest else ''}）",
                f"{r['type']} {r['no']} {r['head']}"]
        if r.get("line"):
            bits.append(r["line"])
        if r.get("stops"):
            bits.append(f"經 {r['stops'] - 1} 站" if r["stops"] > 1 else "直達")
        if r.get("fare"):
            bits.append(f"${r['fare']}")
        if r.get("seat"):
            bits.append(f"標準 {r['seat'][0]}／商務 {r['seat'][1]}")
        if r.get("live"):
            bits.append(r["live"])
        if r.get("flags"):
            bits.append(r["flags"])
        if r.get("suspended"):
            bits.append("⚠️停駛")
        lines.append("・".join(bits))
    head = f"{label} {a}→{b}（{when} {after} 後，{len(rows)} 班）"
    if fare:
        lines.insert(0, f"全票：標準 ${fare.get(1, '?')}・商務 ${fare.get(2, '?')}・自由座 ${fare.get(3, '?')}")
    note = ("\n🚲 可攜車 ♿ 無障礙 🍱 餐車 🍼 哺集乳室\n臺鐵不公開剩餘座位，請到臺鐵訂票網站查詢。" if kind == "tra" else
            "\n座位：高鐵官方公開的剩餘座位等級（有位／少量／售完），不公開確切張數；訂票前以官網為準。")
    table = {"cols": ["出發", "抵達", "行車", "車次", "方向", "停靠", "全票",
                      "座位（標準／商務）" if kind == "hsr" else "即時", "備註"],
             "rows": [[r["dep"], r["arr"], dur(r["min"]), f"{r['type']} {r['no']}", r["head"] + (f"・{r['line']}" if r.get("line") else ""),
                       (f"經 {r['stops'] - 1} 站" if r["stops"] > 1 else "直達") if r.get("stops") else "",
                       f"${r['fare']}" if r.get("fare") else "",
                       "／".join(r["seat"]) if r.get("seat") else (r.get("live") or ""),
                       (r.get("flags") or "") + (" 停駛" if r.get("suspended") else "") + (" 最快" if r["min"] == fastest else "")]
                      for r in rows],
             "title": head + (f"｜{lines[0]}" if fare else ""),
             "note": "座位：高鐵官方公開的剩餘座位等級（有位／少量／售完，約 10 分鐘更新），不公開確切張數；訂票前以官網為準" if kind == "hsr" else
                     "即時：今天行駛中列車的誤點；🚲 可攜車 ♿ 無障礙 🍱 餐車 🍼 哺集乳室。臺鐵不公開剩餘座位，請到臺鐵訂票網站查。",
             "links": [[f"{name}訂票（官方）", link]]}
    return head + "：\n" + "\n".join(lines) + note + f"\n訂票（官方）：{link}", None, table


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
    # per direction: stops with a bus coming soonest first (one line per stop name)
    out = {}
    for r in sorted(rows, key=lambda r: (r.get("EstimateTime") is None, r.get("EstimateTime") or 0,
                                         r.get("StopSequence", 0))):
        sec = r.get("EstimateTime")
        when = ("進站中" if sec < 60 else f"{sec // 60} 分") if sec is not None else \
            status.get(r.get("StopStatus"), "--")
        stops = out.setdefault(r.get("Direction", 0), {})
        stops.setdefault(r["StopName"]["Zh_tw"], when)
    soon = [f"{'去程' if k == 0 else '返程'}：" + "、".join(f"{n} {w}" for n, w in list(v.items())[:6])
            for k, v in sorted(out.items())]
    return f"🚌 {county} {route} 預估到站：\n" + "\n".join(soon), None


def book(value):
    v = str(value or "").lower().strip()
    k = {"高鐵": "hsr", "thsr": "hsr", "臺鐵": "tra", "台鐵": "tra", "拓元": "tixcraft", "年代": "era",
         "寬宏": "kham", "兩廳院": "opentix"}.get(v, v)
    if k not in BOOK:
        return "🎫 官方訂票／售票網站（系統不代訂）：\n" + "\n".join(f"{n}：{u}" for n, u in BOOK.values()), None
    name, url = BOOK[k]
    return f"🎫 {name}請用官方網站（需登入／身分證字號、驗證碼與付款，系統不代訂）：{url}", None


CULTURE = "https://cloud.culture.tw/frontsite/trans/SearchShowAction.do"
MUSIC_CATS = (17, 5, 1)               # 演唱會, 獨立音樂, 音樂 (Ministry of Culture categories)
NOT_LIVE = re.compile(r"喜劇|Podcast|podcast|講座|周邊|商品|套票|會員|課程|工作坊|市集")
LIVE_WORDS = re.compile(r"演唱會|巡迴|音樂會|音樂節|LIVE|Live|live|TOUR|Tour|演奏會|見面會|FAN ?MEETING|Concert|CONCERT")


def culture_events():
    out = []
    for cat in MUSIC_CATS:
        for e in get(CULTURE, params={"method": "doFindTypeJ", "category": cat}).json():
            for show in e.get("showInfo") or []:
                out.append({"title": e["title"].strip(), "when": show.get("time", "")[:16].replace("/", "-"),
                            "place": (show.get("locationName") or "").strip(),
                            "addr": (show.get("location") or "").strip(),
                            "price": (show.get("price") or "").strip(),
                            "url": e.get("webSales") or e.get("sourceWebPromote") or "",
                            "src": "文化部"})
    return out


def kktix_events(keyword):
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ElementTree.fromstring(get("https://kktix.com/events.atom", params={"search": keyword or "演唱會"}).content)
    out = []
    for e in root.findall("a:entry", ns):
        content = e.findtext("a:content", "", ns)
        when = re.search(r"時間：(\d{4})/(\d\d)/(\d\d) (\d\d:\d\d)", content)
        place = re.search(r"地點：([^\n]*)", content)
        name, _, addr = (place.group(1) if place else "").partition(" / ")
        link = e.find("a:link", ns)
        out.append({"title": e.findtext("a:title", "", ns).strip(),
                    "when": "-".join(when.groups()[:3]) + " " + when.group(4) if when else "",
                    "place": name.strip(), "addr": addr.strip(), "price": "",
                    "url": link.get("href") if link is not None else "", "src": "KKTIX"})
    return out


def concert(value):
    """[關鍵字] [縣市]: upcoming concerts / live music, soonest first."""
    words, county = [], None
    for w in str(value or "").split():
        c, rest = split_place(w)
        if c and not rest:
            county = c
        else:
            words.append(w)
    kw = " ".join(words)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    rows, failed = [], []
    for src, fn in (("文化部", lambda: cached("culture", 1800, culture_events)),
                    ("KKTIX", lambda: cached(("kktix", kw), 1800, lambda: kktix_events(kw)))):
        try:
            rows += fn()
        except Exception:
            failed.append(src)
    def keep(r):
        text = r["title"] + " " + r["place"]
        if kw and not all(w.lower() in text.lower() for w in words):
            return False
        if not kw and r["src"] == "KKTIX" and (not LIVE_WORDS.search(r["title"]) or NOT_LIVE.search(r["title"])):
            return False                         # the default KKTIX search also returns merchandise / talks
        if county and county[:2] not in tw(r["addr"] + r["place"]) and county[:2] not in r["title"]:
            return False
        return r["when"] >= now[:10]
    seen, picked = set(), []
    for r in sorted(filter(keep, rows), key=lambda r: r["when"]):
        k = (r["title"][:20], r["when"][:10])
        if k not in seen:
            seen.add(k)
            picked.append(r)
    picked = picked[:10]
    where = (f"「{kw}」" if kw else "") + (f"（{county}）" if county else "")
    if not picked:
        return (f"🎤 找不到{where}近期的演唱會資訊" + (f"（{'、'.join(failed)} 讀取失敗）" if failed else "") +
                "。也可以直接看各售票網站：/info book"), None
    lines = [f"{r['when']}｜{r['title'][:40]}｜{r['place'] or '地點未定'}"
             + (f"｜${r['price'][:30]}" if r["price"] else "") + (f"\n  {r['url']}" if r["url"] else "")
             for r in picked]
    table = {"title": f"🎤 近期演唱會{where}", "cols": ["時間", "演出", "地點", "票價", "來源"],
             "rows": [[r["when"], r["title"][:60], r["place"] or "地點未定", r["price"][:40] or "見售票頁", r["src"]] for r in picked],
             "urls": [r["url"] for r in picked],
             "links": [[n, u] for k, (n, u) in BOOK.items() if k not in ("tra", "hsr")]}
    return (f"🎤 近期演唱會{where}（{len(picked)} 筆，來源：文化部藝文開放資料、KKTIX）：\n" + "\n".join(lines) +
            ("\n（" + "、".join(failed) + " 這次讀取失敗）" if failed else "") +
            "\n購票請到官方售票網站（系統不代購、不搶票）。"), None, table


# ---------- games: official video feed + pull planner (Star Rail, Wuthering Waves) ----------

GAMES = {
    "hsr": {"name": "崩壞：星穹鐵道", "yt": "UC2PeMPA8PAOp-bynLoCeMLA",
            "links": [["星穹鐵道官網", "https://hsr.hoyoverse.com/zh-tw/home"],
                      ["官方新聞", "https://hsr.hoyoverse.com/zh-tw/news"]]},
    "wuwa": {"name": "鳴潮", "yt": "UC0Bi5KMcECRVYis5Gb_ZYZQ",
             "links": [["鳴潮官網", "https://wutheringwaves.kurogames.com/zh-tw/main"],
                       ["官方新聞", "https://wutheringwaves.kurogames.com/zh-tw/main/news/"]]},
}
GAME_WORDS = {"hsr": ("星鐵", "星穹", "崩鐵", "hsr", "starrail"), "wuwa": ("鳴潮", "wuwa", "ww")}
# official video titles that announce a new character / banner / version
BANNER = {"hsr": re.compile(r"Character Trailer|Character Demo|Welcome to Version|Version \d|Drip Marketing", re.I),
          "wuwa": re.compile(r"Resonator (Preview|Showcase|Demo)|Version \d|Convene", re.I)}


def banner_videos(key, n=3):
    """Latest official videos about new characters / banners (empty list if the feed fails)."""
    try:
        vids = cached(("yt", key), 1800, lambda: youtube_feed(GAMES[key]["yt"]))
    except Exception:
        return []
    seen, out = set(), []
    for x in sorted(vids, key=lambda x: "Excerpt" in x["title"]):      # full trailer before its excerpts
        base = re.sub(r"\s*\(Excerpt \d+\)", "", x["title"])       # one trailer, not every excerpt
        if BANNER[key].search(x["title"]) and base not in seen:
            seen.add(base)
            out.append(x)
    return sorted(out, key=lambda x: x["when"], reverse=True)[:n]


def youtube_feed(channel):
    """Official channel's public RSS feed (no key)."""
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ElementTree.fromstring(get("https://www.youtube.com/feeds/videos.xml",
                                      params={"channel_id": channel}).content)
    return [{"title": e.findtext("a:title", "", ns).strip(),
             "when": e.findtext("a:published", "", ns)[:10],
             "url": e.find("a:link", ns).get("href")} for e in root.findall("a:entry", ns)]


def parse_game(value):
    """'星鐵 70 大保底 12000 5' -> ('hsr', [70, 12000, 5], True)."""
    v = str(value or "").lower()
    game = next((k for k, words in GAME_WORDS.items() if any(w in v for w in words)), "hsr")
    nums = [int(n) for n in re.findall(r"\d+", v)]
    return game, nums, "大保底" in v


def game(value):
    import funhub
    key, nums, guar = parse_game(value)
    g, r = GAMES[key], funhub.RULES[key]
    if not nums:                                         # no numbers: latest official videos
        try:
            vids = cached(("yt", key), 1800, lambda: youtube_feed(g["yt"]))[:6]
        except Exception as e:
            return f"🎮 {g['name']} 官方影片讀取失敗（{type(e).__name__}），官網：{g['links'][0][1]}", None
        kind = lambda x: "角色／版本" if BANNER[key].search(x["title"]) else ""
        table = {"title": f"🎮 {g['name']} 官方最新影片（YouTube 官方頻道）", "cols": ["日期", "影片", "類型"],
                 "rows": [[x["when"], x["title"][:80], kind(x)] for x in vids], "urls": [x["url"] for x in vids],
                 "note": f"抽卡規劃：/info kind:game query:{GAME_WORDS[key][0]} 目前保底抽數 {r['cur']} [{r['ticket']}] [大保底]",
                 "links": g["links"] + [["YouTube 頻道", f"https://www.youtube.com/channel/{g['yt']}"]]}
        return (f"🎮 {g['name']} 官方最新影片：\n" + "\n".join(f"{x['when']}｜{x['title'][:60]}\n  {x['url']}" for x in vids)
                + f"\n官網：{g['links'][0][1]}"), None, table
    pity = min(nums[0], r["hard5"] - 1)
    cur = nums[1] if len(nums) > 1 else 0
    tickets = nums[2] if len(nums) > 2 else 0
    have = cur // r["cost"] + tickets
    chance = funhub.featured_chance(key, have, pity, guar)
    worst = funhub.worst_case(key, pity, guar)
    marks = []
    for target in (0.5, 0.75, 0.9):                      # pulls needed for 50 / 75 / 90 %
        # chance only grows with n: binary search (a linear scan took 2 min)
        n = bisect.bisect_left(range(worst + 1), target, key=lambda n: funhub.featured_chance(key, n, pity, guar))
        marks.append((f"{int(target * 100)}%", n))
    marks.append(("100%（最差）", worst))
    need = lambda n: max(0, (n - have) * r["cost"] - cur % r["cost"])      # currency still missing
    text = (f"🎮 {g['name']} 限定角色抽卡規劃（{r['name']}規則）\n"
            f"目前保底 {pity} 抽・{'大保底' if guar else '小保底（50:50）'}・{cur} {r['cur']}＋{tickets} 張{r['ticket']} = 可抽 {have} 抽\n"
            f"拿到 UP 角色的機率：{chance:.0%}\n"
            + "\n".join(f"{p} 需要 {n} 抽" + (f"（還差 {need(n)} {r['cur']}）" if n > have else "（夠了）") for p, n in marks)
            + "\n機率依官方公布的基礎機率與保底；軟保底為社群統計，僅供參考。")
    news = banner_videos(key)
    if news:
        text += "\n最新角色／版本影片（官方）：\n" + "\n".join(f"{x['when']}｜{x['title'][:60]}\n  {x['url']}" for x in news)
    table = {"title": f"🎮 {g['name']} 抽卡規劃：可抽 {have} 抽，拿到 UP 機率 {chance:.0%}",
             "cols": ["目標", "需要抽數", "目前可抽", "還差"],
             "rows": [[p, str(n), str(have), "夠了" if n <= have else f"{n - have} 抽／{need(n)} {r['cur']}"] for p, n in marks],
             "note": f"{r['name']}：5★ {r['base5']:.1%}，第 {r['soft']} 抽起機率遞增，第 {r['hard5']} 抽保底；50:50 沒中則下一個 5★ 必定 UP。"
                     "軟保底是社群統計，僅供參考。",
             "links": g["links"] + [[f"🎬 {x['when'][5:]} {x['title'][:28]}", x["url"]] for x in news]}
    return text, None, table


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
        if action == "concert":
            return concert(value)
        if action == "game":
            return game(value)
    except Exception as e:                    # network / API change: say so, never crash the DA
        return f"資訊查詢失敗（{action}）：{type(e).__name__}", None
    return f"不支援的資訊指令：{action}", None


def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "info")
        if not cmd:
            return
    # every command off the ODF callback: a slow one (AI agent; "game" took
    # 1 min 53 s on 2026-12-11) stalled MQTT and InfoHub missed everything after it
    threading.Thread(target=_answer if cmd["action"] == "ask" else _run, args=(cmd,), daemon=True).start()


def _run(cmd):
    text, light, *more = execute(cmd["action"], cmd.get("value"), cmd.get("channel", ""))
    with st.database() as db:
        st.emit(db, cmd["id"], text, light=light, ack=True, source="info",
                **({"table": more[0]} if more and more[0] else {}))
    print("[Info Command]", cmd["action"], "->", text[:80], flush=True)


def _answer(cmd):
    import agent
    q = cmd.get("value")
    job = cmd.get("job")                       # a scheduled run (agent.due) is never re-parsed
    head = f"⏰ 排程 #{job}：{str(q)[:80]}" if job else f"❓ {str(q)[:80]}"
    sched = None if job else agent.schedule(q, cmd.get("channel", ""))
    if sched:
        a = {"text": sched, "tools": ["schedule"], "model": "規則解析", "local": True, "secs": 0}
        text = sched
    else:
        a = agent.answer(q, agent.clean_history(cmd.get("history")))
        text = "🤖 " + a["text"] + ("" if a.get("error") else "\n" + agent.footer(a))
    # a Dashboard chat turn (cmd "chat") stays on the Dashboard: quiet = not posted to Discord
    with st.database() as db:
        st.emit(db, cmd["id"], f"{head}\n{text}", ack=True, source="info", kind="ask", answer=a,
                **({"quiet": True} if cmd.get("chat") else {}))
    print("[Info Ask]", text[:80], flush=True)


# ---------- Discord (one command: the bot is at Discord's 100-command limit) ----------

def register_info(bot):
    import asyncio
    from typing import Literal
    import discord

    @bot.tree.command(name="info", description="生活資訊：天氣、地震、匯率、新聞、臺鐵、高鐵、公車、演唱會、訂票、星鐵／鳴潮；ask 問 AI 助理")
    @discord.app_commands.describe(
        kind="查什麼",
        query="天氣:臺北市大安區｜匯率:USD,JPY｜新聞:tech｜車票:臺北 新竹 12/05｜公車:臺北市 307｜"
              "演唱會:五月天｜遊戲:星鐵 70 大保底 12000｜訂票:kktix｜ask:問題")
    async def info_cmd(i: discord.Interaction,
                       kind: Literal["weather", "quake", "rate", "news", "train", "hsr", "bus", "concert", "game", "book", "ask"],
                       query: str = ""):
        await asyncio.to_thread(st.submit, kind, i.channel_id, target="info",
                                value=query[:200] if kind == "ask" else query[:60])
        await i.response.send_message("已送出命令至 IoTtalk，等待 InfoHub 回應…" +
                                      ("（AI 助理查資料約 30 秒）" if kind == "ask" else ""), ephemeral=True)
