"""Record the SmartLife Desktop demo video (no personal windows on screen).

A separate headless Edge (Playwright) shows only the IoTtalk project page and
the local Dashboard, so browser tabs, notifications, Discord and other apps
never appear. Captions are drawn inside the page. The project password is read
from pass.txt in code and typed while the page is covered; it is never shown
or printed.

Run (docs venv has Playwright):
    .venv-docs\\Scripts\\python.exe tools\\record_demo.py
Output: docs\\SmartLife_Desktop_Demo.mp4
"""
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "SmartLife_Desktop_Demo.mp4"
W, H = 1440, 900
DASH = "http://127.0.0.1:5000/"
SHOTS = ROOT / "evidence" / "desktop_shots"
# folder listings / startup programs in the event log are personal: blur them
PRIVACY_JS = """() => setInterval(() => document.querySelectorAll('#events li, #mtext, #funtext')
  .forEach(li => { li.style.filter = /📂|📁|🚀 開機/.test(li.textContent) ? 'blur(6px)' : ''; }), 300)"""


def shot(page, title, name):
    """Screenshot of one Dashboard card (section whose heading contains title)."""
    SHOTS.mkdir(parents=True, exist_ok=True)
    sec = page.locator("section.mod", has=page.locator("h2", has_text=title)).first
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


def card(page, title, lines, seconds=4):
    body = "".join(f"<p>{x}</p>" for x in lines)
    page.set_content(f"""<html><body style="margin:0;height:100vh;display:flex;flex-direction:column;
      justify-content:center;align-items:center;background:#0e1a1f;color:#e6edf0;
      font-family:'Microsoft JhengHei',sans-serif"><h1 style="font-size:56px;color:#f2a541;margin:0 0 24px">
      {title}</h1><div style="font-size:28px;line-height:1.6;text-align:center">{body}</div></body></html>""")
    page.wait_for_timeout(seconds * 1000)


def cap(page, text, seconds=0):
    page.evaluate(CAPTION_JS, text)
    if seconds:
        page.wait_for_timeout(seconds * 1000)


def press(page, name, wait=4, nth=0):
    b = page.get_by_role("button", name=name, exact=True).nth(nth)
    b.evaluate(MARK_JS)
    page.wait_for_timeout(900)
    b.click()
    page.wait_for_timeout(wait * 1000)


def show(page, selector, seconds=3):
    page.locator(selector).first.evaluate(MARK_JS)
    page.wait_for_timeout(seconds * 1000)


def iottalk(page):
    page.goto("https://classgui.iottalk.tw/connection")
    page.wait_for_timeout(2000)
    page.evaluate(COVER_JS, True)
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
    page.evaluate(COVER_JS, False)
    cap(page, "IoTtalk Project SmartLife_314833008：左邊 IDF、右邊 ODF，中間是 Join", 6)
    cap(page, "電腦本身（pcagent）、計時器、音樂、FunHub 都是 IoTtalk 裝置", 0)
    for name in ("pcagent314833008", "funhub314833008"):
        # device names live in input boxes (value), not in text nodes
        page.evaluate("""n => [...document.querySelectorAll('input')].filter(i => i.value === n)
          .forEach(i => { i.scrollIntoView({block: 'center'}); i.style.outline = '4px solid #f2a541'; i.style.outlineOffset = '3px';
                          setTimeout(() => { i.style.outline = ''; }, 2500); })""", name)
        page.wait_for_timeout(2500)
    cap(page, "", 0)
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.evaluate("() => window.scrollTo(0, 0)")
    page.screenshot(path=str(SHOTS / "00_iottalk_project.png"), full_page=True)
    page.evaluate("""n => [...document.querySelectorAll('input')].filter(i => i.value === n)
      .forEach(i => i.scrollIntoView({block: 'center'}))""", "marketwatch314833008")
    cap(page, "Join 22–25：TimerCommand-I → FunRequest-O／MarketRequest-O，結果 → TimerNotify-O", 6)


def dashboard(page):
    page.goto(DASH)
    page.evaluate(PRIVACY_JS)
    page.wait_for_timeout(3000)
    cap(page, "Web Dashboard：電腦端主控台，每個按鈕都經 IoTtalk 送到裝置", 5)
    cap(page, "")
    page.screenshot(path=str(SHOTS / "01_dashboard_top.png"))

    cap(page, "Bulb：選顏色 → DiscordBridge → IoTtalk → Bulb")
    page.locator("#swatches button[title=blue]").evaluate(MARK_JS)
    page.wait_for_timeout(800)
    page.locator("#swatches button[title=blue]").click()
    page.wait_for_timeout(4000)
    show(page, "#bulb", 2)
    shot(page, "燈泡", "02_bulb")

    cap(page, "M2 氣象站：遠端 M2 的溫溼度與 CO₂（不是這個房間）")
    show(page, "#temp", 4)
    shot(page, "M2", "03_m2")

    cap(page, "SmartTimer：休息計時，Bulb 自動變綠；可暫停、繼續、停止")
    press(page, "休息 5 分", 5)
    show(page, "#timer", 2)
    shot(page, "專注計時器", "04_timer")
    press(page, "暫停", 4)
    press(page, "停止", 4)

    cap(page, "MusicPlayer：本機音樂播放器（經 IoTtalk 回報狀態）")
    page.evaluate("() => act({intent:'music', action:'status'})")
    page.wait_for_timeout(4000)
    show(page, "#music", 2)
    shot(page, "本機音樂", "05_music")

    cap(page, "PC Monitor：CPU、記憶體、網路、很久沒用的程式、近 7 天使用時數")
    show(page, "#pcstat", 3)
    press(page, "網路", 5)
    show(page, "#events li", 3)
    press(page, "系統體檢", 6)
    show(page, "#events li", 4)
    shot(page, "這台電腦", "06_pc")

    cap(page, "桌面控制：背景的 Spotify 由 Windows 媒體工作階段控制（不用 Spotify API）")
    press(page, "正在播放", 4)
    show(page, "#media", 2)
    cap(page, "按下一首：Spotify 換歌，結果經 IoTtalk 回報")
    press(page, "下一首", 5, nth=1)
    show(page, "#media", 3)
    shot(page, "桌面控制", "07_desktop")

    cap(page, "清理只預覽、不刪除；真正刪除只能在 Discord 加 confirm")
    press(page, "pip 快取", 5)
    show(page, "#events li", 4)

    cap(page, "FunHub：三張塔羅牌（自繪牌卡，娛樂用途）")
    press(page, "三張牌", 5)
    show(page, "#funimg", 4)
    cap(page, "幸運色 → IoTtalk → Bulb 變色")
    press(page, "幸運色 → Bulb", 5)
    show(page, "#bulb", 3)
    cap(page, "梗圖產生器")
    page.locator("#mtop").fill("期末專題 Demo")
    page.locator("#mbot").fill("IoTtalk 全部接好了")
    press(page, "產生梗圖", 5)
    show(page, "#funimg", 4)

    cap(page, "模擬：讀書計時結束 → SmartTimer 事件 → FunHub 發 1 張抽卡券")
    # same call scenes.on_event makes on study_done (main Python env)
    subprocess.run(["py", "-c", "import smart_timer as st\n"
                    "with st.database() as db:\n"
                    "    ch = db.execute(\"SELECT channel FROM timer_commands WHERE channel != '' "
                    "ORDER BY created DESC LIMIT 1\").fetchone()[0]\n"
                    "st.submit('reward', ch, target='fun')"], cwd=ROOT, check=True)
    page.wait_for_timeout(4000)
    show(page, "#tickets", 2)
    cap(page, "學習扭蛋：單抽（90 抽保底）")
    press(page, "單抽", 5)
    show(page, "#funimg", 4)
    cap(page, "每日問答（Open Trivia DB）")
    press(page, "今日題目", 5)
    show(page, "#quiz", 4)
    shot(page, "FunHub", "08_funhub")

    cap(page, "MarketWatch：幣安即時價格（預設 BTC，可輸入任何幣）")
    press(page, "查價", 5)
    show(page, "#mtext", 3)
    cap(page, "幣安全市場：成交額排行、漲幅與跌幅前 5（不含穩定幣）")
    press(page, "全市場排行", 5)
    show(page, "#mtext", 5)
    cap(page, "BTC 24 小時走勢圖（每分鐘也記錄到 SQLite）")
    press(page, "24 小時走勢", 6)
    show(page, "#mimg", 4)
    cap(page, "股市：預設台積電 2330（台股、上櫃、美股皆可）")
    press(page, "股價", 5)
    show(page, "#mtext", 4)
    press(page, "30 天走勢", 6)
    show(page, "#mimg", 4)
    shot(page, "行情", "09_market")
    cap(page, "價格警示：漲破／跌破時經 IoTtalk 通知 Discord 並跳 Windows 通知")
    press(page, "列出警示", 5)
    show(page, "#mtext", 3)

    cap(page, "還原燈光：白色")
    page.locator("#swatches button[title=white]").click()
    page.wait_for_timeout(3000)
    cap(page, "")
    shot(page, "裝置近期活動", "10_devices")
    shot(page, "系統事件紀錄", "11_events")


def main():
    tmp = Path(tempfile.mkdtemp())
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        ctx = b.new_context(viewport={"width": W, "height": H},
                            record_video_dir=str(tmp), record_video_size={"width": W, "height": H},
                            locale="zh-TW")
        page = ctx.new_page()
        card(page, "SmartLife Desktop", ["基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統",
                                         "Discord／Dashboard → IoTtalk → 電腦、Bulb、計時器、FunHub、行情"], 5)
        iottalk(page)
        dashboard(page)
        card(page, "Demo 結束", ["所有操作都經過 IoTtalk IDF → Join → ODF",
                                 "Discord 指令、真實 Bulb 網頁等畫面另外錄製"], 4)
        video = page.video.path()
        ctx.close()
        b.close()
    OUT.parent.mkdir(exist_ok=True)
    subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-loglevel", "error", "-i", str(video),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-movflags", "+faststart",
                    str(OUT)], check=True)
    print("saved", OUT)


if __name__ == "__main__":
    main()
