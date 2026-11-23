"""Weather forecast from Open-Meteo (free, no API key, non-commercial use).

Location: FORECAST_LAT/FORECAST_LNG from .env, else the last phone GPS fix
rounded to 2 decimals (~1 km) so the exact position never leaves the PC.
This is a forecast for the user's area, NOT the remote M2 station.
"""
import os
import json
import urllib.parse
import urllib.request

WMO = {0: "晴", 1: "大致晴", 2: "多雲", 3: "陰", 45: "霧", 48: "霧",
       51: "毛毛雨", 53: "毛毛雨", 55: "毛毛雨", 61: "小雨", 63: "雨",
       65: "大雨", 80: "陣雨", 81: "陣雨", 82: "強陣雨", 95: "雷雨",
       96: "雷雨", 99: "雷雨"}


def location():
    lat, lng = os.getenv("FORECAST_LAT"), os.getenv("FORECAST_LNG")
    if lat and lng:
        return round(float(lat), 2), round(float(lng), 2)
    import gps
    f = gps.last_fix()
    return (round(f["lat"], 2), round(f["lng"], 2)) if f else None


def fetch(lat, lng, days=2, timeout=8):
    q = urllib.parse.urlencode({
        "latitude": lat, "longitude": lng, "timezone": "Asia/Taipei",
        "forecast_days": days,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                 "precipitation_probability_max"})
    with urllib.request.urlopen("https://api.open-meteo.com/v1/forecast?" + q,
                                timeout=timeout) as r:
        return json.load(r)["daily"]


def summary(day=1):
    """Spoken summary for today (0) or tomorrow (1)."""
    loc = location()
    if not loc:
        return "還沒有位置資料，請先用手機頁面開始追蹤，或在 .env 設定 FORECAST_LAT／FORECAST_LNG。"
    try:
        d = fetch(*loc)
    except Exception as e:
        return f"天氣預報服務暫時無法連線（{type(e).__name__}）。"
    name = "今天" if day == 0 else "明天"
    code = WMO.get(d["weather_code"][day], "天氣多變")
    return (f"{name}{code}，氣溫 {d['temperature_2m_min'][day]:.0f} 到 "
            f"{d['temperature_2m_max'][day]:.0f} 度，降雨機率 "
            f"{d['precipitation_probability_max'][day]}%（Open-Meteo 預報）。")


if __name__ == "__main__":
    # self-check against a public reference point (Taipei city centre)
    d = fetch(25.03, 121.57)
    assert len(d["temperature_2m_max"]) == 2, d
    print("OK", d["time"], d["temperature_2m_max"], d["precipitation_probability_max"])
