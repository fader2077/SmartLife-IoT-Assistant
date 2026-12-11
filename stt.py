"""Local speech-to-text for the Dashboard question box (.venv-voice only).

Run by dashboard.py as a subprocess: stt.py <16 kHz mono wav> -> prints
{"text": "..."} as JSON. faster-whisper on the CPU; nothing is uploaded,
the audio file is the dashboard's temp file. (Not the cancelled voice
assistant: no wake word, no always-on microphone, only a recorded question.)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import speech

PROMPT = ("以下是繁體中文的問題。常見詞：天氣、下雨、降雨機率、溫度、濕度、氣象站、測站、屏東、恆春、"
          "比特幣、以太幣、股價、台積電、臺鐵、高鐵、車票、班次、電腦、CPU、記憶體、磁碟、待辦、計時。")


def transcribe(path):
    audio = speech.wav_to_array(Path(path).read_bytes())
    import numpy as np
    if float(np.abs(audio).max(initial=0)) < 0.01:
        return ""
    segments, _ = speech.load_model().transcribe(audio, language="zh", beam_size=1,
                                                 vad_filter=True, initial_prompt=PROMPT)
    return "".join(s.text for s in segments).strip()


if __name__ == "__main__":
    print(json.dumps({"text": transcribe(sys.argv[1])}, ensure_ascii=False))
