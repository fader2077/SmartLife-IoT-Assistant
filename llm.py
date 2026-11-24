"""LLM fallback for the voice assistant: only used when the rule parser says
"unknown". Gemini returns JSON constrained by a schema, then
assistant.validate() whitelists it. The model never executes anything and
only receives the spoken sentence (no location, no images, no history).

Key: GEMINI_API_KEY in .env, else geminivoiceapi.txt (git-ignored).
Model: LLM_MODEL (default gemini-flash-lite-latest). LLM_PROVIDER=none disables.
"""
import os
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INTENTS = ["light_on", "light_off", "light", "brightness", "weather",
           "forecast", "timer", "music", "todo_add", "todo_list", "sleep",
           "snapshot", "posture", "unknown"]
SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "intent": {"type": "STRING", "enum": INTENTS},
        "color": {"type": "STRING", "enum": ["red", "green", "blue", "yellow",
                                             "purple", "cyan", "white", "orange"]},
        "value": {"type": "STRING"},
        "minutes": {"type": "INTEGER"},
        "day": {"type": "INTEGER"},
        "action": {"type": "STRING", "enum": [
            "study", "break", "stop", "timer", "play", "pause", "resume",
            "next", "previous", "volume"]},
        "title": {"type": "STRING"},
    },
    "required": ["intent"],
}
PROMPT = (
    "你是智慧家庭指令分類器。把使用者的一句話轉成一個 JSON 指令，只能使用 schema 中的 intent。"
    "light=換顏色(color)；brightness=亮度百分比(value)；timer: action study/break 需 minutes，"
    "stop/timer 查詢不用；music: action play/pause/resume/stop/next/previous/volume，"
    "play 可帶曲名關鍵字 value（英文檔名用字，如 Chopin、Moonlight、Waltz），volume 帶 value 0-100；"
    "forecast=天氣預報，day 0 今天 1 明天；weather=M2 氣象站即時數據；"
    "todo_add 需 title。口語也要對應，例如「想聽點音樂／放首歌」→ music play，"
    "「太暗了」→ brightness 或 light_on，「要念書 N 分鐘」→ timer study。"
    "Spotify 相關或無法對應時回 unknown。句子："
)


def playlist_hint():
    """Real track names so the LLM picks a word that exists in music/."""
    exts = {".mp3", ".wav", ".ogg"}
    names = [p.stem for p in sorted((ROOT / "music").glob("*"))
             if p.suffix.lower() in exts]
    return "、".join(names[:20]) or "（清單為空）"


def api_key():
    key = os.getenv("GEMINI_API_KEY")
    if not key and (ROOT / "geminivoiceapi.txt").exists():
        key = (ROOT / "geminivoiceapi.txt").read_text(encoding="utf-8").strip()
    return key


def classify(text, timeout=8):
    """text -> raw intent dict from Gemini, or None if disabled/failed."""
    key = api_key()
    if os.getenv("LLM_PROVIDER", "gemini") != "gemini" or not key:
        return None
    body = {
        "contents": [{"parts": [{"text": PROMPT.replace(
            "如 Chopin、Moonlight、Waltz", "只能從這些檔名挑字：" + playlist_hint())
            + text[:200]}]}],
        "generationConfig": {"responseMimeType": "application/json",
                             "responseSchema": SCHEMA, "temperature": 0},
    }
    # free tier returns 429/503 at times: one retry on a second model
    models = [os.getenv("LLM_MODEL", "gemini-flash-lite-latest"),
              "gemini-3.5-flash-lite"]
    for model in models:
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.load(r)
            return json.loads(out["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as e:
            print(f"[LLM] {model} unavailable:", type(e).__name__, flush=True)
    return None
