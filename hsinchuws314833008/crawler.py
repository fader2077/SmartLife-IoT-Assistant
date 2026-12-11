"""Latest observation of any CWA station (873 stations, chosen by name).

The station page (OBS_Station.html?ID=...) fills its 24-hour table from
/V8/C/W/Observe/MOD/24hr/<ID>.html, so a plain HTTP GET gets the same rows the
browser shows; no Selenium/Chrome needed. The station list (names, IDs,
county, coordinates) is CWA's STMap.json, cached here for a week.
"""
import json
import os
import time

import requests
from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
ROWS = 'https://www.cwa.gov.tw/V8/C/W/Observe/MOD/24hr/{}.html'
STMAP = 'https://www.cwa.gov.tw/Data/js/Observe/OSM/C/STMap.json'
LIST_CACHE = os.path.join(HERE, 'stations.json')
UA = {'User-Agent': 'Mozilla/5.0 (SmartLife station)'}
FIELDS = {'temp': 'temp', 'w-1': 'wind_dir', 'w-2': 'wind_speed', 'w-3': 'gust',
          'visible-1': 'visible', 'hum': 'hum', 'pre': 'pressure', 'rain': 'rain',
          'sunlight': 'sunlight'}


def parse(html):
    """Return the newest row of the 24-hour table as a dict."""
    tr = BeautifulSoup(html, 'lxml').find('th', {'scope': 'row'}).parent  # full page or bare rows
    row = {'time': tr.th.get_text(' ', strip=True)}
    for h, k in FIELDS.items():
        td = tr.find('td', {'headers': h})
        row[k] = (td.span or td).get_text(strip=True) if td else '-'  # first span = °C / m/s
    img = tr.find('td', {'headers': 'weather'})
    img = img and img.find('img')
    row['weather'] = img['title'] if img else '-'
    return row


def crawl(sid='46757'):
    r = requests.get(ROWS.format(sid), headers=UA, timeout=15)
    r.raise_for_status()
    return parse(r.text)


def stations():
    """[{ID, STname, CountyID, Lat, Lon, ...}] from CWA, cached a week."""
    try:
        if time.time() - os.path.getmtime(LIST_CACHE) < 7 * 86400:
            with open(LIST_CACHE, encoding='utf-8') as f:
                return json.load(f)
    except (OSError, ValueError):
        pass
    r = requests.get(STMAP, headers=UA, timeout=15)
    r.raise_for_status()
    rows = r.json()
    with open(LIST_CACHE, 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False)
    return rows


def resolve(text, rows=None):
    """'屏東' / '高雄' / '46744' / '屏東縣' -> (ID, name), or None.
    Exact name or ID first; then a name containing the text, preferring
    CWA's own manned stations (numeric 467xx IDs) over automatic ones."""
    t = (text or '').strip().replace('台', '臺')
    for suffix in ('測站', '氣象站', '站'):
        if t.endswith(suffix) and len(t) > len(suffix):
            t = t[:-len(suffix)]
    if not t or len(t) > 20:
        return None
    rows = rows if rows is not None else stations()
    for r in rows:
        if t in (r['ID'], r['STname']):
            return r['ID'], r['STname']
    short = t.rstrip('縣市')
    hits = [r for r in rows if short and (short in r['STname'] or r['STname'] in t)]
    if not hits:
        return None
    best = min(hits, key=lambda r: (not r['ID'].isdigit(), len(r['STname'])))
    return best['ID'], best['STname']


if __name__ == '__main__':
    sample = os.path.join(HERE, 'hsinchu_sample.html')
    if os.path.exists(sample):  # offline self-check against a saved page
        r = parse(open(sample, encoding='utf-8').read())
        assert float(r['temp']) < 50 and r['wind_speed'].replace('.', '').isdigit(), r
    demo = [{'ID': '46744', 'STname': '高雄'}, {'ID': 'C2R17', 'STname': '屏東'},
            {'ID': 'C0V81', 'STname': '高雄港'}, {'ID': '46757', 'STname': '新竹'}]
    assert resolve('高雄', demo) == ('46744', '高雄')
    assert resolve('屏東縣', demo) == ('C2R17', '屏東')
    assert resolve('台北', demo) is None and resolve('', demo) is None
    assert resolve('新竹測站', demo) == ('46757', '新竹')
    print('self-check ok')
    print(resolve('屏東'), crawl(resolve('屏東')[0]))
