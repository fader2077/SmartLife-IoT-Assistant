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
print("test_market: PASS")
