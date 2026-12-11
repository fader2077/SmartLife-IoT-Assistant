"""SmartLife question agent: a question in plain Chinese -> an LLM picks
read-only tools (weather, outdoor station + M2, market, train / HSR, PC status,
todos) -> answers from that real data. It cannot change anything: every tool
only reads. Runs inside InfoHub (info.execute "ask"), so a question travels
Dashboard / Discord -> TimerCommand-I -> IoTtalk Join 28 -> InfoRequest-O and
the answer InfoResult-I -> Join 29 -> TimerNotify-O.

Backends (AGENT_PROVIDER): "ollama" (default, local, AGENT_MODEL default
qwen2.5:7b-instruct-fp16) or "gemini" (cloud, GEMINI_API_KEY like llm.py).
Only the question and the tool results are sent to the model.
"""
import json
import os
import time
import urllib.request

import smart_timer as st

MAX_ROUNDS = 4
SYSTEM = ("你是 SmartLife 桌面助理，用繁體中文簡短回答（3–6 句）。"
          "需要資料時一定先呼叫工具，只根據工具回傳的內容回答，不要編造數字；"
          "工具沒有的資訊就直說查不到。今天是 {today}。"
          "車票查詢的 query 格式：起站 迄站 [日期] [時間]，例「臺北 新竹 明天 18:00」。")

TOOLS = [
    ("weather", "縣市鄉鎮的天氣預報（降雨機率、溫度）", {"place": "縣市＋鄉鎮，例：臺北市大安區、屏東縣恆春鎮"}),
    ("station", "目前戶外氣象站（氣象署測站）即時觀測、比較測站，以及 M2 室內／現場感測器的溫濕度 CO2", {}),
    ("crypto", "加密貨幣即時價格（幣安）", {"symbol": "例：BTC、ETH"}),
    ("stock", "台股股價", {"code": "股票代號，例：2330"}),
    ("train", "臺鐵或高鐵班次與座位", {"kind": "tra 或 hsr", "query": "起站 迄站 [日期] [時間]"}),
    ("pc", "這台電腦的狀況：CPU、記憶體、磁碟、電池、網路、最吃 CPU 的程式", {}),
    ("power", "這台電腦的耗電（瓦）與電費：今天、本月、整月預估的度數與元，台電累進電價", {}),
    ("todos", "未完成的待辦事項與目前專注計時", {}),
]


def _text(r):
    return r[0] if isinstance(r, tuple) else r


def run_tool(name, args):
    """Read-only tools. Returns text (errors as text, so the model can say so)."""
    try:
        if name == "weather":
            import info
            return _text(info.weather(str(args.get("place", ""))[:20]))
        if name == "station":
            import info
            s = info.station()
            cmp = (s.pop("compare", None) or {}).get("s", [])
            m2 = {}
            try:
                w = json.loads((st.DATA / "weather_state.json").read_text("utf-8"))
                m2 = {k: round(v["value"], 1) for k, v in w.items() if time.time() - v.get("timestamp", 0) < 120}
            except (OSError, ValueError, KeyError, TypeError):
                pass
            return json.dumps({"主站": s, "比較站": [{k: x.get(k) for k in ("name", "county", "town", "temp", "hum",
                                                                          "weather", "low", "high")} for x in cmp[1:]],
                               "M2（室內／現場，2 分鐘內）": m2 or "沒有新資料"}, ensure_ascii=False)
        if name == "crypto":
            import market
            return _text(market.price(str(args.get("symbol", "BTC"))[:12]))
        if name == "stock":
            import market
            return _text(market.stock(str(args.get("code", "2330"))[:12]))
        if name == "train":
            import info
            kind = "hsr" if str(args.get("kind", "")).lower() == "hsr" else "tra"
            return _text(info.train(str(args.get("query", ""))[:40], kind))
        if name == "pc":
            import psutil
            import pc
            s = pc.sample()
            s.pop("title", None)                       # window titles can be personal
            pc.cpu_by_app()                            # first call only primes the counters
            time.sleep(1)
            s["top_cpu_percent_of_one_core"] = dict(sorted(((k, round(v, 1)) for k, v in pc.cpu_by_app().items() if k != "System Idle Process"), key=lambda kv: -kv[1])[:5])
            s["disk_free_gb"] = round(psutil.disk_usage(os.getenv("SystemDrive", "C:") + "\\").free / 2**30, 1)
            return json.dumps(s, ensure_ascii=False, default=str)
        if name == "power":
            import power
            return _text(power.text())
        if name == "todos":
            owner = os.getenv("SMARTLIFE_OWNER_ID", "")
            rows = st.todo_list(owner) if owner else []
            with st.database() as db:
                job = db.execute("SELECT mode, due FROM timer_jobs WHERE id = 'focus'").fetchone()
            timer = f"{job['mode']}，剩 {max(0, int(job['due'] - time.time()))} 秒" if job and job["due"] < 1e17 else "沒有在計時"
            return json.dumps({"待辦": [r["title"] for r in rows], "計時": timer}, ensure_ascii=False)
    except Exception as e:                              # a tool failing must not kill the answer
        return f"工具 {name} 失敗：{type(e).__name__}"
    return f"沒有工具 {name}"


def _post(url, body, timeout, headers=None):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _ollama(messages, model):
    tools = [{"type": "function", "function": {"name": n, "description": d, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in p.items()},
        "required": list(p)}}} for n, d, p in TOOLS]
    used = []
    for _ in range(MAX_ROUNDS):
        r = _post(os.getenv("OLLAMA_URL", "http://127.0.0.1:11434") + "/api/chat",
                  {"model": model, "messages": messages, "tools": tools, "stream": False,
                   "options": {"temperature": 0.2}}, timeout=120)
        msg = r["message"]
        calls = msg.get("tool_calls") or []
        if not calls:
            return msg.get("content", "").strip(), used
        messages.append(msg)
        for c in calls:
            fn = c["function"]
            args = fn.get("arguments") or {}
            args = json.loads(args) if isinstance(args, str) else args
            used.append(fn["name"])
            messages.append({"role": "tool", "content": run_tool(fn["name"], args)[:4000]})
    return "（查詢步驟太多，請換個問法）", used


def _gemini(question, system, model):
    import llm
    key = llm.api_key()
    if not key:
        raise RuntimeError("沒有 GEMINI_API_KEY")
    decl = [{"name": n, "description": d, "parameters": {"type": "OBJECT", "properties": {
        k: {"type": "STRING", "description": v} for k, v in p.items()}, "required": list(p)} if p else
        {"type": "OBJECT", "properties": {}}} for n, d, p in TOOLS]
    contents, used = [{"role": "user", "parts": [{"text": question}]}], []
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    for _ in range(MAX_ROUNDS):
        r = _post(url, {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                        "tools": [{"functionDeclarations": decl}]}, timeout=40, headers={"x-goog-api-key": key})
        parts = r["candidates"][0]["content"]["parts"]
        calls = [p["functionCall"] for p in parts if "functionCall" in p]
        if not calls:
            return "".join(p.get("text", "") for p in parts).strip(), used
        contents.append({"role": "model", "parts": parts})
        contents.append({"role": "user", "parts": [{"functionResponse": {"name": c["name"], "response": {
            "result": run_tool(c["name"], c.get("args") or {})[:4000]}}} for c in calls]})
        used += [c["name"] for c in calls]
    return "（查詢步驟太多，請換個問法）", used


def ask(question):
    """-> answer text (with which tools were used and which model answered)."""
    q = " ".join(str(question or "").split())[:200]
    if not q:
        return "請輸入問題，例如：明天臺北會下雨嗎？"
    system = SYSTEM.format(today=time.strftime("%Y-%m-%d（%a）"))
    provider = os.getenv("AGENT_PROVIDER", "ollama")
    try:
        if provider == "gemini":
            model = os.getenv("AGENT_MODEL", "gemini-flash-lite-latest")
            text, used = _gemini(q, system, model)
        else:
            model = os.getenv("AGENT_MODEL", "qwen2.5:7b-instruct-fp16")
            text, used = _ollama([{"role": "system", "content": system}, {"role": "user", "content": q}], model)
    except Exception as e:
        return f"🤖 AI 助理暫時無法回答（{provider}：{type(e).__name__}）。"
    tools = "、".join(dict.fromkeys(used)) or "無"
    return f"🤖 {text or '（沒有回答）'}\n— 查了：{tools}｜{model}（{'本機' if provider == 'ollama' else '雲端'}）"


# ---------- schedules: "每 3 小時告訴我比特幣價格", "每天早上 8 點告訴我天氣" ----------
# Parsed by rules (not the LLM). When due, the scheduler only queues the same
# question as a new InfoHub "ask" command, so every run still goes
# TimerCommand-I -> IoTtalk Join 28 -> InfoHub -> Join 29 -> Discord.

import re
import threading

CN = {"一": 1, "兩": 2, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "八": 8, "十": 10, "十二": 12, "半": 0.5}
EVERY = re.compile(r"每\s*(\d+(?:\.\d+)?|十二|[一兩二三四五六八十半])?\s*個?\s*(小時|鐘頭|分鐘|分)")
DAILY = re.compile(r"每天\s*(早上|上午|中午|下午|傍晚|晚上)?\s*(\d{1,2})\s*[點:：時]\s*(?:(\d{1,2})|半)?\s*分?")
MIN_EVERY, MAX_JOBS = 600, 10


def _table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS agent_jobs (id INTEGER PRIMARY KEY, question TEXT, every REAL,
                  daily TEXT, channel TEXT, next_at REAL, created REAL)""")


def _next_daily(hhmm, now):
    h, m = map(int, hhmm.split(":"))
    t = time.localtime(now)
    at = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, h, m, 0, 0, 0, -1))
    return at if at > now + 30 else at + 86400


def jobs():
    with st.database() as db:
        _table(db)
        return [dict(r) for r in db.execute("SELECT * FROM agent_jobs ORDER BY id")]


def _when(j):
    if j["daily"]:
        return f"每天 {j['daily']}"
    e = j["every"]
    return f"每 {e / 3600:g} 小時" if e >= 3600 else f"每 {e / 60:g} 分鐘"


def schedule(text, channel="", now=None):
    """A schedule request -> reply text; anything else -> None (ask the LLM)."""
    now = now or time.time()
    t = " ".join(str(text or "").split())
    if re.fullmatch(r"(列出|查看|我的|有哪些)?\s*排程(列表|清單)?[？?]?|我有哪些排程[？?]?", t):
        js = jobs()
        return "⏰ 排程：\n" + "\n".join(f"#{j['id']} {_when(j)}：{j['question']}" for j in js) if js else "⏰ 目前沒有排程"
    m = re.fullmatch(r"(取消|刪除|停止)\s*(全部|所有)?\s*排程\s*#?(\d+)?", t)
    if m:
        with st.database() as db:
            _table(db)
            n = db.execute("DELETE FROM agent_jobs" + ("" if m.group(2) else " WHERE id = ?"),
                           () if m.group(2) else (int(m.group(3) or 0),)).rowcount
        return f"⏰ 已取消 {n} 個排程" if n else "⏰ 找不到這個排程（說「列出排程」看編號）"
    d, e = DAILY.search(t), EVERY.search(t)
    if not d and not e:
        return None
    if d:
        part, h, mm = d.group(1), int(d.group(2)), d.group(3)
        h += 12 if part in ("下午", "傍晚", "晚上") and h < 12 else 0
        h = 12 if part == "中午" and h == 12 else h
        minute = 30 if mm is None and "半" in d.group(0) else int(mm or 0)
        if not (0 <= h < 24 and 0 <= minute < 60):
            return "⏰ 時間看不懂，例：每天早上 8 點告訴我天氣"
        daily, every, first = f"{h:02d}:{minute:02d}", None, _next_daily(f"{h:02d}:{minute:02d}", now)
        phrase = d.group(0)
    else:
        n = e.group(1) or "1"
        n = CN.get(n) or float(n)
        every = n * (3600 if e.group(2) in ("小時", "鐘頭") else 60)
        if every < MIN_EVERY:
            return "⏰ 最短每 10 分鐘一次"
        daily, first, phrase = None, now + every, e.group(0)
    question = t.replace(phrase, "").strip(" ，,。:：")
    question = re.sub(r"^(請|幫我|麻煩)?\s*", "", question) or "現在的重點資訊"
    with st.database() as db:
        _table(db)
        if db.execute("SELECT COUNT(*) FROM agent_jobs").fetchone()[0] >= MAX_JOBS:
            return f"⏰ 最多 {MAX_JOBS} 個排程，先取消一些（「列出排程」）"
        jid = db.execute("INSERT INTO agent_jobs (question, every, daily, channel, next_at, created) "
                         "VALUES (?, ?, ?, ?, ?, ?)", (question[:150], every, daily, str(channel or ""),
                                                       first, now)).lastrowid
    j = {"daily": daily, "every": every}
    return (f"⏰ 排程 #{jid} 已建立：{_when(j)}「{question}」，下次 {time.strftime('%m/%d %H:%M', time.localtime(first))}"
            "（每次都經 IoTtalk 問 AI，答案貼到 Discord；說「取消排程 " + str(jid) + "」停止）")


def due(now=None):
    """Queue every due job as an InfoHub "ask" command; returns how many."""
    now = now or time.time()
    with st.database() as db:
        _table(db)
        rows = [dict(r) for r in db.execute("SELECT * FROM agent_jobs WHERE next_at <= ?", (now,))]
        for j in rows:
            nxt = _next_daily(j["daily"], now) if j["daily"] else max(j["next_at"] + j["every"], now + 60)
            db.execute("UPDATE agent_jobs SET next_at = ? WHERE id = ?", (nxt, j["id"]))
    for j in rows:
        st.submit("ask", j["channel"], target="info", label="agent_job", value=j["question"], job=j["id"])
    return len(rows)


_started = []


def start_scheduler():
    if _started:                  # DAI may call on_register again after a re-register
        return
    _started.append(True)

    def loop():
        while True:
            try:
                due()
            except Exception as e:
                print("[Agent jobs]", type(e).__name__, e, flush=True)
            time.sleep(30)
    threading.Thread(target=loop, daemon=True).start()


if __name__ == "__main__":
    import sys
    print(ask(" ".join(sys.argv[1:]) or "現在電腦狀況如何？"))
