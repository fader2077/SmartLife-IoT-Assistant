"""User settings edited on the Dashboard 設定 tab (settings.json, git-ignored).

get(key) returns the saved value, else the .env value, else the default, so
every process (bot, DAs, Dashboard) sees a change on its next read, without a
restart. Every value is validated before it is saved; unknown keys are refused.
"""
import json
import os
import re
import time

import smart_timer as st

FILE = st.DATA / "settings.json"
CJK = r"[一-鿿]"

# key: (label, help, default)
SPEC = {
    "INFO_HOME": ("住家地區", "天氣、降雨提醒（Join 30）、溫差（Join 31）、自動化規則都用這裡", "臺北市中正區"),
    "AUTO_TRAIN": ("回家車次", "「下班」流程查的臺鐵起訖站；空白 = 不查", ""),
    "AUTO_BUS": ("常搭公車", "規則可用「公車到站」當條件；空白 = 不用", ""),
    "QUIET_HOURS": ("安靜時段", "這段時間情境不跳 Windows 通知（Discord 照常）；空白 = 不限制", "23-7"),
    "FOCUS_TRACK": ("專注音樂", "讀書模式播放的本機音樂", "Moonlight"),
    "BREAK_TRACK": ("休息音樂", "專注結束後播放的本機音樂", "Waltz_Op69"),
}

_cache = {"mtime": None, "data": {}}


def _load():
    try:
        m = FILE.stat().st_mtime
    except OSError:
        return {}
    if m != _cache["mtime"]:
        try:
            _cache["data"] = json.loads(FILE.read_text("utf-8"))
        except (OSError, ValueError):
            _cache["data"] = {}
        _cache["mtime"] = m
    return _cache["data"]


def get(key):
    data = _load()
    if key in data:
        return data[key]
    env = os.getenv(key)
    return env if env is not None else SPEC[key][2]


def tracks():
    import music
    return [p.stem for p in music.playlist()]


def validate(key, v):
    """Clean value, or raise ValueError with a message for the page."""
    v = str(v or "").strip()
    if key == "INFO_HOME":
        import info
        county, district = info.split_place(v)
        if not county or not re.fullmatch(CJK + r"{1,4}[區鄉鎮市]", district or ""):
            raise ValueError("請選縣市和鄉鎮市區")
        return county + district
    if key == "AUTO_TRAIN":
        if v and not re.fullmatch(fr"{CJK}{{1,6}} {CJK}{{1,6}}", v):
            raise ValueError("起站與迄站")
        return v
    if key == "AUTO_BUS":
        import info
        if not v:
            return v
        parts = v.split()
        if len(parts) != 3 or info.split_place(parts[0])[0] != parts[0] or \
                not re.fullmatch(r"[\w\-()（）]{1,12}", parts[1]) or not re.fullmatch(r"\S{1,20}", parts[2]):
            raise ValueError("縣市、路線、站名")
        return v
    if key == "QUIET_HOURS":
        if v and not (re.fullmatch(r"\d{1,2}-\d{1,2}", v) and all(0 <= int(x) <= 23 for x in v.split("-"))):
            raise ValueError("開始與結束時間")
        return v
    if key in ("FOCUS_TRACK", "BREAK_TRACK"):
        names = tracks()
        if v not in names and not any(v.lower() in n.lower() for n in names):
            raise ValueError("音樂資料夾沒有這首")
        return v
    raise ValueError("未知設定")


def save(changes):
    """Validate all, then write all; returns {key: error} (empty = saved)."""
    if not isinstance(changes, dict):
        return {"_": "格式錯誤"}
    clean, errors = {}, {}
    for k, v in changes.items():
        if k not in SPEC:
            errors[k] = "未知設定"
            continue
        try:
            clean[k] = validate(k, v)
        except ValueError as e:
            errors[k] = str(e)
    if errors:
        return errors
    data = {**_load(), **clean}
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    for i in range(10):                  # Windows: replace fails while being read
        try:
            os.replace(tmp, FILE)
            break
        except PermissionError:
            time.sleep(0.05 * (i + 1))
    return {}


def view():
    """Everything the 設定 tab shows."""
    data = _load()
    return {"values": {k: {"label": l, "help": h, "value": get(k), "saved": k in data}
                       for k, (l, h, _) in SPEC.items()},
            "tracks": tracks()}
