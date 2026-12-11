"""Cyber weather station: every CWA station, chosen by name (started from HW10).

Every CRAWL_INTERVAL seconds one official CWA open-data call per dataset gets
all stations (crawler.py); the chosen station's values go to the HC_* IDFs,
and HC_Compare carries the chosen station plus up to 3 compared ones (now,
today's high/low, last 24 h hourly) as one JSON string. Choices come through
IoTtalk: Discord /weather or the Dashboard -> TimerBridge TimerCommand-I ->
Join 46 -> StationSelect-O here ({"action": "select"|"compare", "value": ...});
the result goes StationResult-I -> Join 47 -> TimerNotify-O (Discord).
HC_Station -> Join 48 and HC_Compare -> Join 50 -> WeatherReceiver;
HC_Temperature also feeds Join 49 (variant mode: sudden outdoor change).
Choice kept in station.json. Folder name kept from HW10; the device is
cwastation314833008.
Run:  cd D:\\iot\\SmartLife\\hsinchuws314833008 ; py DAI.py
"""
import json
import os
import sys
import threading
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
# 2026-12-11 again: IoTtalk also refuses to change a DM that has ever been
# registered (WeatherStation_314833008, dm 356), so HC_Compare came with a new DM
device_model = 'CWAStation_314833008'
device_id = '0f103e0b-8c70-4580-90e2-c4e90b979e52'
device_name = 'cwastation314833008'
exec_interval = 1
CRAWL_INTERVAL = int(os.environ.get('CRAWL_INTERVAL', 600))
CHOICE = HERE / 'station.json'
MAX_COMPARE = 3

# IDF name -> (row key, label)
IDFS = {
    'HC_Temperature_314833008': ('temp', '溫度 (°C)'),
    'HC_Humidity_314833008': ('hum', '相對濕度 (%)'),
    'HC_AtPressure_314833008': ('pressure', '氣壓 (hPa)'),
    'HC_WindSpeed_314833008': ('wind_speed', '風速 (m/s)'),
    'HC_WindDir_314833008': ('wind_text', '風向'),
    'HC_Rain_314833008': ('rain', '當日累積雨量 (mm)'),
    'HC_Sunlight_314833008': ('sunlight', '日照時數 (h)'),
    'HC_Weather_314833008': ('weather', '天氣'),
    'HC_Station_314833008': ('station', '測站'),
    'HC_Compare_314833008': ('compare', '比較'),
}
IDF_list = list(IDFS) + ['StationResult-I_314833008']
ODF_list = ['StationSelect-O_314833008']
pending = {}               # IDF name -> value waiting to be pushed (filled once per fetch)
rows = {}                  # latest observation of every station
wake = threading.Event()   # a choice changed: fetch now instead of waiting
lock = threading.Lock()


def choice():
    try:
        c = json.loads(CHOICE.read_text('utf-8'))
    except (OSError, ValueError):
        c = {}
    return {'want': c.get('want', '新竹'), 'compare': c.get('compare', [])}


def save_choice(c):
    CHOICE.write_text(json.dumps(c, ensure_ascii=False), 'utf-8')


def compass(deg):
    if deg is None:
        return None
    return '北 東北 東 東南 南 西南 西 西北'.split()[int((deg + 22.5) // 45) % 8]


def card(r):
    """One station for HC_Compare (kept small: IoTtalk carries it as one string)."""
    return {'id': r['id'], 'name': r['name'], 'county': r['county'], 'town': r['town'], 'time': r['time'],
            'temp': r['temp'], 'hum': r['hum'], 'weather': r['weather'], 'high': r['high'], 'low': r['low'],
            'series': crawler.series(r['id'])}


def publish():
    """Fill the IDFs from the current choice (rows already fetched)."""
    c = choice()
    sid = crawler.resolve(c['want'], rows) or crawler.resolve('新竹', rows)
    r = dict(rows[sid])
    r['wind_text'] = compass(r['wind_dir'])
    r['station'] = f"{r['name']}（{r['county']}{r['town']}）"
    others = [rows[i] for i in c['compare'] if i in rows and i != sid][:MAX_COMPARE]
    r['compare'] = json.dumps({'main': sid, 's': [card(x) for x in [rows[sid]] + others]},
                              ensure_ascii=False, separators=(',', ':'))
    print(f'\n[{datetime.now():%H:%M:%S}] {r["station"]} {sid} 觀測 {r["time"]}，比較 {len(others)} 站', flush=True)
    for idf, (key, label) in IDFS.items():
        pending[idf] = r[key]
        if idf != 'HC_Compare_314833008':
            print(f'  {label:<14} {r[key]!s:>10}  -> {idf}', flush=True)
    return r


def refresh():
    global rows
    with lock:
        new = crawler.fetch_all()
        crawler.save(new)
        rows = new
        return publish()


def crawl_loop():
    while True:
        try:
            refresh()
        except Exception as e:  # network / API change: keep the station alive, retry next round
            print('fetch failed:', type(e).__name__, e, flush=True)
        wake.wait(CRAWL_INTERVAL)
        wake.clear()


def make_idf(name):
    return lambda: pending.pop(name, None)


for _idf in IDFS:  # DAI looks up one function per IDF name
    globals()[_idf] = make_idf(_idf)


def StationResult_I_314833008():
    return st.next_event('station')


def apply(action, value, table):
    """Change the choice; returns the reply text. table = {id: row}."""
    c = choice()
    if action == 'compare':
        names = [x for x in str(value or '').replace('，', ',').replace('、', ',').split(',') if x.strip()]
        if not names:
            c['compare'] = []
            save_choice(c)
            return '🌦️ 已清除比較測站'
        ids, missing = [], []
        for n in names[:MAX_COMPARE]:
            sid = crawler.resolve(n, table)
            (ids.append(sid) if sid and sid not in ids else missing.append(n.strip()))
        c['compare'] = ids
        save_choice(c)
        got = '、'.join(table[i]['name'] for i in ids) or '（無）'
        return f'🌦️ 比較測站：{got}' + (f'；找不到：{"、".join(missing)}' if missing else '')
    sid = crawler.resolve(str(value or ''), table)
    if not sid:
        return f'🌦️ 找不到「{value}」測站；可輸入縣市、鄉鎮或測站名，例如 屏東、恆春、墾丁、高雄'
    c['want'] = sid
    save_choice(c)
    r = table[sid]
    return (f'🌦️ 氣象站已切換到 {r["name"]}（{r["county"]}{r["town"]}，{sid}）：{r["temp"]}°C、'
            f'濕度 {r["hum"]}%、{r["weather"] or "—"}（觀測 {r["time"]}，經 IoTtalk）')


def StationSelect_O_314833008(data):
    """{"target": "station", "action": "select"|"compare", "value": "屏東"} from TimerCommand-I."""
    print('[RAW ODF]', repr(data)[:200], flush=True)
    with st.database() as db:
        db.execute('BEGIN IMMEDIATE')
        cmd = st.claim_command(db, data, 'station')
    if not cmd:
        return
    try:
        if not rows:
            refresh()
        text = apply(cmd.get('action'), cmd.get('value'), rows)
        with lock:
            publish()
    except Exception as e:
        text = f'🌦️ 氣象站讀取失敗（{type(e).__name__}），10 分鐘後重試'
    with st.database() as db:
        st.emit(db, cmd['id'], text, ack=True, source='station')
    print('[Station]', text, flush=True)


def on_register(r):
    print(f'Device name: {r["d_name"]}  choice {choice()}  every {CRAWL_INTERVAL} s', flush=True)
    threading.Thread(target=crawl_loop, daemon=True).start()


if __name__ == '__main__':
    import tempfile
    CHOICE = Path(tempfile.mkdtemp()) / 'station.json'
    t = {'C0R170': {'id': 'C0R170', 'name': '屏東', 'county': '屏東縣', 'town': '屏東市', 'temp': 26.2, 'hum': 70,
                    'weather': '陰', 'time': '12/11 16:00'},
         '467590': {'id': '467590', 'name': '恆春', 'county': '屏東縣', 'town': '恆春鎮', 'temp': 25.0, 'hum': 80,
                    'weather': None, 'time': '12/11 16:00'}}
    assert '屏東' in apply('select', '屏東', t) and choice()['want'] == 'C0R170'
    assert '找不到' in apply('select', '火星', t) and choice()['want'] == 'C0R170'
    assert apply('compare', '恆春、火星', t) == '🌦️ 比較測站：恆春；找不到：火星' and choice()['compare'] == ['467590']
    assert apply('compare', '', t) == '🌦️ 已清除比較測站' and choice()['compare'] == []
    assert compass(0) == '北' and compass(200) == '南' and compass(None) is None
    print('self-check ok')
