"""Crawl the latest observation of CWA Hsinchu station (ID 46757) with Selenium."""
from bs4 import BeautifulSoup
from selenium import webdriver

URL = 'https://www.cwa.gov.tw/V8/C/W/OBS_Station.html?ID=46757'  # 新竹測站
FIELDS = {'temp': 'temp', 'w-1': 'wind_dir', 'w-2': 'wind_speed', 'w-3': 'gust',
          'visible-1': 'visible', 'hum': 'hum', 'pre': 'pressure', 'rain': 'rain',
          'sunlight': 'sunlight'}


def parse(html):
    """Return the newest row of the 24-hour table as a dict."""
    tr = BeautifulSoup(html, 'lxml').find('tbody', {'id': 'obstime'}).find('tr')
    row = {'time': tr.th.get_text(' ', strip=True)}
    for h, k in FIELDS.items():
        td = tr.find('td', {'headers': h})
        row[k] = (td.span or td).get_text(strip=True)  # first span = °C / m/s (hidden spans hold °F / 級)
    img = tr.find('td', {'headers': 'weather'}).find('img')
    row['weather'] = img['title'] if img else '-'
    return row


def crawl():
    opt = webdriver.ChromeOptions()
    opt.add_argument('--headless=new')
    driver = webdriver.Chrome(options=opt)  # Selenium Manager fetches a matching chromedriver
    try:
        driver.get(URL)
        return parse(driver.page_source)
    finally:
        driver.quit()


if __name__ == '__main__':
    import os
    sample = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hsinchu_sample.html')
    if os.path.exists(sample):  # offline self-check against a saved page
        r = parse(open(sample, encoding='utf-8').read())
        assert float(r['temp']) < 50 and r['wind_speed'].replace('.', '').isdigit(), r
    print(crawl())
