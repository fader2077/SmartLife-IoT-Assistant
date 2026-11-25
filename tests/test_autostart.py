"""Offline autostart test (temp folder instead of the real Startup folder).
Run: py tests\\test_autostart.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import autostart

tmp = Path(tempfile.mkdtemp()) / "Startup"
assert "未安裝" in autostart.status(tmp)
f = autostart.install(tmp)
body = f.read_text("utf-8")
assert f.name == "SmartLife.vbs" and 'CreateObject("WScript.Shell")' in body
assert "py -u start_all.py" in body and ", 0, False" in body          # hidden, async
assert '""' in body and str(autostart.ROOT) in body                  # quoted path
assert "已安裝" in autostart.status(tmp)
assert autostart.remove(tmp) and not f.exists() and not autostart.remove(tmp)
print("test_autostart: PASS")
