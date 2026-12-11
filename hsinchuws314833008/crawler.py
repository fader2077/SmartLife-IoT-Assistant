"""All CWA weather stations through the official open data API (CWA_API_KEY).

O-A0001-001 (automatic stations) + O-A0003-001 (manned stations): one call
each returns every station's latest 10-minute observation with county and
township. CWA gives no history, so every fetch is also kept in history.db
(24 h, all stations): a station picked later already has its last day.
groups.json (county -> township -> stations) is written for the Dashboard and
the Discord autocomplete. (The CWA website itself refuses automated reads,
2026-12-11, so the website is not crawled any more.)
"""
import json
import os
import sqlite3
import sys
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
API = 'https://opendata.cwa.gov.tw/api/v1/rest/datastore/'
DATASETS = ('O-A0001-001', 'O-A0003-001')     # later wins: manned data is fuller
GROUPS = os.path.join(HERE, 'groups.json')
HISTORY = os.path.join(HERE, 'history.db')
KEEP = 86400
COUNTY_ORDER = ['基隆市', '臺北市', '新北市', '桃園市', '新竹市', '新竹縣', '苗栗縣', '臺中市', '彰化縣', '南投縣',
                '雲林縣', '嘉義市', '嘉義縣', '臺南市', '高雄市', '屏東縣', '宜蘭縣', '花蓮縣', '臺東縣', '澎湖縣',
                '金門縣', '連江縣']


def num(x):
    """CWA marks missing values as -99 / -99.0 / 'X'."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v <= -90 else v


def text(x):
    return x if x and x not in ('-99', 'X', '-') else None


def row(s):
    w, g = s['WeatherElement'], s['GeoInfo']
    ext = w.get('DailyExtreme', {})
    return {
        'id': s['StationId'], 'name': s['StationName'],
        'county': g.get('CountyName', ''), 'town': g.get('TownName', ''),
        'time': s['ObsTime']['DateTime'][5:16].replace('T', ' ').replace('-', '/'),
        'temp': num(w.get('AirTemperature')), 'hum': num(w.get('RelativeHumidity')),
        'pressure': num(w.get('AirPressure')), 'wind_speed': num(w.get('WindSpeed')),
        'wind_dir': num(w.get('WindDirection')), 'rain': num(w.get('Now', {}).get('Precipitation')),
        'sunlight': num(w.get('SunshineDuration')), 'weather': text(w.get('Weather')),
        'high': num(ext.get('DailyHigh', {}).get('TemperatureInfo', {}).get('AirTemperature')),
        'low': num(ext.get('DailyLow', {}).get('TemperatureInfo', {}).get('AirTemperature')),
    }


def fetch_all(key=None):
    """{station id: row} for every station (about 1,100)."""
    if key is None:
        import info
        key = info.cwa_key()
    out = {}
    for ds in DATASETS:
        r = requests.get(API + ds, params={'Authorization': key}, timeout=20)
        r.raise_for_status()
        for s in r.json()['records']['Station']:
            out[s['StationId']] = row(s)
    return out


def groups(rows):
    """{county: {town: [[id, name], ...]}} in north-to-south county order."""
    g = {}
    for r in rows.values():
        g.setdefault(r['county'], {}).setdefault(r['town'], []).append([r['id'], r['name']])
    order = {c: i for i, c in enumerate(COUNTY_ORDER)}
    return {c: {t: sorted(v, key=lambda x: x[1]) for t, v in sorted(g[c].items())}
            for c in sorted(g, key=lambda c: order.get(c, 99))}


def save(rows, now=None):
    """groups.json for pickers + one history row per station."""
    now = now or time.time()
    tmp = GROUPS + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(groups(rows), f, ensure_ascii=False)
    os.replace(tmp, GROUPS)
    with sqlite3.connect(HISTORY) as db:
        db.execute('CREATE TABLE IF NOT EXISTS obs (id TEXT, ts REAL, time TEXT, temp REAL, hum REAL)')
        db.execute('CREATE INDEX IF NOT EXISTS obs_id ON obs (id, ts)')
        db.executemany('INSERT INTO obs VALUES (?, ?, ?, ?, ?)',
                       [(r['id'], now, r['time'], r['temp'], r['hum']) for r in rows.values()])
        db.execute('DELETE FROM obs WHERE ts < ?', (now - KEEP,))


def series(sid, points=24):
    """Last 24 h of one station, one point per hour: [[HH:MM, temp, hum], ...]."""
    try:
        with sqlite3.connect(HISTORY) as db:
            rows = db.execute('SELECT time, temp, hum FROM obs WHERE id = ? ORDER BY ts', (sid,)).fetchall()
    except sqlite3.Error:
        return []
    by_hour = {}
    for t, temp, hum in rows:
        by_hour[t[:-3]] = [t[-5:], temp, hum]      # last reading of each hour
    return list(by_hour.values())[-points:]


def resolve(want, rows):
    """'屏東' / '恆春' / '466990' / '屏東縣' / '恆春鎮' -> station id, or None.
    Station name or ID first, then a township, then a county (its manned
    station if it has one), then a station name containing the text."""
    t = (want or '').strip().replace('台', '臺')
    for suffix in ('測站', '氣象站'):
        if t.endswith(suffix) and len(t) > len(suffix):
            t = t[:-len(suffix)]
    if not t or len(t) > 20:
        return None
    if t in rows:
        return t
    rank = lambda r: (not (r['id'].startswith('46') and len(r['id']) == 6), len(r['name']), r['id'])
    for match in (lambda r: r['name'] == t,
                  lambda r: r['town'] in (t, t + '市', t + '鎮', t + '鄉', t + '區'),
                  lambda r: r['county'] in (t, t + '縣', t + '市'),
                  lambda r: t in r['name']):
        hits = [r for r in rows.values() if match(r)]
        if hits:
            return min(hits, key=rank)['id']
    return None


if __name__ == '__main__':
    demo = {'466990': {'id': '466990', 'name': '花蓮', 'county': '花蓮縣', 'town': '花蓮市'},
            '467590': {'id': '467590', 'name': '恆春', 'county': '屏東縣', 'town': '恆春鎮'},
            'C0R220': {'id': 'C0R220', 'name': '墾丁', 'county': '屏東縣', 'town': '恆春鎮'},
            'C0R170': {'id': 'C0R170', 'name': '屏東', 'county': '屏東縣', 'town': '屏東市'},
            'C0V440': {'id': 'C0V440', 'name': '鳳山', 'county': '高雄市', 'town': '鳳山區'}}
    assert resolve('屏東', demo) == 'C0R170' and resolve('墾丁', demo) == 'C0R220'
    assert resolve('恆春鎮', demo) == '467590'                 # township -> manned station first
    assert resolve('屏東縣', demo) == '467590'                 # county -> manned station
    assert resolve('高雄', demo) == 'C0V440' and resolve('台北', demo) is None
    assert resolve('466990', demo) == '466990' and resolve('', demo) is None
    assert num('-99') is None and num('20.5') == 20.5 and text('-99') is None
    g = groups(demo)
    assert list(g) == ['高雄市', '屏東縣', '花蓮縣'] and sorted(g['屏東縣']['恆春鎮']) == [['467590', '恆春'], ['C0R220', '墾丁']]
    print('self-check ok')
    rows = fetch_all()
    print(len(rows), 'stations;', [(w, rows[resolve(w, rows)]['name'], rows[resolve(w, rows)]['temp'])
                                   for w in ('屏東', '恆春', '墾丁', '高雄', '新竹')])
