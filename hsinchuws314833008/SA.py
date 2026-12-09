"""Cyber micro-weather station for Hsinchu (CWA station 46757), from HW10.

A background thread crawls the CWA page every CRAWL_INTERVAL seconds (the station
updates every 10 minutes) and each IDF pushes its newest value once per crawl.
Same device (id hsinchuws314833008) as the HW10 project; only this copy may run.
In SmartLife it feeds Join 42 (window advice, with M2 CO2).
Run:  cd D:\\iot\\SmartLife\\hsinchuws314833008 ; py DAI.py
"""
import os, threading, time
from datetime import datetime
import crawler

ServerURL = 'https://class.iottalk.tw'
MQTT_broker = 'iot.iottalk.tw'
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'HsinchuWeather_314833008'
device_id = 'hsinchuws314833008'
device_name = 'HsinchuWS_314833008'
exec_interval = 1
CRAWL_INTERVAL = int(os.environ.get('CRAWL_INTERVAL', 600))

# IDF name -> (crawler key, label, is_number)
IDFS = {
    'HC_Temperature_314833008': ('temp', '溫度 (°C)', True),
    'HC_Humidity_314833008': ('hum', '相對濕度 (%)', True),
    'HC_AtPressure_314833008': ('pressure', '海平面氣壓 (hPa)', True),
    'HC_WindSpeed_314833008': ('wind_speed', '風速 (m/s)', True),
    'HC_WindDir_314833008': ('wind_dir', '風向', False),
    'HC_Rain_314833008': ('rain', '當日累積雨量 (mm)', True),
    'HC_Sunlight_314833008': ('sunlight', '日照時數 (h)', True),
    'HC_Weather_314833008': ('weather', '天氣', False),
}
IDF_list = list(IDFS)
ODF_list = []
pending = {}  # IDF name -> value waiting to be pushed (filled once per crawl)


def to_value(text, is_number):
    """'25.8' -> 25.8; '-' / 'X' (no data) -> None, so DAI skips the push."""
    if not is_number:
        return text if text not in ('', '-') else None
    try:
        return float(text)
    except ValueError:
        return None


def crawl_loop():
    while True:
        try:
            row = crawler.crawl()
            print(f'\n[{datetime.now():%H:%M:%S}] 新竹測站 觀測時間 {row["time"]}', flush=True)
            for idf, (key, label, num) in IDFS.items():
                pending[idf] = to_value(row[key], num)
                print(f'  {label:<14} {row[key]:>8}  -> {idf}', flush=True)
        except Exception as e:  # network/page change: keep the station alive, retry next round
            print('crawl failed:', e, flush=True)
        time.sleep(CRAWL_INTERVAL)


def make_idf(name):
    return lambda: pending.pop(name, None)


for _idf in IDF_list:  # DAI looks up one function per IDF name
    globals()[_idf] = make_idf(_idf)


def on_register(r):
    print(f'Device name: {r["d_name"]}  crawl every {CRAWL_INTERVAL} s', flush=True)
    threading.Thread(target=crawl_loop, daemon=True).start()


if __name__ == '__main__':
    assert to_value('25.8', True) == 25.8 and to_value('-', True) is None
    assert to_value('北', False) == '北' and to_value('-', False) is None
    print('self-check ok')
