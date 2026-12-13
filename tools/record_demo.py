"""Record the SmartLife Desktop demo video (no personal windows on screen).

A separate headless Edge (Playwright) shows only the IoTtalk project page, the
local Dashboard and a fresh IoTtalk Bulb web page, so browser tabs,
notifications, Discord and other apps never appear. Captions are drawn inside
the page. The project password is read from pass.txt in code and typed while
the page is covered; it is never shown or printed.

Final video (1920x900):
  left         = Dashboard (every tab, every feature)
  right top    = the REAL IoTtalk Bulb web DA (opened by this script, bound to
                 the project's Bulb block for the recording, then the previous
                 binding is restored) + the assistant pet card (same sprite and
                 subtitles as the desktop pet)
  right bottom = the Dashboard's Discord message log (what the bot really posted)

Nothing personal is changed: deletes only happen in pc_test/ (filled with
copies first), window actions only touch two test windows this script opens,
Spotify / system volume are only read, the demo todo is removed at the end.

Narration: every caption is also spoken. tools/narrate.py (local Qwen3-TTS on
the GPU, no cloud) makes one clip per caption before recording; cap() waits
for the previous clip to finish, so voice and caption never overlap, and the
clips are laid on one audio track at the moment their caption appeared.

Run (docs venv has Playwright):
    .venv-docs\\Scripts\\python.exe tools\\record_demo.py
Output: docs\\SmartLife_Demo_<YYYYMMDD_HHMM>.mp4 = desktop part + the pre-recorded
pose clip docs\\SmartLife_Pose_Live.mp4 (always joined; earlier videos are kept)
"""
import array
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from narrate import key
# dated names: a new recording never overwrites an earlier one
STAMP = time.strftime("%Y%m%d_%H%M")
# the desktop part is only an intermediate file: the video handed over is always
# FULL = desktop part + the pre-recorded real-person pose clip (user, 2026-12-11)
OUT = Path(tempfile.gettempdir()) / f"smartlife_desktop_{STAMP}.mp4"
# real-person pose recording (record_demo.py pose webcam); when it exists the
# full demo skips the demo-clip pose part and FULL = OUT + this video
POSE_LIVE = ROOT / "docs" / "SmartLife_Pose_Live.mp4"
FULL = ROOT / "docs" / f"SmartLife_Demo_{STAMP}.mp4"          # git-ignored: has the user's face
# voice question: Windows zh-TW speech fed to the browser as its microphone
VOICE_Q = "戶外測站現在幾度？"
MIC = Path(tempfile.gettempdir()) / "smartlife_mic.wav"
MASCOT = Path(tempfile.gettempdir()) / "smartlife_mascot.png"   # original drawing for the card upload
ADMIN_KEYS = ("gacha", "gacha_admin", "gacha_custom")             # restored after the demo
W, H = 1440, 900
DASH = "http://127.0.0.1:5000/"
SHOTS = ROOT / "evidence" / "desktop_shots"
# folder listings / startup programs are personal: blur them (pc_test sandbox stays visible)
# song titles too: Discord log lines, the Desktop Controller line, the overview Spotify tile
PRIVACY_JS = """() => setInterval(() => {
  document.querySelectorAll('#events li, #dlog li, #mtext, #funtext')
    .forEach(li => { li.style.filter = /^(?![\\s\\S]*pc_test)[\\s\\S]*(📂|📁|🚀 開機|🎵|Spotify：|C: 已用|可清理|使用電腦 [0-9.]+ 小時)/u.test(li.textContent) ? 'blur(6px)' : ''; });
  document.querySelectorAll('#media').forEach(e => { e.style.filter = 'blur(8px)'; });
  document.querySelectorAll('div, span').forEach(e => { if (!e.childElementCount && e.textContent.trim() === 'Spotify')
    e.parentElement.style.filter = 'blur(8px)'; });
}, 300)"""


def shot(page, title, name):
    """Screenshot of one Dashboard card (section whose heading contains title)."""
    SHOTS.mkdir(parents=True, exist_ok=True)
    sec = (page.locator(title) if title.startswith("#") else
           page.locator("section.mod", has=page.locator("h2", has_text=title))).first
    sec.scroll_into_view_if_needed()
    page.evaluate("() => { const c = document.getElementById('__cap'); if (c) c.style.visibility = 'hidden'; }")
    page.wait_for_timeout(1600)                     # let the highlight outline fade
    sec.screenshot(path=str(SHOTS / f"{name}.png"))
    page.evaluate("() => { const c = document.getElementById('__cap'); if (c) c.style.visibility = ''; }")


CAPTION_JS = """t => {
  let c = document.getElementById('__cap');
  if (!c) { c = document.createElement('div'); c.id = '__cap';
    c.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:2147483647;' +
      'background:rgba(10,20,25,.88);color:#fff;font:600 26px "Microsoft JhengHei",sans-serif;' +
      'padding:12px 26px;border-radius:10px;max-width:86%;text-align:center;pointer-events:none';
    document.body.appendChild(c); }
  c.textContent = t; c.style.display = t ? 'block' : 'none';
}"""
# classgui's page has 30 Join slots (.map-block) and draws a Join only in the slot
# matching its index, so Joins 31-54 exist on the server but get no line. Add slots
# in this page only and let the GUI's own reload_all_data() draw every Join.
MORE_JOINS_JS = r"""n => {
  const col = document.querySelector('.map-column'), tpl = col.querySelector('.map-block');
  for (let i = col.querySelectorAll('.map-block').length; i < n; i++) {
    const b = tpl.cloneNode(true); b.removeAttribute('name'); b.classList.remove('connected');
    const l = b.querySelector('label'), im = b.querySelector('img');
    l.setAttribute('name', i); l.textContent = 'Join ' + (i + 1); l.classList.add('hidden-flag');
    im.setAttribute('name', i); im.classList.add('hidden-flag');
    col.appendChild(b);
  }
  reload_all_data();
  return col.querySelectorAll('.map-block.connected').length;
}"""
COVER_JS = """on => {
  let c = document.getElementById('__cover');
  if (!c) { c = document.createElement('div'); c.id = '__cover';
    c.style.cssText = 'position:fixed;inset:0;z-index:2147483646;background:#0e1a1f;color:#e6edf0;pointer-events:none;' +
      'display:flex;align-items:center;justify-content:center;font:600 30px "Microsoft JhengHei",sans-serif';
    c.textContent = '開啟 IoTtalk Project（輸入專案密碼中，畫面遮蔽）';
    document.documentElement.appendChild(c); }
  c.style.display = on ? 'flex' : 'none';
}"""
MARK_JS = """el => { el.scrollIntoView({block: 'center'});
  el.style.outline = '4px solid #f2a541'; el.style.outlineOffset = '3px';
  setTimeout(() => { el.style.outline = ''; }, 1500); }"""


# ---- narration ----
VOICE = Path(tempfile.gettempdir()) / "smartlife_narration"     # clip cache
QWEN = ROOT / ".venv-qwen" / "Scripts" / "python.exe"
SPOKEN = []                    # (seconds into the main video, wav path)
CLOCK = {"t0": 0.0, "free": 0.0}


def lines_to_say():
    """Every literal caption / card narration in this file (ast, not regex)."""
    out = []
    for n in ast.walk(ast.parse(Path(__file__).read_text("utf-8"))):
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") in ("cap", "card"):
            if n.func.id == "cap" and len(n.args) > 1 and isinstance(n.args[1], ast.Constant):
                out.append(n.args[1].value)
            out += [k.value.value for k in n.keywords if k.arg == "say" and isinstance(k.value, ast.Constant)]
    return [t for t in out if t]


def voice(page, text):
    """Speak `text` now: wait for the previous clip to end, then log this one.
    text=None only waits."""
    wait = CLOCK["free"] - time.time()
    if wait > 0:
        page.wait_for_timeout(int(wait * 1000))
    f = VOICE / f"{key(text)}.wav" if text else None
    if not f or not f.exists():
        return
    with wave.open(str(f)) as w:
        dur = w.getnframes() / w.getframerate()
    SPOKEN.append((time.time() - CLOCK["t0"], f))
    CLOCK["free"] = time.time() + dur + 0.35


def soundtrack(path, length):
    """All clips on one mono track (they never overlap: voice() waits)."""
    rate, track = None, None
    for at, f in SPOKEN:
        with wave.open(str(f)) as w:
            if track is None:
                rate = w.getframerate()
                track = array.array("h", bytes(2 * int((length + 5) * rate)))
            clip = array.array("h", w.readframes(w.getnframes()))
        i = int(at * rate)
        track[i:i + len(clip)] = clip[:max(0, len(track) - i)]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate or 24000)
        w.writeframes(track.tobytes() if track else b"")


def card(page, title, lines, seconds=4, say=""):
    body = "".join(f"<p>{x}</p>" for x in lines)
    page.set_content(f"""<html><body style="margin:0;height:100vh;display:flex;flex-direction:column;
      justify-content:center;align-items:center;background:#0e1a1f;color:#e6edf0;
      font-family:'Microsoft JhengHei',sans-serif"><h1 style="font-size:56px;color:#f2a541;margin:0 0 24px">
      {title}</h1><div style="font-size:26px;line-height:1.6;text-align:center">{body}</div></body></html>""")
    if say:
        voice(page, say)
    page.wait_for_timeout(seconds * 1000)
    voice(page, None)                       # just wait for the speech to end


def cap(page, text, seconds=0):
    voice(page, text or None)               # empty caption: wait for the voice first
    page.evaluate(CAPTION_JS, text)
    if seconds:
        page.wait_for_timeout(seconds * 1000)


def press(page, name, wait=4, nth=0):
    b = page.get_by_role("button", name=name, exact=True).nth(nth)
    b.evaluate(MARK_JS)
    page.wait_for_timeout(900)
    b.click()
    page.wait_for_timeout(int(wait * 1000))


def send(page, intent, wait=5):
    """A Dashboard action without a button (same POST /api/action)."""
    page.evaluate("i => act(i)", intent)
    page.wait_for_timeout(int(wait * 1000))


def tab(page, name, seconds=1.2):
    page.click(f"#tab-{name}")
    page.wait_for_timeout(int(seconds * 1000))


def show(page, selector, seconds=3):
    page.locator(selector).first.evaluate(MARK_JS)
    page.wait_for_timeout(int(seconds * 1000))


def py(code):
    subprocess.run(["py", "-c", code], cwd=ROOT, check=True)


def iottalk(page):
    page.goto("https://classgui.iottalk.tw/connection")
    page.wait_for_timeout(2000)
    page.evaluate(COVER_JS, True)
    cap(page, "登入 IoTtalk 專案，輸入密碼時畫面先遮住")
    page.get_by_text("Select a project", exact=True).click()
    page.get_by_text("SmartLife_314833008", exact=True).click()
    page.wait_for_timeout(1000)                  # dialog checks the project first
    pw = (ROOT / "pass.txt").read_text("utf-8-sig").splitlines()[0].strip()
    page.get_by_role("dialog").get_by_role("textbox").press_sequentially(pw, delay=40)
    del pw
    page.get_by_role("button", name="OK").click()
    page.wait_for_timeout(5000)
    if page.get_by_text("Password wrong").is_visible():
        raise SystemExit("IoTtalk login failed; the cover stays on, video discarded")
    print("joins drawn:", page.evaluate(MORE_JOINS_JS, 60), flush=True)
    page.wait_for_timeout(1500)
    page.evaluate(COVER_JS, False)
    cap(page, "IoTtalk Project SmartLife_314833008：左邊 IDF、右邊 ODF，中間是 Join", 6)
    cap(page, "電腦本身（pcagent）、計時器、音樂、FunHub、行情、情境都是 IoTtalk 裝置", 0)
    for name in ("pcagent314833008", "funhub314833008", "scenecontroller314833008"):
        # device names live in input boxes (value), not in text nodes
        page.evaluate("""n => [...document.querySelectorAll('input')].filter(i => i.value === n)
          .forEach(i => { i.scrollIntoView({block: 'center'}); i.style.outline = '4px solid #f2a541'; i.style.outlineOffset = '3px';
                          setTimeout(() => { i.style.outline = ''; }, 2500); })""", name)
        page.wait_for_timeout(2500)
    cap(page, "", 0)
    for y in (0.45, 1.0):                         # the lower half: Joins 31-54
        page.evaluate("f => window.scrollTo({top: f * document.body.scrollHeight, behavior: 'smooth'})", y)
        page.wait_for_timeout(1500)
        if y == 1.0:
            cap(page, "下半部：自動化、遙控器、跨組 SmartLifeLink、戶外測站、PowerMeter，Join 31 到 54", 5)
    cap(page, "", 0)
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.evaluate("() => window.scrollTo(0, 0)")
    page.screenshot(path=str(SHOTS / "00_iottalk_project.png"), full_page=True)
    page.evaluate("""n => [...document.querySelectorAll('input')].filter(i => i.value.endsWith(n))
      .forEach(i => i.scrollIntoView({block: 'center'}))""", ".Bulb")
    cap(page, "Bulb 方塊綁定到右上角這個 Bulb 網頁；Join 2/3 把 Discord 顏色、亮度送過去", 6)


TEST_WINDOWS = """import tkinter as tk
r = tk.Tk(); r.title('smartlife-test-window-a'); r.geometry('360x200+60+60')
tk.Label(r, text='SmartLife 測試視窗 A', font=('Microsoft JhengHei', 16)).pack(expand=True)
w = tk.Toplevel(r); w.title('smartlife-test-window-b'); w.geometry('360x200+460+60')
tk.Label(w, text='SmartLife 測試視窗 B', font=('Microsoft JhengHei', 16)).pack(expand=True)
r.after(900000, r.destroy); r.mainloop()"""


def sandbox():
    """Fill pc_test/ (the only folder the demo deletes in) with copies:
    two duplicate pairs and one loose file."""
    d = ROOT / "pc_test"
    d.mkdir(exist_ok=True)
    for f in d.iterdir():
        if f.is_file():
            f.unlink()
    text = "SmartLife Desktop 測試檔\n" * 200
    (d / "期末報告_草稿.txt").write_text(text, "utf-8")
    (d / "期末報告_草稿 (1).txt").write_text(text, "utf-8")
    photo = bytes(range(256)) * 8192                 # 2 MB: dedupe ignores files under 1 MB
    (d / "demo_photo.bin").write_bytes(photo)
    (d / "demo_photo - 複製.bin").write_bytes(photo)
    (d / "demo_video.bin").write_bytes(photo * 2)
    (d / "demo_video (1).bin").write_bytes(photo * 2)
    (d / "notes.md").write_text("# 測試筆記\n", "utf-8")
    return d


def pose(page):
    """PoseMonitor with the open-licence demo clip (43 s, not the user) and a
    snapshot: Discord attachment + SQLite pose_photos, shown on the card."""
    tab(page, "pc")
    sec = page.locator("section.mod", has=page.locator("h2", has_text="姿態監測")).first
    sec.scroll_into_view_if_needed()
    cap(page, "姿態辨識：開源授權人物的示範影片（不是本人），MediaPipe 在本機推論")
    t = time.time()
    press(page, "示範影片", 5)
    cap(page, "命令經 IoTtalk 送到 PoseMonitor；先校準，再判斷低頭、轉頭、離席、姿勢與分數")
    show(page, "#pose", 4)
    # the clip has a person for ~33 s, then 10 s of black: photograph early
    cap(page, "拍照：原圖加骨架圖，經 IoTtalk 傳到 Discord，同時存進後端 SQLite")
    press(page, "拍照", 8)
    show(page, "#pose_photo", 4)
    cap(page, "照片編號就是 SQLite pose_photos 的列；Dashboard 直接從資料庫讀出來")
    show(page, "#pose_photo", 3)
    cap(page, "低頭超過 8 秒、肩膀傾斜：PoseMonitor IDF → IoTtalk → Discord 提醒")
    show(page, "#pose", 5)
    cap(page, "人離開畫面再回來：離席與回座事件，影片播完自動停止並釋放攝影機")
    page.wait_for_timeout(int(max(0, 52 - (time.time() - t)) * 1000))   # clip end + delivery
    show(page, "#pose", 4)
    print("pose section", round(time.time() - t), "s", flush=True)
    shot(page, "姿態監測", "06c_pose")
    cap(page, "")


def wait_pose(page, word, since, timeout):
    """Wait until a pose event containing `word` (created after `since`)
    reached the Dashboard; returns True if it came in time."""
    end = time.time() + timeout
    while time.time() < end:
        evs = page.evaluate("() => fetch('/api/state').then(r => r.json()).then(s => s.events)")
        if any(e["source"] == "pose" and e["time"] > since and word in e["text"] for e in evs):
            page.wait_for_timeout(1500)
            return True
        page.wait_for_timeout(1000)
    print("pose: no", word, "within", timeout, "s", flush=True)
    return False


def pose_live(page):
    """The real person in front of the webcam. Each caption is the cue for
    the person (the browser runs headed in this mode); the next step starts
    when the matching event came back through IoTtalk."""
    tab(page, "pc")
    sec = page.locator("section.mod", has=page.locator("h2", has_text="姿態監測")).first
    sec.scroll_into_view_if_needed()
    cap(page, "姿態辨識（本人實拍）：Webcam 影像只在本機用 MediaPipe 推論")
    t = time.time()
    cap(page, "請坐正、看螢幕：前幾秒用來校準正常坐姿")
    press(page, "啟動", 2)
    wait_pose(page, "校準完成", t, 40)
    show(page, "#pose", 2)
    cap(page, "請低頭看手機，維持 10 秒")
    wait_pose(page, "低頭提醒", t, 40)
    show(page, "#pose", 2)
    cap(page, "抬頭看螢幕，比個手勢：現在拍照，經 IoTtalk 傳 Discord 並存進 SQLite")
    page.wait_for_timeout(2500)
    press(page, "拍照", 1)
    wait_pose(page, "姿態快照", t, 30)
    show(page, "#pose_photo", 4)
    cap(page, "請把頭轉向旁邊，維持 10 秒")
    wait_pose(page, "視線提醒", t, 40)
    show(page, "#pose", 2)
    cap(page, "請歪一邊肩膀、或頭往前傾，維持 5 秒")
    wait_pose(page, "姿勢提醒", t, 40)
    show(page, "#pose", 2)
    cap(page, "請離開座位，走出鏡頭")
    wait_pose(page, "離席", t, 60)
    show(page, "#pose", 2)
    cap(page, "請回到座位")
    wait_pose(page, "回座", t, 60)
    show(page, "#pose", 3)
    cap(page, "停止監測，攝影機立即釋放")
    press(page, "停止並釋放攝影機", 2)
    wait_pose(page, "已停止", t, 20)
    show(page, "#pose", 3)
    shot(page, "姿態監測", "06c_pose_live")
    cap(page, "")
    print("pose live section", round(time.time() - t), "s", flush=True)


# full load on every core for 60 s: one plain busy process per core (multiprocessing
# cannot spawn from `python -c` on Windows); each ends by itself
LOAD_CODE = "import time\nt = time.time() + 60\nwhile time.time() < t: pass"


def rows(page, n, limit=40):
    """Wait until the station comparison table has n rows (Join 50 arrived)."""
    for _ in range(limit):
        if page.locator("#stcompare tbody tr").count() == n:
            return
        page.wait_for_timeout(1000)
    print("station rows not", n, flush=True)


def info_text(page):
    return page.evaluate("() => fetch('/api/state').then(r => r.json()).then(s => s.info_text || '')")


def wait_info(page, before, want, limit=150):
    """Wait for a new InfoHub answer (through Join 29) containing `want`."""
    for _ in range(limit):
        t = info_text(page)
        if t != before and want in t:
            return
        page.wait_for_timeout(1000)
    print("no answer with", want, flush=True)


def power_ts():
    import sqlite3
    with sqlite3.connect(ROOT / "smartlife.db") as db:
        return db.execute("SELECT max(ts) FROM power").fetchone()[0]


def chats(since=0):
    return {c["id"] for c in json.loads(urllib.request.urlopen(DASH + "api/chats", timeout=10).read()) if c["created"] >= since}


def chat_reply(page, n, limit=150):
    """Wait until the open chat shows n finished answers, then for the typing to end."""
    try:
        page.wait_for_function(f"() => document.querySelectorAll('#chatmsgs .answer').length >= {n}", timeout=limit * 1000)
    except Exception:
        print("no chat answer", n, flush=True)
    page.wait_for_timeout(3000)


def chat_send(page, text):
    page.locator("#chatq").fill(text)
    page.locator("#chatsend").evaluate(MARK_JS)
    page.wait_for_timeout(700)
    page.click("#chatsend")


def ai(page):
    start = time.time()
    try:
        tab(page, "ai", 2)
        cap(page, "打開控制台第一頁就是 AI 助理：像 ChatGPT 的聊天介面，每個問題都經 IoTtalk 送到 InfoHub")
        page.click("#chatnew")                         # the user's own chats stay; the demo starts a new one
        page.wait_for_timeout(1500)
        show(page, "#chatwelcome", 3)
        chat_send(page, "比特幣現在多少？")
        cap(page, "送出後看得到走到哪一步：TimerCommand-I、Join 28、InfoHub 查資料、Join 29 回傳")
        chat_reply(page, 1)
        cap(page, "答案下面標出用了哪個工具、哪個模型、AI 花幾秒、IoTtalk 來回幾秒")
        show(page, "#chatmsgs .chip", 4)
        cap(page, "接著問「那以太幣呢？」：它記得在聊幣價，而且會重新查工具，不會自己編數字")
        chat_send(page, "那以太幣呢？")
        chat_reply(page, 2)
        show(page, "#chatmsgs .chip >> nth=-1", 4)
        cap(page, "語音提問：用 Windows 中文語音念出問題，當作麥克風輸入（模擬錄音）")
        page.locator("#chatmic").evaluate(MARK_JS)
        page.click("#chatmic")
        with wave.open(str(MIC)) as w:                 # the question is heard in the video too
            dur = w.getnframes() / w.getframerate() - 4  # minus the trailing silence
        SPOKEN.append((time.time() - CLOCK["t0"], MIC))
        page.wait_for_timeout(int((dur + 1) * 1000))
        page.click("#chatmic")
        CLOCK["free"] = time.time() + 0.3
        cap(page, "本機 faster-whisper 轉成文字，音檔立刻刪除，再一樣經 IoTtalk 問 AI")
        chat_reply(page, 3, 200)
        show(page, "#chatmsgs .answer >> nth=-1", 5)
        cap(page, "自動排程：打「每 3 小時告訴我比特幣價格」就建立排程，左下角列出來")
        chat_send(page, "每3小時告訴我比特幣價格")
        chat_reply(page, 4)
        page.wait_for_function(r"() => /#\d/.test(document.getElementById('chatjobs').textContent)", timeout=20000)
        show(page, "#chatjobs", 4)
        cap(page, "示範：讓排程馬上到期，排程執行緒經 IoTtalk 再問一次 AI，答案貼到 Discord")
        before_info = info_text(page)
        py("import smart_timer as st, time\n"
           "with st.database() as db:\n"
           "    db.execute('UPDATE agent_jobs SET next_at = ? WHERE id = (SELECT max(id) FROM agent_jobs)', (time.time() - 1,))")
        wait_info(page, before_info, "⏰ 排程", 200)
        page.wait_for_timeout(3000)
        cap(page, "取消排程：按排程旁邊的叉叉，等於在聊天裡說「取消排程」")
        x = page.locator("#chatjobs button").last      # the newest = the one made above
        x.evaluate(MARK_JS)
        x.click()
        chat_reply(page, 5)
        cap(page, "新對話：每段對話分開記，按範例就能問電腦狀況")
        page.locator("#chatnew").evaluate(MARK_JS)
        page.click("#chatnew")
        page.wait_for_timeout(1500)
        ex = page.locator("#chatwelcome .ex", has_text="我電腦現在狀況如何")
        ex.evaluate(MARK_JS)
        page.wait_for_timeout(700)
        ex.click()
        chat_reply(page, 1)
        show(page, "#chatlist", 3)
        shot(page, "#aichat", "12b_ai")
    finally:
        for cid in chats(start):                   # demo chats are not left in the user's list
            urllib.request.urlopen(urllib.request.Request(DASH + "api/chats", json.dumps({"id": cid, "delete": True}).encode(),
                                                          {"Content-Type": "application/json"}), timeout=10)


MASCOT_CODE = r"""
import sys
from PIL import Image, ImageDraw
im = Image.new('RGBA', (600, 800), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
d.rounded_rectangle((150, 380, 450, 720), 60, fill=(70, 130, 220))           # body
d.rounded_rectangle((120, 120, 480, 420), 80, fill=(235, 240, 245))          # head
d.rounded_rectangle((170, 200, 430, 340), 50, fill=(30, 40, 60))             # face screen
for x in (235, 365): d.ellipse((x - 28, 240, x + 28, 296), fill=(90, 230, 200))
d.line((300, 120, 300, 60), fill=(235, 240, 245), width=14); d.ellipse((276, 30, 324, 78), fill=(242, 165, 65))
d.ellipse((255, 470, 345, 560), fill=(242, 165, 65))                         # chest light
im.save(sys.argv[1])
"""


def prepare_media():
    """Synthetic microphone question and an original drawing for the card upload."""
    raw = MIC.with_suffix(".raw.wav")
    subprocess.run([str(ROOT / ".venv-voice" / "Scripts" / "python.exe"), "-c",
                    f"import speech, sys; open(sys.argv[1], 'wb').write(speech.synthesize({VOICE_Q!r}))", str(raw)],
                   cwd=ROOT, check=True)
    subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
                    "-ar", "24000", "-ac", "1", "-af", "adelay=300,apad=pad_dur=4", str(MIC)], check=True)
    subprocess.run(["py", "-c", MASCOT_CODE, str(MASCOT)], cwd=ROOT, check=True)


def keep_state(path, restore=False):
    """Gacha data and the station choice as they were before the demo."""
    if not restore:
        py("import json, sys, summary\n"
           f"json.dump({{k: summary.kv_get(k) for k in {ADMIN_KEYS!r}}}, open(r'{path}', 'w', encoding='utf-8'))")
        shutil.copy(ROOT / "hsinchuws314833008" / "station.json", path.with_suffix(".station.json"))
        return
    py("import json, summary\n"
       f"[summary.kv_set(k, v or '') for k, v in json.load(open(r'{path}', encoding='utf-8')).items()]")
    st = json.loads(path.with_suffix(".station.json").read_text("utf-8"))
    urllib.request.urlopen(urllib.request.Request(DASH + "api/station", json.dumps({"compare": st["compare"]}).encode(),
                            {"Content-Type": "application/json"}), timeout=20)


def dashboard(page, windows):
    page.goto(DASH)                                  # no hash: the page opens on the AI chat
    page.evaluate(PRIVACY_JS)
    # the pose card shows the latest snapshot (the user's face): blurred here,
    # the real-person part is only in FULL (not committed)
    page.add_style_tag(content="#pose_photo { visibility: hidden; }")   # even blurred, a face is a face
    page.wait_for_timeout(3500)
    ai(page)
    tab(page, "overview", 2)
    cap(page, "Dashboard 用 React 加 Tailwind CSS 重寫：卡片依序亮起，背景光點是資料封包", 5)
    cap(page, "右上：真實 IoTtalk Bulb 網頁與桌面寵物；右下：bot 實際貼到 Discord 的訊息", 5)
    show(page, ".flow", 3)
    cap(page, "")
    page.screenshot(path=str(SHOTS / "01_dashboard_top.png"))

    # ---------- 生活 ----------
    tab(page, "life")
    cap(page, "Bulb：選顏色 → DiscordBridge → IoTtalk Join → Bulb 網頁變色")
    for color in ("blue", "red"):
        page.locator(f"#swatches button[title={color}]").evaluate(MARK_JS)
        page.wait_for_timeout(700)
        page.locator(f"#swatches button[title={color}]").click()
        page.wait_for_timeout(4500)
    cap(page, "亮度 50%、關燈、開燈")
    page.locator("#bri").fill("50")
    press(page, "設定亮度", 4)
    press(page, "關燈", 4)
    press(page, "開燈", 4)
    shot(page, "燈泡", "02_bulb")

    cap(page, "M2 氣象站：遠端 M2 的溫溼度與 CO₂、24 小時走勢（不是這個房間）")
    show(page, "#temp", 3)
    show(page, "#wxh", 3)
    cap(page, "M2 卡片下方是 IoTtalk 端運算：Join 30 判斷降雨、Join 31 算溫差")
    show(page, "#iotfx", 3)
    cap(page, "Join 37 把 M2 溫度、濕度、CO₂ 三個輸入合在一起，在 IoTtalk 算出舒適度")
    show(page, "#iotfx", 4)
    cap(page, "戶外氣象站：氣象署 876 個測站，依縣市、鄉鎮、測站下拉選，經 IoTtalk Join 46 切換")
    page.locator("#stcounty").scroll_into_view_if_needed()
    press(page, "清除比較", 2)
    rows(page, 1)
    page.select_option("#stcounty", "屏東縣")
    page.wait_for_timeout(900)
    page.select_option("#sttown", "屏東市")
    page.select_option("#ststation", "C2R170")
    press(page, "設為主站", 3)
    cap(page, "加入比較：恆春、墾丁，最多 3 站，每次選擇都經 IoTtalk 送到測站裝置")
    page.select_option("#sttown", "恆春鎮")
    for sid, n in (("467590", 2), ("C0R690", 3)):
        page.select_option("#ststation", sid)
        press(page, "加入比較", 2)
        rows(page, n)                                 # wait for Join 50 before the next one
    cap(page, "比較表與 24 小時溫度圖由 Join 50 送來，主站名稱走 Join 48")
    show(page, "#stcompare", 4)
    show(page, "#stchart", 4)
    cap(page, "Join 49 用 variant 模式：10 分鐘內變化 2 度以上才通知，剛切換測站不算")
    show(page, "#hsinchu", 4)
    cap(page, "Join 42：M2 CO₂ 加戶外溫濕度與天氣，在 IoTtalk 判斷要不要開窗")
    show(page, "#iotfx", 4)
    shot(page, "M2", "03_m2")

    cap(page, "SmartTimer 讀書模式：開始計時，Bulb 自動變藍")
    page.locator("#min").fill("1")
    press(page, "讀書模式", 6)
    show(page, "#timer", 2)
    cap(page, "暫停、繼續、休息 5 分（Bulb 變綠）、停止")
    press(page, "暫停", 4)
    press(page, "繼續", 4)
    press(page, "休息 5 分", 6)
    shot(page, "專注計時器", "04_timer")
    press(page, "停止", 4)

    cap(page, "待辦：新增一筆（Demo 結束時刪除）")
    page.locator("#todo").fill("Demo 測試待辦：整理期末報告")
    press(page, "新增", 5)
    show(page, "#todos", 2)

    cap(page, "MusicPlayer：本機播放器播放自己產生的測試音樂，再換歌、暫停、停止")
    press(page, "播放", 5)
    show(page, "#music", 2)
    press(page, "下一首", 4)
    press(page, "暫停播放", 4)
    press(page, "停止播放", 4)
    shot(page, "本機音樂", "05_music")

    cap(page, "SmartScene：一個按鈕控制計時、Bulb、音量、視窗、音樂與通知（先預覽）")
    page.check("#scenedry")
    press(page, "讀書", 5)
    show(page, "#scenetext", 3)
    press(page, "睡前", 5)
    show(page, "#scenetext", 3)
    page.uncheck("#scenedry")
    cap(page, "執行「休息模式」：SceneController → IoTtalk → 計時、Bulb 變綠、Windows 通知")
    press(page, "休息", 7)
    show(page, "#scenetext", 3)
    cap(page, "工作區：把兩個測試視窗排成左右各半（只動測試視窗）")
    send(page, {"intent": "scene", "action": "workspace", "value": "test"}, 6)
    show(page, "#scenetext", 3)
    shot(page, "生活情境", "05b_scene")
    press(page, "停止", 3)

    # ---------- 電腦 ----------
    tab(page, "pc")
    cap(page, "PC Monitor：CPU／記憶體儀表、今日專注分數、很久沒用的程式、近 7 天時數")
    show(page, ".gauges", 3)
    press(page, "今日使用", 5)
    press(page, "網路", 5)
    press(page, "磁碟空間", 5)
    cap(page, "系統體檢（含 Windows Defender，只讀）、今日總結、分心上限")
    press(page, "系統體檢", 7)
    press(page, "今日總結", 6)
    press(page, "分心上限", 5)
    shot(page, "這台電腦", "06_pc")
    cap(page, "LifeAnalytics：電腦時間依開發、瀏覽器、溝通、娛樂分類")
    press(page, "近 7 天分類圖", 6)
    show(page, "#lifeimg", 3)
    shot(page, "生活紀錄", "06b_life")
    cap(page, "PowerMeter：顯卡用 nvidia-smi 實測，加上 CPU 用量估算，算出整台電腦的瓦數")
    page.locator("#pmeter").scroll_into_view_if_needed()
    show(page, "#pbar", 4)
    cap(page, "瓦數和台電累進電價一起送進 IoTtalk，Join 53 的函式算出每小時電費")
    show(page, "#piot", 4)
    cap(page, "示範：讓 CPU 全速跑一分鐘，Join 54 用 variant 模式抓到耗電暴增")
    last = power_ts()                              # start right after a sample, so one whole
    while power_ts() == last:                      # interval is under load (a jump split over
        page.wait_for_timeout(500)                 # two samples stays under 150 W each)
    load = [subprocess.Popen([sys.executable, "-c", LOAD_CODE]) for _ in range(os.cpu_count() or 4)]
    page.wait_for_function("() => /Join 54（variant）兩次量測間 \\+/.test(document.getElementById('piot').textContent)",
                           timeout=120000)
    show(page, "#piot", 4)
    [x.wait() for x in load]
    cap(page, "用電報告經 IoTtalk Join 51、52 回到 Discord：今天、本月、整月預估")
    press(page, "用電報告", 6)
    cap(page, "各程式耗電：CPU 依使用比例、顯卡依 Windows 的 GPU 計數器分攤；每週一自動送週報")
    show(page, "#papps", 4)
    press(page, "上週週報", 6)
    shot(page, "用電與電費", "06c_power")
    if not POSE_LIVE.exists():
        pose(page)
        tab(page, "pc")

    cap(page, "桌面控制：讀取 Windows 媒體工作階段（Spotify）與系統音量，不改動")
    press(page, "正在播放", 5)
    show(page, "#media", 2)
    send(page, {"intent": "pc", "action": "volume", "value": "status"}, 5)
    cap(page, "專注：只最小化測試視窗，再還原")
    send(page, {"intent": "pc", "action": "focus", "value": "test"}, 5)
    press(page, "還原視窗", 5)
    cap(page, "Windows 通知")
    send(page, {"intent": "pc", "action": "notify", "value": "SmartLife Demo：這是一則測試通知"}, 5)
    windows.kill()                                # test windows done
    shot(page, "桌面控制", "07_desktop")

    cap(page, "清理預覽：pip 快取、暫存檔（只計算，不刪）")
    press(page, "pip 快取", 5)
    press(page, "Temp", 5)
    cap(page, "測試資料夾 pc_test：列出檔案、找重複檔")
    page.locator("#cdpath").fill(str(ROOT / "pc_test"))
    press(page, "列出", 5)
    send(page, {"intent": "pc", "action": "downloads", "value": "test"}, 6)
    cap(page, "確認後才動手：重複檔移到資源回收筒（只在 pc_test）")
    send(page, {"intent": "pc", "action": "downloads", "value": "test:confirm"}, 6)
    cap(page, "清空 pc_test 測試資料夾（真的刪除，只限沙盒）")
    send(page, {"intent": "pc", "action": "clean", "value": "test:confirm"}, 6)
    press(page, "列出", 5)

    # ---------- 娛樂 ----------
    tab(page, "fun")
    cap(page, "FunHub：每日塔羅，牌的顏色送到 Bulb")
    send(page, {"intent": "fun", "action": "tarot", "value": "daily:bulb"}, 6)
    show(page, "#funimg", 3)
    cap(page, "三張牌、星座運勢（官方連結）、貓咪")
    press(page, "三張牌", 6)
    page.select_option("#sign", "獅子")
    press(page, "星座運勢", 5)
    press(page, "貓咪", 6)
    show(page, "#funimg", 3)
    cap(page, "幸運色 → IoTtalk → Bulb")
    press(page, "幸運色 → Bulb", 6)
    cap(page, "梗圖產生器")
    page.locator("#mtop").fill("期末專題 Demo")
    page.locator("#mbot").fill("IoTtalk 全部接好了")
    press(page, "產生梗圖", 6)
    show(page, "#funimg", 3)

    cap(page, "學習扭蛋：讀完書發抽卡券、單抽，保底和卡池由 FunHub 計算")
    py("import smart_timer as st\n"
       "with st.database() as db:\n"
       "    ch = db.execute(\"SELECT channel FROM timer_commands WHERE channel != '' "
       "ORDER BY created DESC LIMIT 1\").fetchone()[0]\n"
       "st.submit('reward', ch, target='fun')")
    page.wait_for_timeout(2500)
    page.select_option("#grule", "wuwa")
    press(page, "單抽", 4)
    show(page, "#funimg", 1.5)
    page.locator("#gachapool").scroll_into_view_if_needed()
    show(page, "#gachapool", 1.5)
    cap(page, "星鐵、鳴潮：InfoHub 讀官方 YouTube 頻道的最新影片")
    page.locator("#games").scroll_into_view_if_needed()
    press(page, "崩壞：星穹鐵道 官方最新影片", 7)
    show(page, "#games table", 3)
    cap(page, "抽卡規劃：輸入目前保底和星聲，算出拿到限定角色的機率和還差多少")
    page.select_option("#game", "wuwa")
    page.locator("#gpity").fill("20")
    page.locator("#gcur").fill("3200")
    page.locator("#gtk").fill("2")
    press(page, "算機率", 7)
    show(page, "#games table", 4)
    cap(page, "每日問答（Open Trivia DB）：出題、作答")
    press(page, "今日題目", 6)
    show(page, "#quiz", 3)
    press(page, "A", 5)
    shot(page, "FunHub", "08_funhub")

    # ---------- 行情 ----------
    tab(page, "market")
    cap(page, "MarketWatch：幣安即時價格（預設 BTC）")
    press(page, "查價", 6)
    cap(page, "幣安全市場：成交額排行、漲跌幅前 5（不含穩定幣）")
    press(page, "全市場排行", 6)
    cap(page, "BTC 24 小時走勢圖")
    press(page, "24 小時走勢", 7)
    show(page, "#mimg", 3)
    cap(page, "股市：台積電 2330 股價與 30 天走勢")
    press(page, "股價", 6)
    press(page, "30 天走勢", 7)
    show(page, "#mimg", 3)
    shot(page, "幣安", "09_market")
    cap(page, "價格警示：列出已設定的警示（觸發時 Discord＋Windows 通知）")
    press(page, "列出警示", 5)

    # ---------- 資訊 ----------
    tab(page, "info")
    cap(page, "InfoHub：新的 IoTtalk 裝置，查天氣、地震、匯率、新聞、臺鐵、高鐵、公車")
    page.select_option("#wcounty", "臺北市")
    page.wait_for_timeout(1500)
    page.locator("#wdist").fill("大安區")
    press(page, "查天氣", 6)
    show(page, "#inforesult",2)
    press(page, "最新地震", 6)
    cap(page, "匯率與新聞：幣別、車站、股票代號都有下拉選單，也可以自己輸入")
    press(page, "查匯率", 6)
    press(page, "科技", 6)
    cap(page, "交通部 TDX：臺鐵、高鐵班次與公車預估到站")
    page.locator("#ttime").fill("18:00")
    press(page, "查班次", 6)
    page.select_option("#tmode", "hsr")
    page.locator("#tto").fill("左營")
    press(page, "查班次", 6)
    cap(page, "可以查別天；高鐵每一班都有標準、商務的剩餘座位等級，臺鐵不公開座位")
    page.locator("#tdate").fill(time.strftime("%Y-%m-%d", time.localtime(time.time() + 86400)))
    page.locator("#ttime").fill("08:00")
    press(page, "查班次", 8)
    show(page, "#infotable", 4)
    press(page, "查公車", 6)
    cap(page, "演唱會：文化部藝文開放資料加 KKTIX，依時間排序，點名稱到官方售票頁")
    page.locator("#ckw").fill("演唱會")
    press(page, "查演唱會", 8)
    show(page, "#infotable", 4)
    cap(page, "訂票只開官方網站，系統不代訂，因為要驗證碼、身分證和付款")
    show(page, "a.btn", 3)
    shot(page, "查詢結果", "12_info")

    # ---------- IoTtalk ----------
    tab(page, "iot", 4)
    cap(page, "IoTtalk 分頁：專案真實接線圖，橘色虛線是正在傳資料的 Join")
    show(page, "#iotmap", 4)
    cap(page, "Bulb 實際收到：從 IoTtalk Monitor 讀 Color-O，不是 Dashboard 自己記的狀態")
    show(page, "#iotbulb", 3)
    cap(page, "Join 即時數值：輸入經過 IoTtalk 函式後送到輸出")
    show(page, ".livetab", 4)
    cap(page, "虛擬遙控器：IoTtalk 官方 Remote_control 的旋鈕與開關，Join 39 控制亮度與音量")
    show(page, "section.mod:has(h2:has-text('虛擬遙控器'))", 4)
    cap(page, "跨組介接 SmartLifeLink：公開的 IDF／ODF，別組在自己的專案加 Join 就能接")
    show(page, "section.mod:has(h2:has-text('跨組介接'))", 4)
    cap(page, "Simulation 示範：開啟模擬，只驅動沒綁定的 SimPanel 方塊")
    page.click("#simbtn")
    page.wait_for_timeout(9000)
    cap(page, "Step 一次送一個隨機顏色：Join 32 送到右上的 Bulb 網頁")
    page.wait_for_timeout(9000)
    cap(page, "輸入降雨 80%：Join 33 的函式判定要帶傘，Discord 收到模擬提醒")
    for _ in range(40):                           # wait for the demo to finish
        if page.locator("#simbtn").is_enabled():
            break
        page.wait_for_timeout(1000)
    cap(page, "關閉 Simulation，真實資料恢復，Bulb 回到原本顏色", 4)
    shot(page, "Simulation", "13_sim")
    cap(page, "專案快照：整個 IoTtalk 設定存進 Git，每天 5 點 20 分自動比對有沒有被改掉")
    show(page, "#driftbtn", 4)
    shot(page, "設定快照", "13b_drift")

    # ---------- 自動化 ----------
    tab(page, "auto", 3)
    cap(page, "自動化：每 15 秒把情境送到 IoTtalk，由 Join 34 的函式判斷哪些規則成立")
    show(page, "#autostate", 3)
    show(page, "#rulelist", 3)
    cap(page, "情境快照裡有舒適度、CO₂ 趨勢、30 分鐘後的預測和異常程度，可以先預防")
    show(page, "#ctxtab", 5)
    cap(page, "用一句中文建立規則，不靠 AI，看不懂的部分會直接說")
    page.locator("#rsentence").fill("如果濕度超過 95 就提醒我開除濕機")
    press(page, "理解", 3)
    show(page, "#rconds", 3)
    press(page, "儲存規則", 4)
    show(page, "#rulelist", 3)
    cap(page, "規則觸發時，Discord 通知附按鈕：停止這次流程、暫停規則、停用規則，按下也經過 IoTtalk", 3)
    cap(page, "多步驟流程示範：每一步經 IoTtalk 送出，等裝置回應才走下一步")
    press(page, "執行", 4)
    cap(page, "右上 Bulb 變藍綠、慢慢變暗；天氣經 InfoHub 回來；計時 12 秒後等到結束事件")
    running = page.locator("#runs .run.running")
    running.first.wait_for(timeout=20000)         # the run shows up once IoTtalk delivered the command
    for _ in range(80):                           # then wait for it to finish (about 45 s)
        if not running.count():
            break
        page.wait_for_timeout(1000)
    cap(page, "十一步全部完成，Bulb 還原成原本的顏色", 4)
    shot(page, "自動化流程", "14_auto")
    py("import automation as au; "
       "[au.set_rule(r['id'], delete=True) for r in au.rules() if r['name'].startswith('濕度超過 95')]")

    # ---------- 流程設計 ----------
    tab(page, "flows", 2)
    cap(page, "流程設計：自己組流程，每一步只能從安全的裝置動作清單挑，存好可以給規則用")
    page.locator("#myflows button", has_text="編輯").first.click()
    page.wait_for_timeout(1500)
    show(page, "#fsteps", 4)
    cap(page, "執行自訂流程：經 IoTtalk Join 35 送到 AutoEngine，一步一步回報")
    page.locator("#myflows button", has_text="執行").first.evaluate(MARK_JS)
    page.locator("#myflows button", has_text="執行").first.click()
    page.wait_for_timeout(25000)
    cap(page, "習慣建議：從近 28 天的讀書和環境紀錄找出固定時段，一鍵變成規則")
    show(page, "#habits", 5)
    shot(page, "流程編輯器", "14b_flows")

    # ---------- 設定 ----------
    tab(page, "settings", 2)
    cap(page, "設定：住家地區、回家車次、常搭公車、安靜時段、音樂，用下拉選單選，存檔馬上生效")
    show(page, "#s-county", 3)
    cap(page, "主題可切換淺色、深色")
    press(page, "淺色", 3)
    press(page, "深色", 3)
    press(page, "跟隨系統", 2)
    shot(page, "生活設定", "15_settings")

    # ---------- 紀錄 ----------
    tab(page, "logs")
    cap(page, "文字指令：規則解析優先（不靠 AI）")
    page.locator("#say").fill("現在溫度多少")
    press(page, "送出", 7)
    cap(page, "紀錄：bot 實際貼到 Discord 的訊息、經 IoTtalk 回來的裝置事件", 5)
    cap(page, "網頁安全：參數化 SQL 防注入、CSP 擋 XSS、檢查來源防 CSRF，只聽本機", 3)
    shot(page, "Discord 訊息紀錄", "11_discord")
    shot(page, "系統事件紀錄", "11_events")
    tab(page, "overview")
    shot(page, "IoTtalk 資料流", "10_devices")

    # ---------- 收尾 ----------
    tab(page, "life")
    # no real 睡前模式 here: it also turns the screen off after 30 s (preview shown above)
    cap(page, "還原：燈光白色 100%，刪除 Demo 待辦")
    page.locator("#swatches button[title=white]").click()
    page.wait_for_timeout(2500)
    page.locator("#bri").fill("100")
    press(page, "設定亮度", 4)
    py("import smart_timer as st\n"
       "with st.database() as db:\n"
       "    db.execute(\"DELETE FROM todos WHERE title LIKE 'Demo 測試待辦%'\")")
    page.wait_for_timeout(3000)
    cap(page, "")


# the assistant card alone: same sprite and subtitle as the desktop pet
# (the desktop window itself is transparent, so a screen grab would show
# whatever personal window sits behind it)
PET_CSS = """header, nav, #alerts, #offline, #bg, main > section:not(#overview),
  #overview > section:not(:nth-child(2)), #overview h2, #petState { display: none !important; }
body { height: auto !important; overflow: hidden !important; background: #141413 !important; }
main [role=tabpanel] { margin: 0 !important; padding: 0 !important; display: block !important; }
.mod { padding: 10px !important; background: none !important; border: 0 !important; box-shadow: none !important; }
.mod::before { display: none; }
.assistant { grid-template-columns: 1fr !important; justify-items: center; gap: 4px !important; }
#say_bubble { font-size: 14px !important; min-height: 0 !important; order: -1; }
#say_bubble::before { display: none; }
.assistant > div:last-child { order: -1; width: 100%; }"""


SIDE_CSS = """header, nav, #alerts, #offline, #bg, main > section:not(#logs), #logs > section:not(:first-child)
  { display: none !important; }
body { height: auto !important; overflow: visible !important; }
main [role=tabpanel] { margin: 0 !important; padding: 0 !important; display: block !important; }
.mod { padding: 14px 16px !important; border-radius: 0 !important; box-shadow: none !important; }
.scroll { max-height: none !important; overflow: visible !important; }
ul.plain li { font-size: 13px !important; }"""


def bind_bulb(name):
    """Bind the project's Bulb block to `name`; returns the previous name."""
    r = subprocess.run(["py", "iottalk_rebind.py", "--bulb", name], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if r.returncode:                                       # e.g. that Bulb page is closed: bind it again by hand
        print("could not bind Bulb", name, flush=True)
        return None
    out = r.stdout
    prev = out.strip().removeprefix("previous:").strip()
    return None if prev in ("", "None") else prev            # nothing was bound before


def main():
    only_pose = sys.argv[1:2] == ["pose"]
    live = "webcam" in sys.argv[2:]       # the real person; browser shown so captions are cues
    out = (ROOT / "docs" / ("SmartLife_Pose_Live.mp4" if live else "SmartLife_Pose_Record.mp4")
           if only_pose else OUT)
    tmp = Path(tempfile.mkdtemp())
    ff = shutil.which("ffmpeg") or "ffmpeg"
    lines = tmp / "lines.json"
    lines.write_text(json.dumps(lines_to_say(), ensure_ascii=False), "utf-8")
    subprocess.run([str(QWEN), str(ROOT / "tools" / "narrate.py"), str(lines), str(VOICE)],
                   cwd=ROOT, check=True)
    sandbox()
    prepare_media()
    keep = tmp / "keep.json"
    keep_state(keep)
    windows = subprocess.Popen([sys.executable, "-c", "pass" if only_pose else TEST_WINDOWS],
                               cwd=ROOT)   # one process: kill() closes it
    previous = None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel="msedge", headless=not live, args=[
                "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                f"--use-file-for-fake-audio-capture={MIC}"])
            rec = lambda w, h, sub: b.new_context(viewport={"width": w, "height": h}, locale="zh-TW",
                                                  record_video_dir=str(tmp / sub),
                                                  record_video_size={"width": w, "height": h})
            t_bulb = time.time()
            bulb_ctx = rec(480, 420, "bulb")
            bulb = bulb_ctx.new_page()
            bulb.goto("https://class.iottalk.tw/da/Bulb/")
            bulb.wait_for_timeout(5000)
            previous = bind_bulb(bulb.title())
            side_ctx = rec(480, 640, "side")
            t_pet = time.time()
            pet_ctx = rec(240, 220, "pet")
            t_main = time.time()
            ctx = rec(W, H, "main")
            ctx.grant_permissions(["microphone"], origin=DASH.rstrip("/"))
            CLOCK["t0"] = time.time()
            pet = pet_ctx.new_page()
            pet.goto(DASH + "#/overview")
            pet.add_style_tag(content=PET_CSS)
            side = side_ctx.new_page()
            side.goto(DASH + "#/logs")
            side.add_style_tag(content=SIDE_CSS)
            side.evaluate(PRIVACY_JS)
            page = ctx.new_page()
            page.goto("about:blank")              # first frame at full size (card was drawn at 1/4)
            page.wait_for_timeout(800)
            if live:
                page.bring_to_front()
            card(page, "SmartLife Desktop", ["基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統",
                                             "Discord／Dashboard → IoTtalk → 電腦、Bulb、計時器、音樂、FunHub、行情、情境"], 2,
                 say="SmartLife Desktop，基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統。")
            if only_pose:
                page.goto(DASH + "#/overview")
                page.evaluate(PRIVACY_JS)
                page.wait_for_timeout(3000)
                pose_live(page) if live else pose(page)
                card(page, "姿態辨識 Demo 結束", ["影像只在本機推論；只有按「拍照」才傳 Discord、存 SQLite",
                                              "本人實拍（Webcam）" if live else
                                              "示範人物：Wikimedia Commons 公有領域影片（CDC）"], 3,
                     say="姿態辨識示範結束。影像只在本機推論，只有按拍照才會上傳。")
            else:
                iottalk(page)
                dashboard(page, windows)
                card(page, "Demo 結束", ["所有操作都經過 IoTtalk IDF → Join → ODF",
                                     "刪除只在 pc_test 測試資料夾；視窗只動測試視窗",
                                     "需要本人示範：Discord 指令畫面、鎖定電腦、關螢幕、關閉程式、",
                                     "Spotify 換歌與音量、睡前模式（會關螢幕）、真的清理 C 槽",
                                     "姿態辨識：接在後面的本人實拍片段",
                                     "實體燈泡需要硬體（IoTtalk Bulb 是網頁燈泡）",
                                     "規則由 IoTtalk Join 34 判斷；舒適度由 Join 37 計算",
                                     "戶外測站切換與比較走 Join 46–50；AI 助理與排程走 Join 28／29",
                                     "抽卡資料在 Demo 結束後還原"], 3,
                   say="Demo 結束。所有操作都經過 IoTtalk。刪除只在測試資料夾，視窗只動測試視窗。")
            voice(page, None)
            videos = [x.video.path() for x in (page, bulb, side, pet)]
            for c in (ctx, bulb_ctx, side_ctx, pet_ctx):
                c.close()
            b.close()
    finally:
        windows.kill()
        keep_state(keep, restore=True)
        if previous:
            bind_bulb(previous)                       # back to the user's own Bulb page
    main_v, bulb_v, side_v, pet_v = videos
    out.parent.mkdir(exist_ok=True)
    font = "C\\:/Windows/Fonts/msjhbd.ttc"
    label = lambda t: (f"drawtext=fontfile='{font}':text='{t}':fontcolor=white:fontsize=18:"
                       f"x=(w-text_w)/2:y=8")
    # bulb page and pet capture start earlier than the main page: drop their heads
    graph = (f"[1:v]trim=start={t_main - t_bulb:.2f},setpts=PTS-STARTPTS,crop=420:380:30:20,scale=232:210,"
             f"pad=240:260:4:42:color=black,{label('IoTtalk Bulb 網頁')}[bulb];"
             f"[3:v]trim=start={t_main - t_pet:.2f},setpts=PTS-STARTPTS,pad=240:260:0:40:color=black,{label('桌寵（與桌面同步）')}[pet];"
             f"[bulb][pet]hstack[top];[2:v]scale=480:640,setsar=1[side];[top][side]vstack[col];"
             f"[0:v]setsar=1[main];[main][col]hstack=shortest=0[v]")
    length = probe(main_v)
    soundtrack(tmp / "voice.wav", length)
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(main_v), "-i", str(bulb_v),
                    "-i", str(side_v), "-i", str(pet_v), "-i", str(tmp / "voice.wav"),
                    "-filter_complex", graph + ";[4:a]loudnorm=I=-16:TP=-1.5[a]", "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23",
                    "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart",
                    "-t", str(length), str(out)], check=True)
    print("narration clips:", len(SPOKEN))
    print("saved", out)
    if not only_pose and POSE_LIVE.exists():
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(out), "-i", str(POSE_LIVE),
                        "-filter_complex", "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]",
                        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-crf", "23", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
                        "-movflags", "+faststart", str(FULL)], check=True)
        print("saved", FULL)
    elif not only_pose:
        shutil.copy(out, FULL)
        print("WARNING: no", POSE_LIVE.name, "- the video has no real-person pose part")
        print("saved", FULL)


def probe(path):
    out = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-show_entries",
                          "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0) or 600


if __name__ == "__main__":
    main()
