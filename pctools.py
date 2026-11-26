"""PCAgent helper tools (Windows): everything that changes something on the
computer previews first and acts only with an explicit confirm.

  clean      pip cache / Temp (files older than 1 day) / Recycle Bin / test
             -> preview sizes; "<target>:confirm" really frees the space
             (like Windows Storage Sense, but only on request)
  limit      daily distraction limit per keyword (PC_DISTRACT_LIMIT minutes);
             over the limit -> one notice per day, and with
             PC_LIMIT_ACTION=close_tab Ctrl+W on that browser tab
             (only while that tab is the foreground window)
  focus      study workspace: minimize chat / game windows (PC_FOCUS_HIDE),
             "off" restores only the windows it minimized (like Windows
             Focus sessions / Cold Turkey, without blocking)
  downloads  duplicate files (same size + SHA-256) and old installers in
             Downloads; "confirm" moves duplicates to the Recycle Bin
             (undoable, never a permanent delete)
  startup    programs that start with Windows (registry Run keys + Startup
             folders), read-only, like Task Manager's Startup tab

"test" targets only touch pc_test/ (a sandbox for live tests).
"""

import ctypes
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import smart_timer as st
import summary

ACTIONS = {"clean", "limit", "focus", "downloads", "startup", "ls", "cd"}
LIMIT_MIN = int(os.getenv("PC_DISTRACT_LIMIT", 30))          # per keyword, 0 = off
LIMIT_ACTION = os.getenv("PC_LIMIT_ACTION", "notify")        # notify | close_tab
FOCUS_HIDE = [w.strip().lower() for w in os.getenv(
    "PC_FOCUS_HIDE", "discord.exe,line.exe,steam.exe,steamwebhelper.exe,"
    "telegram.exe,messenger.exe,whatsapp.exe").split(",") if w.strip()]
TEST_TITLE = "smartlife-test-window"
BROWSERS = {"msedge.exe", "chrome.exe", "firefox.exe", "brave.exe", "opera.exe"}
INSTALLER = {".exe", ".msi", ".iso", ".zip", ".7z", ".rar"}
OLD_DAYS = 30
DUP_MIN = 2**20                                   # ignore duplicates < 1 MB
TEMP_AGE = 86400
TEMP_SKIP = {"claude"}                            # live session scratch dirs


def size(b):
    return f"{b / 2**30:.1f} GB" if b >= 2**30 else f"{b / 2**20:.0f} MB"


def test_dir():
    p = Path(st.DATA) / "pc_test"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _files(path, min_age=0, now=None):
    """[(path, bytes)] below path; min_age = only files untouched that long."""
    now = now or time.time()
    out = []
    for root, dirs, files in os.walk(path):
        if Path(root) == Path(path):
            dirs[:] = [d for d in dirs if d.lower() not in TEMP_SKIP]
        for f in files:
            p = os.path.join(root, f)
            try:
                s = os.lstat(p)
            except OSError:
                continue
            if now - s.st_mtime >= min_age:
                out.append((p, s.st_size))
    return out


# ---------- clean ----------

def _recycle_bin():
    import pc
    return pc.recycle_bin()


def clean_targets():
    """{target: (label, path or None, min_age)}"""
    ev = os.path.expandvars
    return {"pip": ("pip 快取", ev(r"%LOCALAPPDATA%\pip\cache"), 0),
            "temp": ("暫存檔 Temp（超過 1 天沒動）", ev("%TEMP%"), TEMP_AGE),
            "recycle": ("資源回收筒", None, 0),
            "test": ("測試資料夾 pc_test", str(test_dir()), 0)}


def clean_measure(target):
    label, path, age = clean_targets()[target]
    if path is None:
        b, n = _recycle_bin()
        return label, b, n
    files = _files(path, age) if os.path.isdir(path) else []
    return label, sum(b for _, b in files), len(files)


def _remove(files):
    freed = 0
    for p, b in files:
        try:
            os.remove(p)
            freed += b
        except OSError:                           # in use / no permission: skip
            pass
    return freed


def clean(value):
    target, _, confirm = str(value or "").partition(":")
    if target not in clean_targets():
        return "可清理的項目：pip、temp、recycle（資源回收筒）、test（測試資料夾）。"
    label, b, n = clean_measure(target)
    if confirm != "confirm":
        return (f"🧹 預覽：{label} {size(b)}（{n} 個項目）。這次沒有刪除任何東西；"
                f"確定要清除請用 /pc_clean target:{target} confirm:True。")
    if n == 0:
        return f"🧹 {label} 已經是空的。"
    _, path, age = clean_targets()[target]
    if target == "recycle":
        # SHERB_NOCONFIRMATION | NOPROGRESSUI | NOSOUND
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7)
    elif target == "pip":
        subprocess.run([sys.executable, "-m", "pip", "cache", "purge"],
                       capture_output=True, timeout=600)
    else:
        _remove(_files(path, age))
    _, after, left = clean_measure(target)
    return (f"🧹 已清除 {label}：釋放 {size(max(0, b - after))}"
            + (f"，{left} 個項目使用中而略過。" if left else "。"))


# ---------- distraction daily limit ----------

def over_limit(rows, limit_min, sent):
    """rows = summary.distractions(day); -> words newly over the limit."""
    if limit_min <= 0:
        return []
    return [w for w, s in rows if s >= limit_min * 60 and w not in sent]


def _sent(day):
    try:
        v = json.loads(summary.kv_get("limit_sent") or "{}")
    except ValueError:
        v = {}
    return set(v.get("words", [])) if v.get("day") == day else set()


def limit_events(s):
    """Called by PCAgent on each heartbeat; -> [(kind, text)]."""
    day = datetime.now().strftime("%Y-%m-%d")
    sent = _sent(day)
    words = over_limit(summary.distractions(day), LIMIT_MIN, sent)
    out = []
    for w in words:
        text = f"⏰ 今天「{w}」已超過 {LIMIT_MIN} 分鐘的上限。"
        if LIMIT_ACTION == "close_tab" and close_tab(w):
            text += "已關閉目前這個分頁。"
        else:
            text += "休息一下或回到正事吧。"
        out.append(("pc_limit", text))
    if words:
        summary.kv_set("limit_sent", json.dumps({"day": day,
                                                 "words": sorted(sent | set(words))}))
    return out


def _foreground():
    import pc
    return pc.foreground()


def close_tab(word):
    """Ctrl+W, only if a browser window whose title has `word` is in front
    (checked again right before the keys, so another window is never hit)."""
    app, title = _foreground()
    if app.lower() not in BROWSERS or word.lower() not in title.lower():
        return False
    try:
        import desktop
        desktop.snapshot(ctypes.windll.user32.GetForegroundWindow(), "tab_" + word)
    except Exception as e:                        # never blocks the close
        print("[PC Snapshot]", repr(e), flush=True)
    k = ctypes.windll.user32.keybd_event
    k(0x11, 0, 0, 0)                              # Ctrl down
    k(0x57, 0, 0, 0)                              # W down
    k(0x57, 0, 2, 0)                              # W up
    k(0x11, 0, 2, 0)                              # Ctrl up
    return True


def limit_report():
    day = datetime.now().strftime("%Y-%m-%d")
    rows = summary.distractions(day)
    if LIMIT_MIN <= 0:
        head = "⏰ 分心每日上限：關閉（PC_DISTRACT_LIMIT=0）。"
    else:
        head = (f"⏰ 分心每日上限：每個項目 {LIMIT_MIN} 分鐘；超過時"
                + ("關閉該分頁並提醒。" if LIMIT_ACTION == "close_tab" else "提醒一次。"))
    if not rows:
        return head + "今天還沒有分心紀錄。"
    return head + "今天：" + "、".join(
        f"{w} {s / 60:.0f}/{LIMIT_MIN} 分" + ("（已超過）" if s >= LIMIT_MIN * 60 else "")
        for w, s in rows[:6]) + "。"


# ---------- focus workspace ----------

_WNDENUM = None
_hidden = []                                      # hwnds this module minimized


def windows():
    """[(hwnd, exe, title)] for visible, titled, not-minimized windows."""
    global _WNDENUM
    import psutil
    u = ctypes.windll.user32
    _WNDENUM = _WNDENUM or ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p,
                                              ctypes.c_void_p)
    found = []

    def cb(hwnd, _):
        n = u.GetWindowTextLengthW(hwnd)
        if u.IsWindowVisible(hwnd) and n and not u.IsIconic(hwnd):
            buf = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(hwnd, buf, n + 1)
            pid = ctypes.c_uint32()
            u.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
            try:
                found.append((hwnd, psutil.Process(pid.value).name(), buf.value))
            except psutil.Error:
                pass
        return True
    u.EnumWindows(_WNDENUM(cb), 0)
    return found


def matches(exe, title, words):
    exe, title = exe.lower(), title.lower()
    return any(w == exe or (not w.endswith(".exe") and w in title) for w in words)


def focus(value):
    u = ctypes.windll.user32
    if value == "off":
        n = 0
        for h in _hidden:
            if u.IsWindow(ctypes.c_void_p(h)) and u.IsIconic(ctypes.c_void_p(h)):
                u.ShowWindow(ctypes.c_void_p(h), 9)          # SW_RESTORE
                n += 1
        _hidden.clear()
        return f"📖 讀書工作區關閉，還原 {n} 個視窗。"
    words = [TEST_TITLE] if value == "test" else FOCUS_HIDE
    hits = [(h, exe) for h, exe, t in windows() if matches(exe, t, words)]
    for h, _ in hits:
        u.ShowWindow(ctypes.c_void_p(h), 6)                  # SW_MINIMIZE
        _hidden.append(h)
    names = sorted({exe.removesuffix(".exe") for _, exe in hits})
    return (f"📖 讀書工作區開啟：最小化 {len(hits)} 個視窗"
            + (f"（{'、'.join(names)}）" if names else "") +
            "，沒有關閉任何程式。/pc_focus off 還原。")


# ---------- downloads ----------

def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def downloads_scan(path, now=None):
    """{"dups": [(keep, [duplicates], bytes each)], "old": [(name, bytes, days)]}"""
    now = now or time.time()
    by_size = {}
    old = []
    for p in Path(path).iterdir():                # top level only, like a person would
        try:
            if not p.is_file():
                continue
            s = p.stat()
        except OSError:
            continue
        if s.st_size >= DUP_MIN:
            by_size.setdefault(s.st_size, []).append((s.st_mtime, str(p)))
        if p.suffix.lower() in INSTALLER and s.st_size >= 10 * 2**20 and \
                now - s.st_mtime >= OLD_DAYS * 86400:
            old.append((p.name, s.st_size, (now - s.st_mtime) / 86400))
    dups = []
    for b, group in by_size.items():
        if len(group) < 2:
            continue
        by_hash = {}
        for mtime, p in sorted(group):            # oldest copy is kept
            try:
                by_hash.setdefault(_sha256(p), []).append(p)
            except OSError:
                pass
        dups += [(ps[0], ps[1:], b) for ps in by_hash.values() if len(ps) > 1]
    return {"dups": sorted(dups, key=lambda d: -d[2] * len(d[1])),
            "old": sorted(old, key=lambda o: -o[1])}


def to_recycle_bin(paths):
    """Move files to the Recycle Bin (SHFileOperationW + FOF_ALLOWUNDO)."""
    if not paths:
        return True

    class OP(ctypes.Structure):
        _fields_ = [("hwnd", ctypes.c_void_p), ("wFunc", ctypes.c_uint),
                    ("pFrom", ctypes.c_wchar_p), ("pTo", ctypes.c_wchar_p),
                    ("fFlags", ctypes.c_ushort), ("aborted", ctypes.c_int),
                    ("maps", ctypes.c_void_p), ("title", ctypes.c_wchar_p)]
    # FO_DELETE; FOF_SILENT | NOCONFIRMATION | ALLOWUNDO | NOERRORUI
    op = OP(None, 3, "\0".join(os.path.abspath(p) for p in paths) + "\0",
            None, 0x4 | 0x10 | 0x40 | 0x400, 0, None, None)
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0


def downloads(value):
    where, _, confirm = str(value or "").partition(":")
    if where not in ("", "test", "here"):
        where, confirm = "", where
    path = {"test": test_dir(), "here": cwd()}.get(where, Path.home() / "Downloads")
    info = downloads_scan(path)
    extra = sum(b * len(d) for _, d, b in info["dups"])
    if confirm == "confirm":
        moved = [p for _, ds, _ in info["dups"] for p in ds]
        ok = to_recycle_bin(moved)
        left = [p for p in moved if os.path.exists(p)]
        return (f"🗂️ 已把 {len(moved) - len(left)} 個重複檔移到資源回收筒"
                f"（{size(extra)}，可從回收筒還原）"
                + ("。" if ok and not left else f"；{len(left)} 個失敗。"))
    text = "🗂️ " + {"test": "測試資料夾", "here": str(path)}.get(where, "下載資料夾") + "："
    if info["dups"]:
        text += f"重複檔 {sum(len(d) for _, d, _ in info['dups'])} 個，共 {size(extra)}（" + \
            "、".join(f"{Path(k).name[:30]} ×{len(d) + 1}"
                      for k, d, _ in info["dups"][:4]) + "）"
    else:
        text += "沒有重複檔"
    if info["old"]:
        text += f"；超過 {OLD_DAYS} 天的安裝檔／壓縮檔：" + "、".join(
            f"{n[:30]} {size(b)}" for n, b, _ in info["old"][:5])
    return text + ("。這次沒有移動任何檔案；要把重複檔（保留最舊一份）移到資源回收筒，"
                   "請用 /pc_downloads confirm:True。" if info["dups"] else "。")


# ---------- ls / cd (read-only browsing for /pc_downloads here) ----------

def cwd():
    p = Path(summary.kv_get("pc_cwd") or Path.home())
    return p if p.is_dir() else Path.home()


def resolve(base, arg):
    arg = os.path.expandvars(os.path.expanduser(str(arg or "").strip().strip('"')))
    return Path(os.path.normpath(base / arg)) if arg else base


def cd(value):
    p = resolve(cwd(), value)
    if not p.is_dir():
        return f"📁 找不到資料夾：{p}"
    summary.kv_set("pc_cwd", str(p))
    return f"📁 目前資料夾：{p}\n" + ls("")


def ls(value, limit=30):
    p = resolve(cwd(), value)
    if not p.is_dir():
        return f"📁 找不到資料夾：{p}"
    rows = []
    try:
        for e in p.iterdir():
            try:
                rows.append((not e.is_dir(), e.name.lower(), e.name,
                             e.is_dir(), 0 if e.is_dir() else e.stat().st_size))
            except OSError:
                pass
    except OSError as e:
        return f"📁 無法讀取 {p}：{e.strerror}"
    rows.sort()
    shown = [("📁 " + n) if d else f"📄 {n}（{size(b)}）"
             for _, _, n, d, b in rows[:limit]]
    return (f"📂 {p}（{sum(r[3] for r in rows)} 個資料夾、"
            f"{sum(not r[3] for r in rows)} 個檔案，只讀）\n" + "\n".join(shown)
            + (f"\n…還有 {len(rows) - limit} 項" if len(rows) > limit else ""))


# ---------- startup apps ----------

def startup_items():
    """[(name, where)] from the Run keys and the two Startup folders."""
    import winreg
    out = []
    keys = [(winreg.HKEY_CURRENT_USER, "目前使用者"), (winreg.HKEY_LOCAL_MACHINE, "所有使用者")]
    for hive, where in keys:
        try:
            with winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                i = 0
                while True:
                    try:
                        out.append((winreg.EnumValue(k, i)[0], where))
                    except OSError:
                        break
                    i += 1
        except OSError:
            pass
    for folder, where in ((r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup",
                           "啟動資料夾"),
                          (r"%PROGRAMDATA%\Microsoft\Windows\Start Menu\Programs\StartUp",
                           "所有使用者啟動資料夾")):
        p = Path(os.path.expandvars(folder))
        if p.is_dir():
            out += [(f.stem, where) for f in p.iterdir()
                    if f.suffix.lower() in (".lnk", ".vbs", ".bat", ".cmd", ".exe")]
    return out


def startup():
    items = startup_items()
    if not items:
        return "🚀 沒有找到開機自動啟動的程式。"
    return (f"🚀 開機自動啟動 {len(items)} 個：" + "、".join(n for n, _ in items[:15]) +
            ("…" if len(items) > 15 else "") +
            "。只列出；不需要的可到 工作管理員 → 啟動應用程式 停用，會加快開機、省記憶體。")


def execute(action, value):
    if action == "clean":
        return clean(value)
    if action == "limit":
        return limit_report()
    if action == "focus":
        return focus(value if value in ("off", "test") else "on")
    if action == "downloads":
        return downloads(value)
    if action == "startup":
        return startup()
    if action == "ls":
        return ls(value)
    if action == "cd":
        return cd(value)
    return f"不支援的電腦指令：{action}"
