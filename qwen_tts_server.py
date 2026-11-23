"""Local Qwen3-TTS service (.venv-qwen, GPU). 127.0.0.1 only.

POST /tts {"text": "...", "persona": "normal|coach|keynote"} -> audio/wav
GET  /health

speech.py calls this first when TTS_PROVIDER=qwen and falls back to the
Windows system voices if it is down or slow.
Model: Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice (Apache-2.0). Voices are the
model's built-in speakers with style instructions; no real person is cloned.

Run: .venv-qwen\\Scripts\\python.exe qwen_tts_server.py
"""
import io
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

PERSONAS = {
    "normal": ("vivian", "溫柔、清楚、自然的語氣"),
    "coach": ("dylan", "熱血激昂、充滿力量的運動教練語氣，節奏有力"),
    "keynote": ("uncle_fu", "沉穩自信、從容的科技產品發表會主講語氣"),
}

print("loading Qwen3-TTS ...", flush=True)
t0 = time.time()
MODEL = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice", device_map="cuda:0",
    dtype=torch.bfloat16)
LOCK = Lock()          # one generation at a time on the GPU
print(f"ready in {time.time() - t0:.0f}s", flush=True)


def synth(text, persona):
    speaker, instruct = PERSONAS.get(persona, PERSONAS["normal"])
    with LOCK:
        wavs, sr = MODEL.generate_custom_voice(
            text=text, language="Chinese", speaker=speaker, instruct=instruct)
    buf = io.BytesIO()
    sf.write(buf, wavs[0], sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        ok = self.path == "/health"
        self.send_response(200 if ok else 404)
        self.end_headers()
        self.wfile.write(b"ok" if ok else b"")

    def do_POST(self):
        if self.path != "/tts":
            self.send_response(404)
            self.end_headers()
            return
        try:
            n = min(int(self.headers.get("Content-Length", 0)), 10000)
            req = json.loads(self.rfile.read(n))
            text = str(req["text"])[:300]
            t = time.time()
            data = synth(text, req.get("persona", "normal"))
            print(f"[TTS] {len(text)} chars {time.time() - t:.1f}s", flush=True)
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(repr(e).encode())
            return
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 5051), Handler).serve_forever()
