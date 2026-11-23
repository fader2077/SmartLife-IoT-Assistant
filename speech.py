"""Speech I/O for the VoiceAssistant DA (.venv-voice only).

TTS: Windows OneCore neural-free system voices via WinRT (offline):
     Yating (female), Zhiwei (male), Hanhan; WAV played with winsound.
STT: faster-whisper (local CPU) on push-to-talk microphone audio.
Nothing is uploaded; recordings live only in memory.
"""

import io
import os
import wave
import winsound

PERSONAS = {
    # name: (voice keyword, speaking rate, prefix, suffix)
    "normal": ("Yating", 1.0, "", ""),
    "coach": ("Zhiwei", 1.15, "聽好了！", "現在就動起來，別找藉口！"),
    "keynote": ("Zhiwei", 0.9, "各位，", "這就是今天最重要的一件事。"),
}

SAMPLE_RATE = 16000
_model = None


def style(text, persona):
    _, _, pre, post = PERSONAS.get(persona, PERSONAS["normal"])
    return f"{pre}{text}{post}"


def synthesize(text, persona="normal"):
    """Text -> WAV bytes using a Windows zh-TW system voice."""
    import asyncio
    from winrt.windows.media.speechsynthesis import SpeechSynthesizer
    from winrt.windows.storage.streams import DataReader

    keyword, rate, _, _ = PERSONAS.get(persona, PERSONAS["normal"])

    async def run():
        synth = SpeechSynthesizer()
        voices = [v for v in SpeechSynthesizer.all_voices
                  if keyword in v.display_name]
        if voices:
            synth.voice = voices[0]
        synth.options.speaking_rate = rate
        stream = await synth.synthesize_text_to_stream_async(text)
        reader = DataReader(stream.get_input_stream_at(0))
        await reader.load_async(stream.size)
        buf = bytearray(stream.size)
        reader.read_bytes(buf)
        return bytes(buf)

    return asyncio.run(run())


def synthesize_qwen(text, persona="normal", timeout=30):
    """Local Qwen3-TTS service (qwen_tts_server.py); None if unavailable."""
    import json
    import urllib.request
    req = urllib.request.Request(
        "http://127.0.0.1:5051/tts",
        data=json.dumps({"text": text, "persona": persona}).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception as e:
        print("[TTS] qwen unavailable, fallback to Windows voice:", repr(e),
              flush=True)
        return None


def chime():
    """Original two-tone notification sound, synthesized (no licence issues)."""
    import math
    import struct
    rate, out = 22050, bytearray()
    for freq, dur in ((880, 0.09), (1320, 0.14)):
        n = int(rate * dur)
        for i in range(n):
            env = min(1, i / 200, (n - i) / 600)
            out += struct.pack("<h", int(9000 * env *
                                         math.sin(2 * math.pi * freq * i / rate)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(out))
    return buf.getvalue()


def speak(text, persona="normal"):
    if os.getenv("TTS_CHIME", "1") == "1":
        winsound.PlaySound(chime(), winsound.SND_MEMORY)
    text = style(text, persona)
    data = None
    if os.getenv("TTS_PROVIDER", "qwen") == "qwen":
        data = synthesize_qwen(text, persona)
    winsound.PlaySound(data or synthesize(text, persona), winsound.SND_MEMORY)


def record(seconds, device=None):
    """Blocking microphone capture -> float32 mono numpy array."""
    import sounddevice as sd
    audio = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE,
                   channels=1, dtype="float32", device=device)
    sd.wait()
    return audio[:, 0]


def load_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(os.getenv("WHISPER_MODEL", "small"),
                              device="cpu", compute_type="int8")
    return _model


def transcribe(audio):
    """Local STT (zh). Returns '' for silence."""
    import numpy as np
    if float(np.abs(audio).max(initial=0)) < 0.01:
        return ""
    segments, _ = load_model().transcribe(
        audio, language="zh", beam_size=1, vad_filter=True,
        initial_prompt=("以下是繁體中文的智慧家庭語音指令，常用詞：開燈、關燈、亮度、"
                        "播放音樂、蕭邦、月光、下一首、音量、開始讀書、休息一下、"
                        "停止計時、新增待辦、我有什麼待辦、晚安、Spotify。"))
    return "".join(s.text for s in segments).strip()


def wav_to_array(data):
    """WAV bytes -> float32 16 kHz mono (for self-tests: TTS -> STT)."""
    import numpy as np
    with wave.open(io.BytesIO(data)) as w:
        rate, ch = w.getframerate(), w.getnchannels()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    pcm = pcm.reshape(-1, ch).mean(axis=1) / 32768.0
    idx = (np.arange(int(len(pcm) * SAMPLE_RATE / rate)) * rate
           / SAMPLE_RATE).astype(int)
    return pcm[idx].astype("float32")
