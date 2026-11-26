"""Build docs/SmartLife_Desktop_功能測試報告.docx from the evidence folder.

Inputs: evidence/desktop_shots/*.png (tools/record_demo.py),
        evidence/desktop_e2e/results.json (tools/full_e2e.py),
        evidence/desktop_e2e/offline.md, latest FunHub / MarketWatch images.
Run: .venv-docs\\Scripts\\python.exe tools\\make_desktop_report.py
"""
import json
import shutil
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "evidence" / "desktop_shots"
E2E = ROOT / "evidence" / "desktop_e2e"
OUT = ROOT / "docs" / "SmartLife_Desktop_功能測試報告.docx"
FONT = "Microsoft JhengHei"


def latest(pattern):
    files = sorted((ROOT / "fun_out").glob(pattern))
    if not files:
        return None
    dst = SHOTS / ("img_" + files[-1].name.split("_", 2)[1] + ".png")
    shutil.copy2(files[-1], dst)
    return dst


def style(doc):
    for name in ("Normal", "Heading 1", "Heading 2", "Title"):
        s = doc.styles[name]
        s.font.name = FONT
        s.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    doc.styles["Normal"].font.size = Pt(11)
    for sec in doc.sections:
        sec.left_margin = sec.right_margin = Cm(2.2)


def para(doc, text, bold=False, size=None, color=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    if size:
        r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    return p


def bullets(doc, items):
    for t in items:
        doc.add_paragraph(t, style="List Bullet")


def table(doc, header, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c, h in zip(t.rows[0].cells, header):
        c.text = h
        c.paragraphs[0].runs[0].bold = True
    for row in rows:
        cells = t.add_row().cells
        for c, v in zip(cells, row):
            c.text = str(v)
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9)
    if widths:                                    # gridCol + every cell (Word and LibreOffice)
        t.autofit = False
        for col, w in zip(t.columns, widths):
            col.width = Cm(w)
            for c in col.cells:
                c.width = Cm(w)
    doc.add_paragraph()


def image(doc, path, width_cm, caption):
    if path and Path(path).is_file():
        doc.add_picture(str(path), width=Cm(width_cm))
        para(doc, caption, size=9, color="666666")


MODULES = [
    ("Bulb／M2（既有，保留）", "02_bulb.png", 7,
     ["Discord／Dashboard 選色 → bulb_state → DiscordBridge IDF → IoTtalk Join 2/3 → Bulb ODF。",
      "M2 微型氣象站 → IoTtalk Join 5–7 → WeatherReceiver，超過 30 秒未更新標示過期；M2 位置不一定在電腦旁。"],
     "/light /brightness /on /off /weather"),
    ("SmartTimer：計時、待辦、提醒、鬧鐘", "04_timer.png", 7,
     ["讀書／休息計時（Bulb 藍／綠）、暫停／繼續、番茄鐘循環、睡前模式；離開座位自動暫停。",
      "計時到期由 SmartTimer IDF 經 IoTtalk 回報 → Discord 與 Windows 通知；讀書完成另發 1 張 FunHub 抽卡券。"],
     "/study /break /pause /resume /stop /pomodoro /todo_* /remind /water /alarm /sleep"),
    ("SmartScene：生活情境與工作區（新 IoTtalk 裝置 SceneController）", "05b_scene.png", 8,
     ["讀書、實驗、會議、遊戲、休息、睡前六種情境：一個指令同時控制 SmartTimer（經 IoTtalk）、Bulb 顏色（結果事件經 IoTtalk）、系統音量、縮小或還原聊天視窗、Spotify、允許清單程式與 Windows 通知（經 IoTtalk 給 PCAgent）。",
      "可先預覽（列出步驟不執行）；每一步回報 ✓／✗，單一步驟失敗不影響其他步驟。",
      "工作區 coding／research：開啟允許清單程式並把視窗排成左右版面，只開啟與排列，不關閉任何視窗。"],
     "/scene name preview /workspace name preview"),
    ("MusicPlayer 與 Spotify 背景控制", "05_music.png", 7,
     ["本機音樂播放、音量、上一首／下一首，狀態經 MusicStatus-I 回報。",
      "Spotify：透過 Windows 媒體工作階段（與系統音量面板相同的 OS 介面）控制背景播放，不用 Spotify Web API、不模擬按鍵；另有官方歌單連結。",
      "系統主音量（pycaw）。"],
     "/music_* /pc_media /pc_volume /spotify"),
    ("PC Monitor：這台電腦", "06_pc.png", 8,
     ["CPU、記憶體、磁碟、網路速度與連線最多的程式；今日／7 天使用時間、專注分數。",
      "很久沒用且佔記憶體的程式（可正常關閉，關閉前先在本機截圖）；CPU 長時間吃滿、記憶體／磁碟偏滿提醒；系統體檢。"],
     "/pc /pc_usage /pc_net /pc_cleanup /pc_disk /health"),
    ("LifeAnalytics：電腦生活紀錄", "06b_life.png", 8,
     ["把每天各程式的使用時間分成開發、瀏覽器、溝通、文書、娛樂、其他，今天的比例與近 7 天堆疊長條圖（本機繪製）。",
      "只記錄程式名稱，不記錄視窗標題或網址。/health 另外讀取 Windows Defender 狀態（Get-MpComputerStatus，只讀，不改設定）。"],
     "/life /health"),
    ("Desktop Controller：桌面控制", "07_desktop.png", 8,
     ["專注模式（最小化 Discord、LINE、Steam 等，不關閉）、分心網站每日上限、Windows 通知、允許清單開程式。",
      "清理 pip／Temp／資源回收筒、下載資料夾重複檔：預設只預覽；真正執行只能在 Discord 加 confirm:True。",
      "資料夾瀏覽（只讀）、開機啟動清單。"],
     "/pc_focus /pc_limit /pc_open /pc_clean /pc_downloads /pc_ls /pc_cd /pc_startup"),
    ("FunHub：娛樂與學習遊戲化（新 IoTtalk 裝置）", "08_funhub.png", 8,
     ["塔羅（78 張，自繪牌卡）、星座（科技紫微網官方連結＋自製小卡）、幸運色 → Bulb、梗圖、學習扭蛋（90 抽保底）、每日問答、貓咪。",
      "全部標示娛樂用途；圖片在本機繪製，IoTtalk 只傳 JSON。"],
     "/tarot /horoscope /lucky_color /meme /gacha /gacha_bag /quiz /cat"),
    ("MarketWatch：幣安與股市（新 IoTtalk 裝置）", "09_market.png", 8,
     ["幣安：任何交易對查價（預設 BTC）、全市場成交額排行與漲跌幅前 5、走勢圖。",
      "股市：預設台積電 2330，台股上市／上櫃與美股皆可，30 天走勢圖。",
      "追蹤清單每分鐘記錄到 SQLite；漲破／跌破警示觸發一次，一小時大漲大跌提醒；Discord＋Windows 通知。公開資料、免帳號、不下單，僅供參考。"],
     "/crypto /crypto_all /crypto_history /crypto_watch /crypto_alert /stock /stock_history /stock_watch /stock_alert"),
]

DEVICES = [
    ("DiscordBridge", "DiscordColor-I、DiscordBrightness-I", "—", "2、3 → Bulb"),
    ("M2", "CO2、Humidity、Temperature", "—", "5、6、7 → WeatherReceiver"),
    ("TimerBridge", "TimerCommand-I", "TimerNotify-O", "命令分派／事件回收"),
    ("SmartTimer", "TimerEvent-I", "TimerControl-O", "10、11"),
    ("MusicPlayer", "MusicStatus-I", "MusicControl-O", "12、13"),
    ("PoseMonitor（選配）", "Posture-I", "PoseControl-O", "14、15"),
    ("PCAgent", "PCStatus-I", "PCControl-O", "19、20"),
    ("SceneController（新）", "SceneResult-I", "SceneCommand-O", "26、27"),
    ("FunHub（新）", "FunResult-I", "FunRequest-O", "22、23"),
    ("MarketWatch（新）", "MarketEvent-I", "MarketRequest-O", "24、25"),
]


def private(t):
    """Folder names and startup programs stay out of the report."""
    t = t.split(' 📁')[0]
    return t.split('：')[0] + '（清單略）' if '🚀' in t else t


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    extra = {"tarot3": latest("*_tarot3_*.png"), "meme": latest("*_meme_*.png"),
             "gacha": latest("*_gacha_*.png"), "chart": latest("*_crypto_*.png"),
             "life": latest("*_life_*.png")}
    e2e = json.loads((E2E / "results.json").read_text("utf-8"))
    offline = [l.strip("|").split("|") for l in (E2E / "offline.md").read_text("utf-8").splitlines()[2:]]

    doc = Document()
    style(doc)
    doc.add_heading("SmartLife Desktop 功能與測試報告", 0)
    para(doc, "基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統", size=13)
    para(doc, f"國立陽明交通大學 物聯網應用設計與實作｜學號 314833008｜{datetime.now():%Y-%m-%d}", size=10, color="555555")

    doc.add_heading("1. 摘要", 1)
    n_ok = sum(r["result"] == "PASS" for r in e2e["results"])
    bullets(doc, [
        "SmartLife Desktop 以 Windows 電腦為核心：電腦本身、計時器、音樂、娛樂中心與行情監看都是 IoTtalk 裝置，Discord 與 Web Dashboard 的每個操作都經 IoTtalk IDF → Join → ODF 傳到裝置，結果再經 IoTtalk 回到 Discord、Dashboard 或 Windows 通知。",
        "本次新增：Desktop Controller（Spotify 背景控制、音量、通知、專注模式、清理預覽）、FunHub、MarketWatch（幣安＋台股／美股）、Dashboard 主控台。",
        f"測試：離線測試 {sum(r[1].strip() == 'PASS' for r in offline)}/{len(offline)} PASS；真實 IoTtalk 端到端 {n_ok}/{len(e2e['results'])} PASS（{e2e['time']}）。",
        "已取消（程式保留為歷史）：手機 GPS、行程紀錄、語音助理、STT／TTS。",
    ])

    doc.add_heading("2. 系統架構與 IoTtalk 接線", 1)
    bullets(doc, [
        "命令：Discord／Dashboard → Bot 控制器（白名單驗證）→ TimerBridge IDF TimerCommand-I → IoTtalk Join → 各裝置 ODF。",
        "事件：裝置 IDF → IoTtalk Join → TimerBridge ODF TimerNotify-O → Bot → Discord／Dashboard／Windows 通知。",
        "SQLite 佇列：命令與事件都有 ID、簽章、逾時與去重；健康 ping 每 10 分鐘檢查每台裝置往返。",
    ])
    table(doc, ["裝置", "IDF", "ODF", "Join"], DEVICES, [3.5, 5.5, 3.5, 4])
    image(doc, SHOTS / "00_iottalk_project.png", 9, "圖 1　IoTtalk Project SmartLife_314833008（全部裝置與 Join 2–25）")
    image(doc, SHOTS / "01_dashboard_top.png", 16, "圖 2　Web Dashboard 主控台（電腦端主要管理中心）")

    doc.add_heading("3. 功能介紹", 1)
    k = 3
    for title, shot_name, w, desc, cmds in MODULES:
        doc.add_heading(title, 2)
        bullets(doc, desc)
        para(doc, "Discord 指令：" + cmds, size=10, color="333333")
        image(doc, SHOTS / shot_name, w, f"圖 {k}　{title.split('：')[0]}（Dashboard 卡片，實際操作後截圖）")
        k += 1
        if title.startswith("FunHub"):
            for key, cap in (("tarot3", "三張塔羅（自繪）"), ("meme", "梗圖產生器"), ("gacha", "學習扭蛋結果")):
                image(doc, extra[key], 8 if key == "tarot3" else 6, f"圖 {k}　{cap}")
                k += 1
        if title.startswith("LifeAnalytics"):
            image(doc, extra["life"], 12, f"圖 {k}　近 7 天分類長條圖")
            k += 1
        if title.startswith("MarketWatch"):
            image(doc, extra["chart"], 12, f"圖 {k}　走勢圖（本機 Pillow 繪製，經 IoTtalk 回覆時附檔）")
            k += 1
    doc.add_heading("Dashboard 重構與 Discord 訊息紀錄", 2)
    bullets(doc, [
        "依區域分成 6 個分頁：總覽、生活、電腦、娛樂、行情、紀錄；CSS／JS 拆成 web/static/dashboard.css、dashboard.js，每張卡片一個 render 函式，單一卡片出錯不影響其他卡片。",
        "設計理念：Braun 儀器面板，只有一個訊號色（橘）用在電源點、主要按鈕、告警與目前分頁；IBM Plex＋Noto Sans TC，不用漸層。",
        "可及性：ARIA tablist（方向鍵、Home／End 切換分頁）、所有按鈕有可讀名稱、載入中／空狀態／連線中斷提示；手機寬度無水平捲動。",
        "安全：所有裝置與 Discord 文字經跳脫後才放進頁面；資料夾清單與開機程式清單在畫面上自動模糊。",
        "Discord 訊息紀錄：bot 每一則實際貼到頻道的訊息（含附圖檔名）存進 SQLite，在「紀錄」分頁與總覽顯示，不必打開 Discord App 就能看到並錄到 Discord 端的結果。",
    ])
    image(doc, SHOTS / "10_devices.png", 8, f"圖 {k}　總覽分頁的 IoTtalk 資料流與裝置最近回報")
    image(doc, SHOTS / "11_discord.png", 12, f"圖 {k + 1}　Discord 訊息紀錄（bot 實際貼出的內容）")
    image(doc, SHOTS / "11_events.png", 12, f"圖 {k + 2}　系統事件紀錄（經 IoTtalk 回來的裝置回覆）")

    doc.add_heading("4. 測試結果", 1)
    doc.add_heading("4.1 離線測試（CI 同一套，IoTtalk 模擬、外部 API 模擬）", 2)
    table(doc, ["測試", "結果", "秒數"], [[c.strip() for c in r] for r in offline], [7, 3, 3])
    doc.add_heading("4.2 真實端到端（Dashboard → IoTtalk → 裝置 → IoTtalk → Discord）", 2)
    para(doc, "工具：tools/full_e2e.py。received = 裝置 IDF 已經 IoTtalk 送出；notified = Bot 已貼到 Discord。只執行安全動作（預覽、狀態、沙盒、測試視窗）。", size=10)
    table(doc, ["模組", "項目", "結果", "秒", "證據"],
          [[r["module"], r["step"], r["result"], r["seconds"], private(r["detail"])[:70]] for r in e2e["results"]],
          [2.6, 3.2, 1.4, 1.1, 8.7])
    doc.add_heading("4.3 其他真實驗證（本日）", 2)
    bullets(doc, [
        "Spotify（使用者正在播放）：查詢 → 下一首 → 查詢，歌名正確變化。",
        "FunHub 每日塔羅讓 Bulb 變色：Bulb 網頁 DOM 實際顏色 rgb(198,59,59)。",
        "MarketWatch 價格警示真的觸發：🚨 經 IoTtalk 送到 Discord，並經 PCAgent 跳 Windows 通知。",
        "關閉視窗前截圖：Edge 測試分頁、小算盤截圖內容正確（PrintWindow）。",
        "清理與下載整理只在沙盒 pc_test（複製的 17 MB PDF）實際刪除／移到資源回收筒；真實資料只預覽。",
    ])

    doc.add_heading("5. 安全與隱私", 1)
    bullets(doc, [
        "破壞性操作（刪除、清空、關閉程式）預設只預覽，真正執行只能由 Discord 斜線指令加 confirm:True；Dashboard／LLM 只能預覽或操作測試沙盒。",
        "所有 Dashboard／LLM 指令都經白名單與正規表示式檢查；開程式只限允許清單。",
        "錄影用獨立的 headless Edge，只顯示 IoTtalk 與 Dashboard；專案密碼輸入時整頁遮蔽且為密碼欄位；事件紀錄中的資料夾與開機程式清單自動模糊；Bulb 只擷取燈泡那一塊螢幕區域。",
        "Token、密碼不寫入程式、報告、影片或 Git；外部服務（幣安、Yahoo、TWSE、TheCatAPI、Open Trivia DB）皆免帳號金鑰。",
        "行情、塔羅、星座、運勢皆標示僅供參考或娛樂。",
    ])

    doc.add_heading("6. 限制與待辦", 1)
    bullets(doc, [
        "IoTtalk class 伺服器每天約 05:00 重置：其他裝置自動重新綁定；Bulb 網頁每次重新整理會換名稱，需手動綁定。",
        "NOT_RUN：一小時大漲大跌提醒（需行情真的大動）、真人分心超過上限的自動關分頁、讀書計時真的結束自動發券（路徑已分段驗證）、/pc_lock 與 /pc_screen_off 實機。",
        "需使用者本人另外錄製：Discord 斜線指令畫面、實體 Bulb 網頁變色、Spotify 聲音、Windows 通知彈出、選配 Webcam 姿態。",
        "Demo 影片：docs/SmartLife_Desktop_Demo.mp4（約 5 分鐘，1920×900，中文字幕）：左邊 Dashboard 操作，右上是使用者 Chrome 中真實 IoTtalk Bulb 網頁的即時畫面（只擷取燈泡區域），右下是 bot 實際貼到 Discord 的訊息紀錄。",
        "Discord 斜線指令目前 99 個，接近 Discord 的 100 個上限；之後新增功能要合併指令。",
    ])
    doc.save(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    main()
