"""Desktop-pet status line (pure function; tkinter is imported but no window
is created). Run: py tests\\test_pet.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    import desktop_pet as pet
except ImportError as e:                 # headless image without tkinter / PIL
    print("test_pet: SKIP", e)
    sys.exit(0)

assert pet.status_line(None) == ""
assert pet.status_line({"timer": {"mode": "study", "remaining": 754}}) == "專注 12:34"
s = pet.status_line({"timer": {"mode": "break", "remaining": 65, "paused": True},
                     "pomodoro": {"k": 2, "n": 4}, "pose_score": 85})
assert s == "🍅2/4 休息 01:05（暫停）　姿勢 85", s
assert pet.status_line({"pose_score": 70, "pomodoro": {"k": 1, "n": 4}}) == "姿勢 70"
print("test_pet: PASS")
