"""Cyber weather station: any CWA station, switchable by name (started from HW10).

A background thread fetches the chosen station every CRAWL_INTERVAL seconds
(CWA updates every 10 minutes) and each IDF pushes its newest value once per
fetch. The station is chosen through IoTtalk: Discord /weather station:屏東 or
the Dashboard -> TimerBridge TimerCommand-I -> Join 46 -> StationSelect-O here;
the result goes back StationResult-I -> Join 47 -> TimerNotify-O (Discord), and
HC_Station-I -> Join 48 -> WeatherReceiver tells everyone which station the
HC_* values are from. The choice is kept in station.json (default 新竹 46757).
Folder name kept from HW10; the device is weatherstation314833008.
Run:  cd D:\\iot\\SmartLife\\hsinchuws314833008 ; py DAI.py
"""
import json
import os
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import crawler
import smart_timer as st

ServerURL = 'https://class.iottalk.tw'
MQTT_broker = 'iot.iottalk.tw'
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

# 2026-12-11: own DM (HsinchuWeather_314833008 is shared with the HW10 project and
# IoTtalk refuses to change a DM in use), so a new device id too
device_model = 'WeatherStation_314833008'
device_id = '91afd84f-c58d-4855-996e-dffcfd155cda'
device_name = 'weatherstation314833008'
exec_interval = 1
CRAWL_INTERVAL = int(os.environ.get('CRAWL_INTERVAL', 600))
CHOICE = HERE / 'station.json'
DEFAULT = {'id': '46757', 'name': '新竹'}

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
    'HC_Station_314833008': ('station', '測站', False),
}
IDF_list = list(IDFS) + ['StationResult-I_314833008']
ODF_list = ['StationSelect-O_314833008']
pending = {}            # IDF name -> value waiting to be pushed (filled once per fetch)
wake = threading.Event()  # set by a station change: fetch now instead of waiting


def choice():
    try:
        c = json.loads(CHOICE.read_text('utf-8'))
        return c if c.get('id') and c.get('name') else DEFAULT
    except (OSError, ValueError):
        return DEFAULT


def to_value(text, is_number):
    """'25.8' -> 25.8; '-' / 'X' / '無觀測' (no data) -> None, so DAI skips the push."""
    if not is_number:
        return text if text not in ('', '-', '無觀測') else None
    try:
        return float(text)
    except ValueError:
        return None


def fetch():
    c = choice()
    row = crawler.crawl(c['id'])
    row['station'] = f"{c['name']}（{c['id']}）"
    print(f'\n[{datetime.now():%H:%M:%S}] {c["name"]}測站 {c["id"]} 觀測時間 {row["time"]}', flush=True)
    for idf, (key, label, num) in IDFS.items():
        pending[idf] = to_value(row[key], num)
        print(f'  {label:<14} {row[key]:>8}  -> {idf}', flush=True)
    return row


def crawl_loop():
    while True:
        try:
            fetch()
        except Exception as e:  # network/page change: keep the station alive, retry next round
            print('crawl failed:', e, flush=True)
        wake.wait(CRAWL_INTERVAL)
        wake.clear()


def make_idf(name):
    return lambda: pending.pop(name, None)


for _idf in IDFS:  # DAI looks up one function per IDF name
    globals()[_idf] = make_idf(_idf)


def StationResult_I_314833008():
    return st.next_event('station')


def StationSelect_O_314833008(data):
    """{"target": "station", "action": "select", "value": "屏東"} from TimerCommand-I."""
    print('[RAW ODF]', repr(data)[:200], flush=True)
    with st.database() as db:
        db.execute('BEGIN IMMEDIATE')
        cmd = st.claim_command(db, data, 'station')
    if not cmd:
        return
    want = str(cmd.get('value') or '')
    try:
        hit = crawler.resolve(want)
    except Exception as e:  # station list unreachable
        hit, want = None, f'{want}（測站清單讀取失敗：{type(e).__name__}）'
    if hit:
        CHOICE.write_text(json.dumps({'id': hit[0], 'name': hit[1]}, ensure_ascii=False), 'utf-8')
        try:
            row = fetch()
            text = (f'🌦️ 氣象站已切換到 {hit[1]}（{hit[0]}）：{row["temp"]}°C、濕度 {row["hum"]}%、'
                    f'{row["weather"]}（觀測 {row["time"]}，經 IoTtalk）')
        except Exception as e:
            text = f'🌦️ 氣象站已切換到 {hit[1]}（{hit[0]}），讀取失敗（{type(e).__name__}），10 分鐘後重試'
        wake.set()
    else:
        text = f'🌦️ 找不到「{want}」測站；可輸入縣市或測站名，例如 屏東、高雄、臺北、恆春、玉山'
    with st.database() as db:
        st.emit(db, cmd['id'], text, ack=True, source='station')
    print('[Station]', text, flush=True)


def on_register(r):
    print(f'Device name: {r["d_name"]}  station {choice()}  every {CRAWL_INTERVAL} s', flush=True)
    threading.Thread(target=crawl_loop, daemon=True).start()


if __name__ == '__main__':
    assert to_value('25.8', True) == 25.8 and to_value('-', True) is None
    assert to_value('北', False) == '北' and to_value('無觀測', False) is None
    print('self-check ok')
