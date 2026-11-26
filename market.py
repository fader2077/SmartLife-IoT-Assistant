"""MarketWatch: Binance prices as an IoTtalk device (query, record, alert).

  Discord /crypto* or Dashboard -> smart_timer.submit(target="market")
      -> TimerBridge IDF TimerCommand-I -> IoTtalk Join
      -> MarketWatch ODF MarketRequest-O -> receive_command()
  Sampler (every SAMPLE s): watched symbols -> SQLite market_prices,
      price alerts (above / below, fire once) and big moves (MOVE_PCT in 1 h)
  MarketWatch IDF MarketEvent-I -> IoTtalk Join -> TimerBridge ODF
      TimerNotify-O -> Bot -> Discord / Dashboard / Windows toast

Binance public market data only (no account, no key, no trading).
Prices are for information, not investment advice.
"""

import json
import os
import threading
import time
from datetime import datetime

import smart_timer as st
import summary

API = "https://api.binance.com/api/v3"
SAMPLE = int(os.getenv("MARKET_SAMPLE", 60))
MOVE_PCT = float(os.getenv("MARKET_MOVE_PCT", 3))         # 1 h move worth a notice
MOVE_COOLDOWN = 3600
KEEP_DAYS = 30
ACTIONS = {"price", "watch", "unwatch", "alert", "alerts", "alert_delete", "history"}
NOTE = "（僅供參考，非投資建議）"


def norm(sym):
    s = "".join(c for c in str(sym or "").upper() if c.isalnum())[:20]
    quotes = ("USDT", "USDC", "BTC", "ETH", "BNB", "FDUSD", "TWD")
    return s if any(s.endswith(q) and len(s) > len(q) for q in quotes) else s + "USDT"


def get(path, **params):
    import requests
    r = requests.get(f"{API}/{path}", params=params, timeout=10)
    if r.status_code == 400:
        raise ValueError("找不到這個交易對")
    r.raise_for_status()
    return r.json()


def db_init(db):
    db.execute("CREATE TABLE IF NOT EXISTS market_prices "
               "(symbol TEXT, ts REAL, price REAL)")
    db.execute("CREATE INDEX IF NOT EXISTS market_prices_i ON market_prices (symbol, ts)")
    db.execute("CREATE TABLE IF NOT EXISTS market_alerts (id INTEGER PRIMARY KEY, "
               "symbol TEXT, op TEXT, price REAL, channel TEXT, created REAL, fired REAL)")


def watchlist():
    v = summary.kv_get("market_watch")
    return json.loads(v) if v else [s for s in os.getenv(
        "MARKET_WATCH", "BTCUSDT,ETHUSDT").split(",") if s]


def fmt_price(p):
    return f"{p:,.2f}" if p >= 1 else f"{p:.6g}"


# ---------- rules (pure, tested offline) ----------

def crossed(alert, price):
    return price >= alert["price"] if alert["op"] == "above" else price <= alert["price"]


def big_move(old, new, pct=MOVE_PCT):
    """% change if |change| >= pct, else None."""
    if not old:
        return None
    ch = (new - old) / old * 100
    return ch if abs(ch) >= pct else None


# ---------- commands ----------

def price(value):
    sym = norm(value or "BTCUSDT")
    t = get("ticker/24hr", symbol=sym)
    last, ch = float(t["lastPrice"]), float(t["priceChangePercent"])
    return (f"💹 {sym} {fmt_price(last)}（24h {'▲' if ch >= 0 else '▼'}{abs(ch):.2f}%，"
            f"高 {fmt_price(float(t['highPrice']))}、低 {fmt_price(float(t['lowPrice']))}，"
            f"成交額 {float(t['quoteVolume']) / 1e6:,.0f}M）{NOTE}"), None


def watch(value, add=True):
    sym = norm(value)
    if add:
        get("ticker/price", symbol=sym)                       # must exist
    w = [s for s in watchlist() if s != sym] + ([sym] if add else [])
    summary.kv_set("market_watch", json.dumps(w[:10]))
    return "👀 追蹤清單：" + ("、".join(w[:10]) or "（空）") + f"，每 {SAMPLE} 秒記錄一次。", None


def alert(value, channel):
    sym, op, p = (str(value).split(":") + ["", "", ""])[:3]
    sym, p = norm(sym), float(p)
    if op not in ("above", "below") or p <= 0:
        return "格式：/crypto_alert symbol:BTC when:above price:70000", None
    now_p = float(get("ticker/price", symbol=sym)["price"])
    with st.database() as db:
        db_init(db)
        cur = db.execute("INSERT INTO market_alerts (symbol, op, price, channel, created) "
                         "VALUES (?, ?, ?, ?, ?)", (sym, op, p, channel, time.time()))
    if sym not in watchlist():
        watch(sym)
    return (f"🔔 警示 #{cur.lastrowid}：{sym} {'漲破' if op == 'above' else '跌破'} "
            f"{fmt_price(p)} 時通知（目前 {fmt_price(now_p)}）。"), None


def alerts(value=None):
    with st.database() as db:
        db_init(db)
        rows = db.execute("SELECT * FROM market_alerts WHERE fired IS NULL ORDER BY id").fetchall()
    if not rows:
        return "🔔 目前沒有價格警示。", None
    return "🔔 價格警示：" + "；".join(
        f"#{r['id']} {r['symbol']} {'≥' if r['op'] == 'above' else '≤'} {fmt_price(r['price'])}"
        for r in rows), None


def alert_delete(value):
    with st.database() as db:
        db_init(db)
        n = db.execute("DELETE FROM market_alerts WHERE id = ?", (int(value),)).rowcount
    return (f"🗑️ 已刪除警示 #{value}。" if n else f"找不到警示 #{value}。"), None


def chart(sym, pts, hours):
    """PNG line chart of [(ts, price)] -> path (drawn locally)."""
    from PIL import Image, ImageDraw
    import funhub
    W, H, pad = 900, 420, 60
    img = Image.new("RGB", (W, H), (250, 248, 242))
    d = ImageDraw.Draw(img)
    ps = [p for _, p in pts]
    lo, hi = min(ps), max(ps)
    span = hi - lo or 1
    t0, t1 = pts[0][0], pts[-1][0]
    xy = [(pad + (t - t0) / ((t1 - t0) or 1) * (W - 2 * pad),
           H - pad - (p - lo) / span * (H - 2 * pad)) for t, p in pts]
    d.line((pad, H - pad, W - pad, H - pad), fill=(200, 200, 200), width=1)
    colour = (22, 150, 90) if ps[-1] >= ps[0] else (210, 60, 60)
    d.line(xy, fill=colour, width=3, joint="curve")
    f = funhub.font(22)
    d.text((pad, 14), f"{sym}  {hours} 小時", font=f, fill=(40, 40, 40))
    d.text((W - pad, 14), f"{fmt_price(ps[-1])}", font=f, fill=colour, anchor="ra")
    small = funhub.font(16, False)
    d.text((8, pad - 10), fmt_price(hi), font=small, fill=(120, 120, 120))
    d.text((8, H - pad - 10), fmt_price(lo), font=small, fill=(120, 120, 120))
    return funhub.save(img, "crypto")


def history(value):
    sym, _, hours = str(value or "BTCUSDT:24").partition(":")
    sym, hours = norm(sym), max(1, min(168, int(hours or 24)))
    k = get("klines", symbol=sym, interval="15m" if hours <= 48 else "1h",
            limit=min(1000, hours * 4 if hours <= 48 else hours))
    pts = [(row[6] / 1000, float(row[4])) for row in k]
    with st.database() as db:
        db_init(db)
        n = db.execute("SELECT COUNT(*) FROM market_prices WHERE symbol = ? AND ts > ?",
                       (sym, time.time() - hours * 3600)).fetchone()[0]
    ps = [p for _, p in pts]
    ch = (ps[-1] - ps[0]) / ps[0] * 100
    return (f"📈 {sym} 近 {hours} 小時：{fmt_price(ps[0])} → {fmt_price(ps[-1])}"
            f"（{ch:+.2f}%），最高 {fmt_price(max(ps))}、最低 {fmt_price(min(ps))}；"
            f"本機紀錄 {n} 筆。{NOTE}"), [chart(sym, pts, hours)]


def execute(action, value, channel=""):
    if action == "price":
        return price(value)
    if action == "watch":
        return watch(value)
    if action == "unwatch":
        return watch(value, add=False)
    if action == "alert":
        return alert(value, channel)
    if action == "alerts":
        return alerts()
    if action == "alert_delete":
        return alert_delete(value)
    if action == "history":
        return history(value)
    return f"不支援的行情指令：{action}", None


def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "market")
        if not cmd:
            return
    try:
        text, files = execute(cmd["action"], cmd.get("value"), cmd.get("channel", ""))
    except Exception as e:
        text, files = f"行情查詢失敗：{e}", None
    with st.database() as db:
        st.emit(db, cmd["id"], text, ack=True, source="market", files=files)
    print("[Market Command]", cmd["action"], "->", text[:80], flush=True)


# ---------- sampler ----------

_last_move = {}


def step(now=None):
    """One sample: record prices, fire alerts and big moves -> [(kind, text, channel)]."""
    now = now or time.time()
    syms = watchlist()
    with st.database() as db:
        db_init(db)
        pending = db.execute("SELECT * FROM market_alerts WHERE fired IS NULL").fetchall()
    syms = list(dict.fromkeys(syms + [a["symbol"] for a in pending]))
    if not syms:
        return [], {}
    data = get("ticker/price", symbols=json.dumps(syms, separators=(",", ":")))
    prices = {d["symbol"]: float(d["price"]) for d in data}
    out = []
    with st.database() as db:
        db.executemany("INSERT INTO market_prices VALUES (?, ?, ?)",
                       [(s, now, p) for s, p in prices.items()])
        db.execute("DELETE FROM market_prices WHERE ts < ?", (now - KEEP_DAYS * 86400,))
        for a in pending:
            p = prices.get(a["symbol"])
            if p is not None and crossed(a, p):
                db.execute("UPDATE market_alerts SET fired = ? WHERE id = ?", (now, a["id"]))
                out.append(("market_alert", f"🚨 {a['symbol']} {'漲破' if a['op'] == 'above' else '跌破'} "
                            f"{fmt_price(a['price'])}，現在 {fmt_price(p)}（警示 #{a['id']}）。{NOTE}",
                            a["channel"]))
        for s, p in prices.items():
            r = db.execute("SELECT price FROM market_prices WHERE symbol = ? AND ts <= ? "
                           "ORDER BY ts DESC LIMIT 1", (s, now - 3600)).fetchone()
            ch = big_move(r["price"] if r else None, p)
            if ch is not None and now - _last_move.get(s, 0) >= MOVE_COOLDOWN:
                _last_move[s] = now
                out.append(("market_move", f"{'🚀' if ch > 0 else '📉'} {s} 一小時內"
                            f"{'上漲' if ch > 0 else '下跌'} {abs(ch):.1f}%，現在 {fmt_price(p)}。{NOTE}", ""))
    return out, prices


def channel():
    with st.database() as db:
        r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                       "ORDER BY created DESC LIMIT 1").fetchone()
    return os.getenv("SMARTLIFE_CHANNEL_ID") or (r["channel"] if r else None)


def run(stop):
    while not stop.wait(SAMPLE):
        try:
            events, prices = step()
            ch = channel()
            if not ch:
                continue
            with st.database() as db:
                rid = st.anchor(db, ch, "market")
                for kind, text, c in events:
                    st.emit(db, rid, text, source="market", kind=kind)
                if prices:                                 # silent Dashboard heartbeat
                    st.emit(db, rid, "", source="market", kind="market_stats",
                            prices=prices, time=datetime.now().strftime("%H:%M"))
            for e in events:
                print("[Market Event]", e[1], flush=True)
        except Exception as e:                            # network hiccup: next round
            print("[Market Error]", repr(e), flush=True)


def start():
    stop = threading.Event()
    threading.Thread(target=run, args=(stop,), daemon=True).start()
    return stop


# ---------- Discord ----------

def register_market(bot):
    import asyncio
    from typing import Literal
    import discord

    async def send(i, action, value=None):
        await asyncio.to_thread(st.submit, action, i.channel_id, target="market",
                                value=value)
        await i.response.send_message("已送出命令至 IoTtalk，等待 MarketWatch 回應…",
                                      ephemeral=True)

    @bot.tree.command(name="crypto", description="幣安即時價格與 24 小時漲跌（例：BTC、ETH、SOL）")
    async def crypto(i: discord.Interaction, symbol: str = "BTC"):
        await send(i, "price", symbol[:20])

    @bot.tree.command(name="crypto_history", description="價格走勢圖（1–168 小時）")
    async def crypto_history(i: discord.Interaction, symbol: str = "BTC", hours: int = 24):
        await send(i, "history", f"{symbol[:20]}:{max(1, min(168, hours))}")

    @bot.tree.command(name="crypto_watch", description="加入／移除追蹤清單（每分鐘記錄價格，一小時大漲大跌提醒）")
    async def crypto_watch(i: discord.Interaction, symbol: str,
                           mode: Literal["add", "remove"] = "add"):
        await send(i, "watch" if mode == "add" else "unwatch", symbol[:20])

    @bot.tree.command(name="crypto_alert", description="價格警示：漲破／跌破指定價格時通知一次")
    async def crypto_alert(i: discord.Interaction, symbol: str,
                           when: Literal["above", "below"], price: float):
        await send(i, "alert", f"{symbol[:20]}:{when}:{price}")

    @bot.tree.command(name="crypto_alerts", description="列出價格警示")
    async def crypto_alerts(i: discord.Interaction):
        await send(i, "alerts")

    @bot.tree.command(name="crypto_alert_delete", description="刪除價格警示")
    async def crypto_alert_delete(i: discord.Interaction, alert_id: int):
        await send(i, "alert_delete", str(alert_id))
