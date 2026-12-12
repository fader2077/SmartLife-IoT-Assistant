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
          "前面對話只用來理解代名詞（例如「那歐元呢」＝歐元匯率），每個新問題的數字都要重新呼叫工具，不可沿用或猜測；"
          "工具沒有的資訊就直說查不到。只用繁體中文。今天是 {today}。"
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
    ("quake", "台灣最近一次有感地震（氣象署）", {}),
    ("rate", "新台幣匯率", {"codes": "幣別代碼，逗號分隔，例：USD,JPY,EUR"}),
    ("news", "最新新聞標題（5 則）", {"kind": "top、finance、world、tech、politics 其中一個"}),
    ("bus", "公車到站預估", {"query": "縣市 路線，例：臺北市 307"}),
    ("concert", "近期演唱會／音樂活動", {"query": "[關鍵字] [縣市]，例：五月天 臺北市；可空白"}),
    ("game", "星鐵／鳴潮抽卡規劃：機率與需要幾抽", {"query": "例：星鐵 70 大保底 12000（遊戲 目前墊抽數 [大保底] [星瓊]）"}),
]
# InfoHub functions the agent may call as-is (all read-only lookups): tool -> its one argument
INFO_TOOLS = {"quake": None, "rate": "codes", "news": "kind", "bus": "query", "concert": "query", "game": "query"}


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
        if name in INFO_TOOLS:
            import info
            key = INFO_TOOLS[name]
            return _text(info.execute(name, str(args.get(key, ""))[:60] if key else None))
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


def _gemini(question, system, model, history=()):
    import llm
    key = llm.api_key()
    if not key:
        raise RuntimeError("沒有 GEMINI_API_KEY")
    decl = [{"name": n, "description": d, "parameters": {"type": "OBJECT", "properties": {
        k: {"type": "STRING", "description": v} for k, v in p.items()}, "required": list(p)} if p else
        {"type": "OBJECT", "properties": {}}} for n, d, p in TOOLS]
    contents = [{"role": "model" if r == "assistant" else "user", "parts": [{"text": t}]} for r, t in history]
    contents, used = contents + [{"role": "user", "parts": [{"text": question}]}], []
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


def clean_history(history):
    """[[role, text], ...] from a command -> last 6 turns, short (it travels inside
    the IoTtalk command). Anything malformed is dropped."""
    out = []
    for h in (history or [])[-6:]:
        if isinstance(h, (list, tuple)) and len(h) == 2 and h[0] in ("user", "assistant") and isinstance(h[1], str):
            out.append((h[0], h[1][:400]))
    return out


def answer(question, history=()):
    """-> {text, tools, model, local, secs, error}. history: earlier turns of the chat."""
    q = " ".join(str(question or "").split())[:200]
    if not q:
        return {"text": "請輸入問題，例如：明天臺北會下雨嗎？", "tools": [], "model": "", "local": True, "secs": 0}
    system = SYSTEM.format(today=time.strftime("%Y-%m-%d（%a）"))
    provider = os.getenv("AGENT_PROVIDER", "ollama")
    history, t0 = clean_history(history), time.time()
    model = os.getenv("AGENT_MODEL", "gemini-flash-lite-latest" if provider == "gemini" else "qwen2.5:7b-instruct-fp16")
    try:
        if provider == "gemini":
            text, used = _gemini(q, system, model, history)
        else:
            text, used = _ollama([{"role": "system", "content": system}]
                                 + [{"role": r, "content": t} for r, t in history]
                                 + [{"role": "user", "content": q}], model)
        err = None
        # a small local model answers follow-ups ("那歐元呢？") from memory, with made-up
        # numbers (seen 2026-12-12): no tool call -> ask again as one standalone question
        prev = next((t for r, t in reversed(history) if r == "user"), None)
        if prev and not used and any(c.isdigit() for c in text or ""):
            return answer(f"上一題：{prev}。這一題：{q}")
    except Exception as e:
        text, used, err = f"AI 助理暫時無法回答（{provider}：{type(e).__name__}）。", [], type(e).__name__
    return {"text": text or "（沒有回答）", "tools": list(dict.fromkeys(used)), "model": model,
            "local": provider != "gemini", "secs": round(time.time() - t0, 1), "error": err}


def footer(a):
    return f"— 查了：{'、'.join(a['tools']) or '無'}｜{a['model']}（{'本機' if a['local'] else '雲端'}）"


def ask(question, history=()):
    """-> answer text (with which tools were used and which model answered)."""
    a = answer(question, history)
    if a.get("error") or not a["model"]:
        return "🤖 " + a["text"]
    return f"🤖 {a['text']}\n{footer(a)}"


# ---------- chats (Dashboard 「AI 助理」 tab): conversations kept in SQLite ----------
# A message is sent as an InfoHub "ask" command with the last turns (history), so
# it still goes TimerCommand-I -> Join 28 -> InfoHub; the reply comes back
# InfoResult-I -> Join 29 -> TimerNotify-O. Pending replies are filled in from
# timer_events when they arrive (received = 1 = came back through IoTtalk).

def _chat_tables(db):
    db.execute("CREATE TABLE IF NOT EXISTS agent_chats (id INTEGER PRIMARY KEY, title TEXT, created REAL, updated REAL)")
    db.execute("""CREATE TABLE IF NOT EXISTS agent_msgs (id INTEGER PRIMARY KEY, chat INTEGER, role TEXT, text TEXT,
                  cmd TEXT, meta TEXT, ts REAL)""")


def chats():
    with st.database() as db:
        _chat_tables(db)
        return [dict(r) for r in db.execute("""SELECT c.*, (SELECT COUNT(*) FROM agent_msgs m WHERE m.chat = c.id) AS n
                                               FROM agent_chats c ORDER BY updated DESC LIMIT 100""")]


def chat_new(title="新對話"):
    """A new conversation; an empty one that already exists is reused (no pile of blank chats)."""
    now = time.time()
    with st.database() as db:
        _chat_tables(db)
        empty = db.execute("SELECT id FROM agent_chats c WHERE NOT EXISTS "
                           "(SELECT 1 FROM agent_msgs m WHERE m.chat = c.id) ORDER BY id DESC LIMIT 1").fetchone()
        if empty:
            db.execute("UPDATE agent_chats SET updated = ?, created = ? WHERE id = ?", (now, now, empty["id"]))
            return empty["id"]
        return db.execute("INSERT INTO agent_chats (title, created, updated) VALUES (?, ?, ?)",
                          (str(title)[:40] or "新對話", now, now)).lastrowid


def chat_edit(cid, title=None, delete=False):
    with st.database() as db:
        _chat_tables(db)
        if delete:
            db.execute("DELETE FROM agent_msgs WHERE chat = ?", (cid,))
            return db.execute("DELETE FROM agent_chats WHERE id = ?", (cid,)).rowcount
        return db.execute("UPDATE agent_chats SET title = ? WHERE id = ?", (str(title)[:40] or "新對話", cid)).rowcount


REPLY_LIMIT = 300          # no answer this long after the command: give up waiting


def _stage(db, m, now):
    """Where a pending reply is on its IoTtalk round trip (or the arrived answer)."""
    ev = db.execute("SELECT body, received FROM timer_events WHERE request_id = ? AND source = 'info' "
                    "ORDER BY rowid DESC LIMIT 1", (m["cmd"],)).fetchone()
    if ev and ev["received"]:
        return json.loads(ev["body"])
    c = db.execute("SELECT processed, last_sent, created FROM timer_commands WHERE id = ?", (m["cmd"],)).fetchone()
    if ev:
        return {"stage": "InfoResult-I → Join 29 回傳中"}
    if c and c["processed"]:
        return {"stage": "InfoHub 已收到，AI 查資料中"} if now - m["ts"] < REPLY_LIMIT else {"stage": "timeout"}
    if not c or now - c["created"] > st.COMMAND_TTL:
        return {"stage": "timeout"}
    return {"stage": "TimerCommand-I → Join 28 傳送中" if c["last_sent"] else "排隊中"}


def messages(cid, now=None):
    now = now or time.time()
    with st.database() as db:
        _chat_tables(db)
        rows = [dict(r) for r in db.execute("SELECT * FROM agent_msgs WHERE chat = ? ORDER BY id", (cid,))]
        for m in rows:
            m["meta"] = json.loads(m["meta"] or "{}")
            if m["role"] != "assistant" or m["text"] is not None:
                continue
            got = _stage(db, m, now)
            if "answer" in got or "text" in got:
                a = got.get("answer") or {"text": got.get("text", ""), "tools": [], "model": "", "secs": 0}
                meta = {k: a.get(k) for k in ("tools", "model", "local", "secs", "error")}
                meta["roundtrip"] = round(got.get("timestamp", now) - m["ts"], 1)
                db.execute("UPDATE agent_msgs SET text = ?, meta = ? WHERE id = ?",
                           (a["text"], json.dumps(meta, ensure_ascii=False), m["id"]))
                m["text"], m["meta"] = a["text"], meta
            elif got["stage"] == "timeout":
                text = "（這次沒有收到回答：InfoHub 或 IoTtalk 沒有回應，請再問一次）"
                db.execute("UPDATE agent_msgs SET text = ?, meta = ? WHERE id = ?", (text, '{"error": "timeout"}', m["id"]))
                m["text"], m["meta"] = text, {"error": "timeout"}
            else:
                m["meta"] = {"stage": got["stage"]}
    return rows


def chat_send(cid, text, channel=""):
    """User message -> InfoHub "ask" command with the chat's last turns. -> command id."""
    q = " ".join(str(text or "").split())[:200]
    now = time.time()
    with st.database() as db:
        _chat_tables(db)
        if not q or not db.execute("SELECT 1 FROM agent_chats WHERE id = ?", (cid,)).fetchone():
            return None
        hist = [[r["role"], r["text"]] for r in db.execute(
            "SELECT role, text FROM agent_msgs WHERE chat = ? AND text IS NOT NULL ORDER BY id DESC LIMIT 6", (cid,))][::-1]
    rid = st.submit("ask", channel, target="info", label="agent_chat", value=q, history=hist, chat=cid)
    with st.database() as db:
        db.execute("INSERT INTO agent_msgs (chat, role, text, cmd, meta, ts) VALUES (?, 'user', ?, ?, '{}', ?)",
                   (cid, q, rid, now))
        db.execute("INSERT INTO agent_msgs (chat, role, text, cmd, meta, ts) VALUES (?, 'assistant', NULL, ?, '{}', ?)",
                   (cid, rid, now))
        first = db.execute("SELECT COUNT(*) FROM agent_msgs WHERE chat = ?", (cid,)).fetchone()[0] == 2
        db.execute("UPDATE agent_chats SET updated = ?" + (", title = ?" if first else "") + " WHERE id = ?",
                   (now, q[:24], cid) if first else (now, cid))
    return rid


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
