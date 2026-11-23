"""Generate short original demo tracks (synthesized tones) into music/.

Real music: put your own legally obtained .mp3/.wav/.ogg files in music/.
Run: py tools\\make_demo_music.py
"""
import math
import struct
import wave
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "music"
RATE = 22050
NOTES = {"C": 261.63, "D": 293.66, "E": 329.63, "F": 349.23,
         "G": 392.00, "A": 440.00, "B": 493.88, "c": 523.25, "-": 0}
TRACKS = {
    "01_demo_focus": "CEGcGECEGcGE" * 2,
    "02_demo_break": "GAGEDCDEGAGE" * 2,
    "03_demo_calm": "c-G-E-C-D-F-A-c-" * 1,
}


def render(melody, beat=0.4):
    frames = bytearray()
    for note in melody:
        f = NOTES[note]
        n = int(RATE * beat)
        for i in range(n):
            env = min(1, i / 400, (n - i) / 2000)  # soft attack/release
            v = 0.3 * env * math.sin(2 * math.pi * f * i / RATE) if f else 0
            frames += struct.pack("<h", int(v * 32767))
    return bytes(frames)


OUT.mkdir(exist_ok=True)
for name, melody in TRACKS.items():
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(render(melody))
    print("wrote", name)
