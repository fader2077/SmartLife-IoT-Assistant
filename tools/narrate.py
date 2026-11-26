"""Narration clips for the demo video (local Qwen3-TTS on the GPU, offline).

Run with the Qwen venv:
    .venv-qwen\\Scripts\\python.exe tools\\narrate.py lines.json out_dir
lines.json = ["caption text", ...]; writes out_dir/<sha1>.wav per line and
skips lines already there. Same model/speaker as qwen_tts_server.py
("vivian"); no real person's voice is cloned.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

# symbols the TTS reads badly
SAY = [("→", "，"), ("_314833008", ""), ("Bulb", "燈泡"), ("pcagent", "PC agent"), ("／", "、"), ("CO₂", "二氧化碳"), ("pc_test", "p c test"),
       ("Dashboard", "Dashboard "), ("%", "趴"), ("：", "，"), ("（", "，"), ("）", "，")]


def speakable(t):
    for a, b in SAY:
        t = t.replace(a, b)
    return re.sub(r"\s*，[\s，]*", "，", t).strip("，")


def key(t):
    return hashlib.sha1(t.encode("utf-8")).hexdigest()[:16]


if __name__ == "__main__":
    lines, out = json.loads(Path(sys.argv[1]).read_text("utf-8")), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    todo = [t for t in dict.fromkeys(lines) if t and not (out / f"{key(t)}.wav").exists()]
    if todo:
        import soundfile as sf
        import torch
        from qwen_tts import Qwen3TTSModel
        model = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
                                              device_map="cuda:0", dtype=torch.bfloat16)
        for i, t in enumerate(todo, 1):
            wavs, sr = model.generate_custom_voice(text=speakable(t), language="Chinese",
                                                   speaker="vivian", instruct="清楚、自然、有精神的產品導覽語氣")
            sf.write(out / f"{key(t)}.wav", wavs[0], sr, subtype="PCM_16")
            print(f"[{i}/{len(todo)}] {t}", flush=True)
    print("ok", len(lines))
