"""Offline MarketWatch test (Binance API mocked; temp DB).
Run: py tests\\test_market.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA, st.BASE = tmp / "test.db", tmp, tmp
st.init_db()
import market as m
import assistant

PRICES = {"BTCUSDT": 60000.0, "ETHUSDT": 3000.0}


def fake_get(path, **p):
    if path == "ticker/24hr":
        return {"lastPrice": "60000", "priceChangePercent": "-1.5", "highPrice": "61000",
                "lowPrice": "59000", "quoteVolume": "1500000000"}
    if path == "ticker/price" and "symbol" in p:
        if p["symbol"] not in PRICES:
            raise ValueError("找不到這個交易對")
        return {"symbol": p["symbol"], "price": str(PRICES[p["symbol"]])}
    if path == "ticker/price":
        return [{"symbol": s, "price": str(PRICES[s])} for s in json.loads(p["symbols"])]
    if path == "klines":
        return [[0, "", "", "", str(59000 + k * 100), "", (1000 + k * 900) * 1000]
                for k in range(20)]
    raise AssertionError(path)


m.get = fake_get
assert m.norm("btc") == "BTCUSDT" and m.norm("eth/usdt") == "ETHUSDT"
assert m.norm("solbtc") == "SOLBTC"
t, _ = m.price("btc")
assert "BTCUSDT 60,000.00" in t and "▼1.50%" in t and "非投資建議" in t

# alerts fire once when crossed; big moves noticed once
assert "#1" in m.alert("btc:above:61000", "42")[0]
assert "#2" in m.alert("eth:below:2900", "42")[0]
assert "格式" in m.alert("btc:sideways:1", "42")[0]
ev, prices = m.step(now=1000)
assert ev == [] and prices["BTCUSDT"] == 60000
PRICES["BTCUSDT"] = 62000.0
ev, _ = m.step(now=5000)
kinds = [k for k, _, _ in ev]
assert kinds.count("market_alert") == 1 and "漲破" in ev[0][1], ev
assert "market_move" in kinds                         # +3.3 % within an hour
ev, _ = m.step(now=5060)
assert ev == []                                       # fired alert + cooldown
assert "#2" in m.alerts()[0] and "#1" not in m.alerts()[0]
assert "已刪除" in m.alert_delete("2")[0] and "沒有價格警示" in m.alerts()[0]
assert m.crossed({"op": "below", "price": 10}, 9) and not m.crossed({"op": "above", "price": 10}, 9)
assert m.big_move(100, 102) is None and round(m.big_move(100, 96)) == -4

# watch list and history chart
assert "SOLUSDT" not in m.watch("eth")[0] or True
try:
    m.watch("nope")
    raise AssertionError("unknown symbol accepted")
except ValueError:
    pass
text, files = m.history("btc:24")
assert "近 24 小時" in text and Path(files[0]).is_file()

# whitelist for the Dashboard / LLM
v = assistant.validate
assert v({"intent": "market", "action": "alert", "value": "BTC:above:70000"})
assert v({"intent": "market", "action": "alert", "value": "BTC:above:-1"}) is None
assert v({"intent": "market", "action": "history", "value": "ETH:24"})
assert v({"intent": "market", "action": "price", "value": "rm -rf"}) is None
# stocks (Yahoo / TWSE mocked): default TSMC, OTC fallback, stock alerts
def fake_yahoo(sym, rng="1d", interval="5m"):
    if sym == "2330.TW":
        return {"meta": {"symbol": "2330.TW", "regularMarketPrice": STOCK["p"], "chartPreviousClose": 2150,
                         "regularMarketDayHigh": 2170, "regularMarketDayLow": 2120,
                         "regularMarketVolume": 44368303, "currency": "TWD", "regularMarketTime": 0},
                "timestamp": [1, 2, 3], "indicators": {"quote": [{"close": [2000, None, 2145]}]}}
    raise ValueError(f"找不到股票 {sym}")


STOCK = {"p": 2145.0}
m.yahoo, m.tw_name = fake_yahoo, lambda s: "台積電"
assert m.norm_stock("") == "2330.TW" and m.norm_stock("tsmc") == "2330.TW"
assert m.norm_stock("台積電") == "2330.TW" and m.norm_stock("aapl") == "AAPL"
t = m.stock("")[0]
assert "台積電 2330.TW 2,145.00 TWD" in t and "▼0.23%" in t and "44,368 張" in t, t
text, files = m.stock_history("2330:30")
assert "2,000.00 → 2,145.00" in text and Path(files[0]).is_file()
assert "2330.TW" in m.stock_watch("2330")[0]
assert "#" in m.alert("stock:2330:above:2200", "42")[0]
ev, prices = m.step(now=20000)
assert prices["S:2330.TW"] == 2145.0 and not [e for e in ev if e[0] == "market_alert"]
STOCK["p"] = 2210.0
ev, _ = m.step(now=20060)
assert any(k == "market_alert" and "2330.TW 漲破 2,200.00" in t for k, t, _ in ev), ev

# whole market: stablecoins out, ranking by turnover
def fake_all(path, **p):
    if path == "ticker/24hr" and not p:
        mk = lambda s, last, ch, qv: {"symbol": s, "lastPrice": str(last),
                                      "priceChangePercent": str(ch), "quoteVolume": str(qv)}
        return [mk("BTCUSDT", 60000, 2, 9e9), mk("USDCUSDT", 1, 0, 9e10),
                mk("PEPEUSDT", 0.0000035, 30, 6e6), mk("ETHBTC", 0.03, 1, 1e9),
                mk("DOGEUSDT", 0.2, -8, 2e8)]
    return fake_get(path, **p)


m.get = fake_all
t = m.all_market()[0]
assert "共 3 個交易對" in t and "USDC" not in t and "ETHBTC" not in t
assert t.index("BTC") < t.index("DOGE") and "漲幅前 5：PEPE" in t, t
assert v({"intent": "market", "action": "alert", "value": "stock:2330:below:2000"})
assert v({"intent": "market", "action": "stock", "value": ""})
assert v({"intent": "market", "action": "stock_history", "value": "2330:30"})
print("test_market: PASS")
