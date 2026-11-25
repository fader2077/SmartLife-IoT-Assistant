"""Start SmartLife automatically at Windows logon (no administrator needed).

  py tools\\autostart.py install   # put SmartLife.vbs in the user's Startup folder
  py tools\\autostart.py remove    # take it out again
  py tools\\autostart.py status

The .vbs runs `py -u start_all.py` hidden in the project folder and appends
its output to logs\\autostart.log (supervisor.out.log may be held open by a
manually started supervisor). start_all.py refuses to run a second
supervisor, so a manual start after logon is harmless.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STARTUP = Path(os.environ.get("APPDATA", "")) / \
    "Microsoft/Windows/Start Menu/Programs/Startup"
NAME = "SmartLife.vbs"


def script(root=ROOT):
    cmd = (f'cmd /c cd /d "{root}" && py -u start_all.py '
           f'>> "{root / "logs" / "autostart.log"}" 2>&1')
    # VBScript string: double the quotes; window style 0 = hidden
    return ('Set sh = CreateObject("WScript.Shell")\r\n'
            f'sh.Run "{cmd.replace(chr(34), chr(34) * 2)}", 0, False\r\n')


def install(folder=STARTUP):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / NAME).write_text(script(), encoding="utf-8")
    return folder / NAME


def remove(folder=STARTUP):
    f = folder / NAME
    if f.exists():
        f.unlink()
        return True
    return False


def status(folder=STARTUP):
    f = folder / NAME
    return f"已安裝：{f}" if f.exists() else "未安裝（登入時不會自動啟動）"


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "status"
    if action == "install":
        print("已安裝：", install())
    elif action == "remove":
        print("已移除" if remove() else "原本就沒有安裝")
    else:
        print(status())
