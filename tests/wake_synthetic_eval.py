"""Wake-word check on synthetic speech (no real user, no microphone).
Needs the local Qwen TTS service (qwen_tts_server.py) for the voices; falls
back to the Windows voice. Run with the voice venv:
    .venv-voice\\Scripts\\python.exe tests\\wake_synthetic_eval.py
Synthetic speech is not a real person: this checks the pipeline and gives a
rough false-trigger picture, not real-world accuracy.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import speech
import voice

WAKE = ["Hey Jarvis", "hey jarvis, turn on the light"]
OTHER = ["開燈", "現在溫度多少", "播放音樂", "我想休息一下", "Hello there"]


def pcm16(text, persona):
    wav = speech.synthesize_qwen(text, persona) or speech.synthesize(text)
    audio = speech.wav_to_array(wav)
    pad = np.zeros(speech.SAMPLE_RATE, dtype="float32")    # 1 s silence each side
    return (np.concatenate([pad, audio, pad]) * 32767).astype(np.int16)


model = voice.wake_model()
rows, hits, false = [], 0, 0
for persona in ("normal", "kobe", "jensen"):
    for text in WAKE + OTHER:
        model.reset()
        sc = voice.wake_score(model, pcm16(text, persona))
        fired = sc >= voice.WAKE_THRESHOLD
        if text in WAKE:
            hits += fired
        else:
            false += fired
        rows.append((persona, text, round(sc, 3), fired))
        print(f"{persona:7} {text:32} score={sc:.3f} {'HIT' if fired else '-'}",
              flush=True)

n_wake, n_other = 3 * len(WAKE), 3 * len(OTHER)
print(f"wake detected {hits}/{n_wake}, false triggers {false}/{n_other}")
