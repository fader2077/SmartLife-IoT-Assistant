"""Full end-to-end check of SmartLife Desktop through the real IoTtalk paths.

Every step is sent like a Dashboard button (POST /api/action -> bot
controller -> TimerBridge IDF -> IoTtalk Join -> device ODF), then the device's
reply event is read back from SQLite with its delivery flags (received = the
device IDF pushed it through IoTtalk, notified = the bot posted it).
Only safe actions run: previews, status reads, test windows / sandbox; no
lock, screen off, deletes or real window closing.

Run: py tools\\full_e2e.py   -> evidence\\desktop_e2e\\results.{json,md}
"""
import json
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "evidence" / "desktop_e2e"
DB = ROOT / "smartlife.db"

# (module, description, intent, how to verify)
STEPS = [
    ("Bulb", "燈光變藍", {"intent": "light", "color": "blue"}, ("bulb", [0, 0, 255])),
    ("Bulb", "燈光還原白色", {"intent": "light", "color": "white"}, ("bulb", [255, 255, 255])),
    ("M2", "M2 資料新鮮度", None, ("m2", 60)),
    ("SmartTimer", "休息 1 分鐘", {"intent": "timer", "action": "break", "minutes": 1}, ("timer", "break")),
    ("SmartTimer", "停止計時", {"intent": "timer", "action": "stop"}, ("event", "timer")),
    ("MusicPlayer", "播放器狀態", {"intent": "music", "action": "status"} , ("event", "music")),
    ("PC Monitor", "電腦狀態", {"intent": "pc", "action": "status"}, ("event", "pc")),
    ("PC Monitor", "今日使用", {"intent": "pc", "action": "usage"}, ("event", "pc")),
    ("PC Monitor", "網路", {"intent": "pc", "action": "net"}, ("event", "pc")),
    ("PC Monitor", "可關閉程式", {"intent": "pc", "action": "cleanup"}, ("event", "pc")),
    ("PC Monitor", "磁碟", {"intent": "pc", "action": "disk"}, ("event", "pc")),
    ("PC Monitor", "系統體檢", {"intent": "pc", "action": "health"}, ("event", "pc")),
    ("Desktop", "Spotify 正在播放", {"intent": "pc", "action": "media", "value": "status:spotify"}, ("event", "pc")),
    ("Desktop", "系統音量", {"intent": "pc", "action": "volume", "value": "status"}, ("event", "pc")),
    ("Desktop", "分心上限", {"intent": "pc", "action": "limit"}, ("event", "pc")),
    ("Desktop", "開機啟動清單", {"intent": "pc", "action": "startup"}, ("event", "pc")),
    ("Desktop", "清理預覽 pip", {"intent": "pc", "action": "clean", "value": "pip"}, ("event", "pc")),
    ("Desktop", "沙盒清理預覽", {"intent": "pc", "action": "clean", "value": "test"}, ("event", "pc")),
    ("Desktop", "資料夾列出", {"intent": "pc", "action": "ls", "value": "."}, ("event", "pc")),
    ("Desktop", "Windows 通知", {"intent": "pc", "action": "notify", "value": "SmartLife 全功能測試通知（可忽略）"}, ("silent", "pc")),
    ("FunHub", "三張塔羅", {"intent": "fun", "action": "tarot", "value": "three"}, ("event", "fun")),
    ("FunHub", "星座（獅子）", {"intent": "fun", "action": "horoscope", "value": "獅子"}, ("event", "fun")),
    ("FunHub", "幸運色（不改燈）", {"intent": "fun", "action": "lucky", "value": "nobulb"}, ("event", "fun")),
    ("FunHub", "梗圖", {"intent": "fun", "action": "meme", "value": "bug"}, ("event", "fun")),
    ("FunHub", "扭蛋收藏", {"intent": "fun", "action": "bag", "value": ""}, ("event", "fun")),
    ("FunHub", "貓咪", {"intent": "fun", "action": "cat", "value": ""}, ("event", "fun")),
    ("FunHub", "每日問答", {"intent": "fun", "action": "quiz", "value": ""}, ("event", "fun")),
    ("MarketWatch", "BTC 查價", {"intent": "market", "action": "price", "value": "BTC"}, ("event", "market")),
    ("MarketWatch", "幣安全市場排行", {"intent": "market", "action": "all", "value": ""}, ("event", "market")),
    ("MarketWatch", "ETH 24 小時走勢圖", {"intent": "market", "action": "history", "value": "ETH:24"}, ("event", "market")),
    ("MarketWatch", "台積電股價", {"intent": "market", "action": "stock", "value": "2330"}, ("event", "market")),
    ("MarketWatch", "台積電 30 天走勢圖", {"intent": "market", "action": "stock_history", "value": "2330:30"}, ("event", "market")),
    ("MarketWatch", "警示清單", {"intent": "market", "action": "alerts", "value": ""}, ("event", "market")),
    ("SceneController", "讀書情境預覽", {"intent": "scene", "action": "scene", "value": "study:dry"}, ("event", "scene")),
    ("SceneController", "休息情境（實際執行）", {"intent": "scene", "action": "scene", "value": "rest"}, ("event", "scene")),
    ("SceneController", "工作區預覽", {"intent": "scene", "action": "workspace", "value": "coding:dry"}, ("event", "scene")),
    ("SmartTimer", "情境後停止計時", {"intent": "timer", "action": "stop"}, ("event", "timer")),
    ("LifeAnalytics", "分類統計與週圖", {"intent": "pc", "action": "life"}, ("event", "pc")),
    ("PC Monitor", "Defender 狀態（只讀）", {"intent": "pc", "action": "defender"}, ("event", "pc")),
    ("Discord 紀錄", "bot 貼文已記錄", None, ("dlog", 5)),
]


def post(intent):
    req = urllib.request.Request("http://127.0.0.1:5000/api/action",
                                 data=json.dumps(intent).encode(),
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=10).status


def wait_event(db, source, t0, silent=False, timeout=60):
    while time.time() - t0 < timeout:
        time.sleep(1)
        for b, rec, notif in db.execute(
                "SELECT body, received, notified FROM timer_events WHERE source = ? "
                "AND created > ? ORDER BY created", (source, t0)):
            e = json.loads(b)
            if e.get("kind") in ("pong", "pc_stats", "market_stats"):
                continue
            if e.get("ack") and (silent or e.get("text")):
                sec = time.time() - t0                # device answered
                for _ in range(30):                   # then IoTtalk + bot deliver it
                    rec, notif = db.execute("SELECT received, notified FROM timer_events "
                                            "WHERE id = ?", (e["event_id"],)).fetchone()
                    if rec and (notif or silent):
                        break
                    time.sleep(1)
                return e, rec, notif, sec
            if source == "timer" and e.get("text"):
                return e, rec, notif, time.time() - t0
    return None, 0, 0, timeout


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB)
    results = []
    t_start = time.time()
    for module, desc, intent, (kind, want) in STEPS:
        t0 = time.time()
        row = {"module": module, "step": desc, "result": "FAIL", "seconds": None, "detail": ""}
        try:
            if intent:
                post(intent)
            if kind == "bulb":
                for _ in range(20):
                    time.sleep(0.5)
                    if json.loads((ROOT / "bulb_state.json").read_text("utf-8"))["color"] == want:
                        row.update(result="PASS", seconds=round(time.time() - t0, 1),
                                   detail=f"bulb_state color = {want}（DiscordBridge IDF 經 IoTtalk 送到 Bulb）")
                        break
            elif kind == "m2":
                w = json.loads((ROOT / "weather_state.json").read_text("utf-8"))
                age = min(time.time() - v["timestamp"] for v in w.values())
                row.update(result="PASS" if age <= want else "FAIL", seconds=0,
                           detail=f"最新 M2 讀值 {age:.0f} 秒前（M2 → IoTtalk → WeatherReceiver）")
            elif kind == "dlog":
                n = db.execute("SELECT COUNT(*) FROM discord_log WHERE ts > ?",
                               (t_start,)).fetchone()[0]
                row.update(result="PASS" if n >= want else "FAIL", seconds=0,
                           detail=f"本次測試期間 bot 實際貼到 Discord 並記錄 {n} 則")
            elif kind == "timer":
                time.sleep(4)
                r = db.execute("SELECT mode FROM timer_jobs WHERE id = 'focus'").fetchone()
                row.update(result="PASS" if r and r[0] == want else "FAIL",
                           seconds=round(time.time() - t0, 1), detail=f"timer_jobs.mode = {r and r[0]}")
            else:
                e, rec, notif, sec = wait_event(db, want, t0, silent=kind == "silent")
                ok = e is not None and rec == 1 and (notif == 1 or kind == "silent")
                row.update(result="PASS" if ok else "FAIL", seconds=round(sec, 1),
                           detail=(f"received={rec} notified={notif}"
                                   + (f" files={len(e.get('files') or [])}" if e else "")
                                   + "｜" + (e.get("text", "")[:120].replace("\n", " ")
                                            if e else "沒有回應")))
        except Exception as ex:
            row["detail"] = repr(ex)
        results.append(row)
        print(f"{row['result']:4} {module:12} {desc}  {row['seconds']}s", flush=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    (OUT / "results.json").write_text(json.dumps({"time": stamp, "results": results},
                                                 ensure_ascii=False, indent=1), "utf-8")
    md = [f"# SmartLife Desktop 全功能端到端測試（{stamp}）", "",
          "| 模組 | 項目 | 結果 | 秒數 | 證據 |", "|---|---|---|---|---|"]
    md += [f"| {r['module']} | {r['step']} | {r['result']} | {r['seconds']} | "
           f"{r['detail'].replace('|', '／')} |" for r in results]
    (OUT / "results.md").write_text("\n".join(md) + "\n", "utf-8")
    n = sum(r["result"] == "PASS" for r in results)
    print(f"PASS {n}/{len(results)}")


if __name__ == "__main__":
    sys.exit(main())
