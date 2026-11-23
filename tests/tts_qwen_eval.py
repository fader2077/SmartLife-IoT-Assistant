"""Qwen3-TTS service check: latency + intelligibility (TTS -> STT -> intent).
Needs qwen_tts_server.py running. Run with .venv-voice:
    .venv-voice\\Scripts\\python.exe tests\\tts_qwen_eval.py
Appends a section to docs\\voice_eval.md and saves samples to
evidence\\tts_samples\\ (synthetic AI voices, labelled as such).
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import speech
import assistant

LINES = {"開始讀書二十五分鐘": "timer", "現在溫度多少": "weather",
         "燈光變藍色": "light", "播放蕭邦的歌": "music",
         "新增待辦寫期末報告": "todo_add", "晚安": "sleep"}
OUT = ROOT / "evidence" / "tts_samples"
OUT.mkdir(parents=True, exist_ok=True)
speech.load_model()

rows = []
for persona in ("normal", "coach", "keynote"):
    for text, want in LINES.items():
        t = time.time()
        wav = speech.synthesize_qwen(text, persona, timeout=120)
        dt = time.time() - t
        if wav is None:
            rows.append((persona, text, "—", "TTS 失敗", False))
            continue
        (OUT / f"qwen_{persona}_{want}.wav").write_bytes(wav)
        heard = speech.transcribe(speech.wav_to_array(wav))
        ok = assistant.parse(heard)["intent"] == want
        rows.append((persona, text, f"{dt:.1f}", heard, ok))
        print(persona, text, f"{dt:.1f}s", heard, ok, flush=True)

n_ok = sum(r[4] for r in rows)
md = ["", "## Qwen3-TTS（本機 GPU，1.7B CustomVoice）", "",
      f"意圖正確（Qwen 語音 → STT → 解析）：{n_ok}/{len(rows)}", "",
      "| 角色 | 原句 | 合成秒數 | STT 結果 | 意圖正確 |", "|---|---|---|---|---|"]
md += [f"| {p} | {t} | {d} | {h} | {'✓' if o else '✗'} |" for p, t, d, h, o in rows]
with open(ROOT / "docs" / "voice_eval.md", "a", encoding="utf-8") as f:
    f.write("\n".join(md) + "\n")
print(f"{n_ok}/{len(rows)}")
