"""Real end-to-end check of the AI question box with SYNTHETIC speech (no
microphone, no person): Windows zh-TW voice says the question -> WAV ->
Dashboard /api/voice (local faster-whisper) -> text -> /api/action info "ask"
-> TimerCommand-I -> IoTtalk Join 28 -> InfoHub agent -> Join 29 -> answer.
Needs the running system (Dashboard, bot, InfoHub, Ollama).

Run: .venv-voice\\Scripts\\python.exe tests\\voice_ask_e2e.py ["問題" ...]
"""
import base64
import json
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import speech

DASH = "http://127.0.0.1:5000"
QUESTIONS = sys.argv[1:] or ["戶外測站現在幾度？", "比特幣現在多少錢？", "我電腦現在CPU跟記憶體怎麼樣？"]


def post(path, body):
    req = urllib.request.Request(DASH + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())


def last_answer_id(db):
    r = db.execute("SELECT rowid FROM timer_events WHERE source = 'info' ORDER BY rowid DESC LIMIT 1").fetchone()
    return r[0] if r else 0


db = sqlite3.connect(ROOT / "smartlife.db")
ok = 0
for q in QUESTIONS:
    wav = speech.synthesize(q)                                   # the "recording"
    heard = post("/api/voice", {"data": "data:audio/wav;base64," + base64.b64encode(wav).decode()})["text"]
    print(f"\n說：{q}\n聽到：{heard}")
    start, t0 = last_answer_id(db), time.time()
    post("/api/action", {"intent": "info", "action": "ask", "value": heard})
    answer = None
    while time.time() - t0 < 180 and not answer:
        time.sleep(3)
        for (body,) in db.execute("SELECT body FROM timer_events WHERE source = 'info' AND rowid > ? "
                                  "AND received = 1 ORDER BY rowid", (start,)):
            b = json.loads(body)
            if b.get("kind") == "ask":
                answer = b["text"]
    print(f"答（{time.time() - t0:.0f} 秒）：{answer}")
    ok += bool(heard and answer and "暫時無法" not in answer)
print(f"\n{ok}/{len(QUESTIONS)} PASS（合成語音，非真人）")
sys.exit(0 if ok == len(QUESTIONS) else 1)
