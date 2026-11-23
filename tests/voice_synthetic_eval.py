"""Synthetic-speech evaluation of the voice pipeline (no microphone needed).

TTS (Windows zh-TW voices) -> optional noise -> faster-whisper STT ->
assistant.parse -> compare with the expected intent.
Results are for SYNTHETIC speech only, not real users.

Run: .venv-voice\\Scripts\\python.exe tests\\voice_synthetic_eval.py
Writes docs\\voice_eval.md
"""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import speech
import assistant

from test_assistant import cases  # same phrases and expected intents

VOICES = {"Yating": "normal", "Zhiwei": "coach", "Hanhan": None}
SNR_DB = 10
rng = np.random.default_rng(0)


def synth(text, voice):
    old = speech.PERSONAS.get("_eval")
    speech.PERSONAS["_eval"] = (voice, 1.0, "", "")
    try:
        return speech.wav_to_array(speech.synthesize(text, "_eval"))
    finally:
        speech.PERSONAS.pop("_eval", None) if old is None else None


def add_noise(a, snr_db):
    p = np.mean(a ** 2) or 1e-9
    return (a + rng.normal(0, np.sqrt(p / 10 ** (snr_db / 10)), a.shape)
            ).astype("float32")


def main():
    phrases = {t: w for t, w in cases.items() if t}
    rows, tally = [], {}
    speech.load_model()
    for voice in VOICES:
        for cond in ("clean", f"noise{SNR_DB}dB"):
            ok = 0
            t0 = time.time()
            for text, want in phrases.items():
                a = synth(text, voice)
                if cond != "clean":
                    a = add_noise(a, SNR_DB)
                heard = speech.transcribe(a)
                got = assistant.parse(heard)
                hit = got == want
                ok += hit
                if not hit:
                    rows.append((voice, cond, text, heard, got.get("intent")))
            tally[(voice, cond)] = (ok, len(phrases),
                                    (time.time() - t0) / len(phrases))
            print(voice, cond, f"{ok}/{len(phrases)}", flush=True)

    out = ["# 語音管線合成語音評估", "",
           "TTS 合成語音（非真人）→ faster-whisper small（CPU int8）→ assistant.parse，"
           "比對預期意圖與參數。", "",
           "| 聲線 | 條件 | 意圖完全正確 | 平均每句 STT+解析秒數 |",
           "|---|---|---|---|"]
    for (v, c), (ok, n, sec) in tally.items():
        out.append(f"| {v} | {c} | {ok}/{n}（{ok / n:.0%}） | {sec:.2f} |")
    out += ["", "## 失敗案例", "", "| 聲線 | 條件 | 原句 | STT 結果 | 解析意圖 |",
            "|---|---|---|---|---|"]
    out += [f"| {v} | {c} | {t} | {h} | {g} |" for v, c, t, h, g in rows] or \
           ["| — | — | 無 | — | — |"]
    (ROOT / "docs" / "voice_eval.md").write_text("\n".join(out) + "\n",
                                                encoding="utf-8")
    print("wrote docs/voice_eval.md")


if __name__ == "__main__":
    main()
