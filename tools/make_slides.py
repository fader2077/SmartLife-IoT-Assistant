"""docs/SmartLife_期末簡報.pptx (python-pptx, .venv-docs). 14 slides, 16:9.
Run: .venv-docs\\Scripts\\python.exe tools\\make_slides.py
Content comes from docs/REPORT.md (real results only).
"""
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn

DOCS = Path(__file__).resolve().parent.parent / "docs"
OUT = DOCS / "SmartLife_期末簡報.pptx"

DARK = RGBColor(0x0B, 0x3C, 0x49)     # deep teal (dominant)
TEAL = RGBColor(0x02, 0x80, 0x90)
MINT = RGBColor(0xD8, 0xF1, 0xEE)
AMBER = RGBColor(0xF2, 0xA5, 0x41)    # accent
INK = RGBColor(0x1F, 0x29, 0x33)
MUTED = RGBColor(0x5B, 0x67, 0x70)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT = RGBColor(0xF3, 0xF6, 0xF7)
GREEN = RGBColor(0x1E, 0x8E, 0x3E)
GRAY = RGBColor(0x9A, 0xA5, 0xAE)
CJK = "Microsoft JhengHei"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5


def font(run, size, color=INK, bold=False, name="Calibri"):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = name
    rpr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rpr.find(qn(tag))
        if el is None:
            el = rpr.makeelement(qn(tag), {})
            rpr.append(el)
        el.set("typeface", CJK)


def text(slide, x, y, w, h, lines, size=16, color=INK, bold=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, bullet=False, space=6):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    for i, line in enumerate([lines] if isinstance(lines, str) else lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        if bullet:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", "228600")
            pPr.set("indent", "-228600")
            bu = pPr.makeelement(qn("a:buChar"), {"char": "•"})
            pPr.append(bu)
        segs = line if isinstance(line, list) else [(line, {})]
        for seg, opt in segs:
            r = p.add_run()
            r.text = seg
            font(r, opt.get("size", size), opt.get("color", color),
                 opt.get("bold", bold))
    return tb


def card(slide, x, y, w, h, fill=LIGHT, line=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x),
                               Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = 0.08
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    return s


def badge(slide, x, y, label, fill=TEAL, size=0.62, fs=16):
    c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y),
                               Inches(size), Inches(size))
    c.fill.solid()
    c.fill.fore_color.rgb = fill
    c.line.fill.background()
    tf = c.text_frame
    tf.margin_left = tf.margin_right = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    font(r, fs, WHITE, True)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE


def arrow(slide, x, y, w=0.45):
    a = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y),
                               Inches(w), Inches(0.32))
    a.fill.solid()
    a.fill.fore_color.rgb = AMBER
    a.line.fill.background()


def page(title, notes, dark=False):
    s = prs.slides.add_slide(BLANK)
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = DARK if dark else WHITE
    if title:
        text(s, 0.6, 0.4, 12.1, 0.9, title, 34, WHITE if dark else DARK, True)
    s.notes_slide.notes_text_frame.text = notes
    n = len(prs.slides)
    if n > 1:
        text(s, 12.2, 7.0, 0.8, 0.35, str(n), 11, GRAY, align=PP_ALIGN.RIGHT)
    return s


# 1 title ---------------------------------------------------------------
s = page(None, "開場：專題名稱與一句話介紹。", dark=True)
text(s, 0.9, 1.7, 11.5, 1.0, "SmartLife IoT Assistant", 48, WHITE, True)
text(s, 0.9, 2.75, 11.5, 0.8, "基於 IoTtalk 的多模態智慧生活、學習與環境管理系統",
     26, MINT)
for i, (lbl, t) in enumerate([("D", "Discord"), ("V", "語音"),
                              ("W", "Dashboard")]):
    badge(s, 0.9 + i * 2.3, 4.15, lbl, TEAL if i != 1 else AMBER)
    text(s, 1.6 + i * 2.3, 4.2, 1.6, 0.6, t, 16, WHITE)
text(s, 0.9, 5.6, 11.5, 0.9, ["物聯網應用設計與實作　｜　國立陽明交通大學",
                              "學號 314833008　｜　IoTtalk Project：SmartLife_314833008"],
     16, MINT)

# 2 motivation ------------------------------------------------------------
s = page("動機：把生活助理做成「真的經過 IoTtalk」",
         "參考 NTTU Hikari 專題，但不買硬體，所有功能都要讓資料流經 IoTtalk。")
cards = [("不另購硬體", "使用課程 Cyber Device、既有 M2、電腦 Webcam／麥克風／喇叭與手機"),
         ("IoTtalk 實際參與", "每個命令與裝置事件都經 Join 轉送，不是一般的 Discord Bot"),
         ("多模態入口", "Discord、中文語音、Web Dashboard 共用同一個控制器"),
         ("隱私與安全", "影像與語音在本機處理；定位只有本人可見；攝影機明確啟停")]
for i, (h, b) in enumerate(cards):
    x = 0.6 + (i % 2) * 6.15
    y = 1.6 + (i // 2) * 2.7
    card(s, x, y, 5.9, 2.4)
    badge(s, x + 0.3, y + 0.3, str(i + 1), AMBER if i == 1 else TEAL)
    text(s, x + 1.15, y + 0.3, 4.5, 0.6, h, 22, DARK, True)
    text(s, x + 1.15, y + 0.95, 4.5, 1.3, b, 16, INK)

# 3 architecture -----------------------------------------------------------
s = page("系統架構", "五欄：介面、單一控制器、IoTtalk、裝置 DA、實體輸入輸出。燈泡狀態只由 bot 寫入。")
pic = s.shapes.add_picture(str(DOCS / "architecture.png"), Inches(0.6),
                           Inches(1.3), height=Inches(5.9))
pic.left = int((prs.slide_width - pic.width) / 2)

# 4 numbers -----------------------------------------------------------------
s = page("IoTtalk 實作規模", "數字皆為實際 Project 內容與 bot 註冊數。")
stats = [("11", "Device Models"), ("14", "Joins"), ("47", "Slash Commands"),
         ("6", "離線測試套件 PASS")]
for i, (n, l) in enumerate(stats):
    x = 0.6 + i * 3.05
    card(s, x, 1.7, 2.8, 2.3, MINT)
    text(s, x, 1.85, 2.8, 1.3, n, 60, DARK, True, PP_ALIGN.CENTER)
    text(s, x, 3.15, 2.8, 0.6, l, 16, MUTED, align=PP_ALIGN.CENTER)
text(s, 0.6, 4.4, 12.1, 2.6, [
    [("自建裝置：", {"bold": True}), ("DiscordBridge、M2、WeatherReceiver_v2、TimerBridge、SmartTimer、"
                                     "MusicPlayer、PoseMonitor、TripLogger、VoiceAssistant", {})],
    [("平台裝置：", {"bold": True}), ("Bulb、GPS（手機頁面）", {})],
    [("命令匯流：", {"bold": True}), ("TimerCommand-I → TimerControl-O／MusicControl-O／PoseControl-O／VoiceControl-O", {})],
    [("事件回流：", {"bold": True}), ("TimerEvent-I、MusicStatus-I、Posture-I、VoiceCommand-I → TimerNotify-O", {})]],
     16, bullet=True)

# 5 protocol ------------------------------------------------------------------
s = page("命令／事件協定：一定經過 IoTtalk",
         "只有 TimerBridge ODF 收到（received=1）的事件才會通知 Discord，因此每個通知都證明資料走過 IoTtalk。")
steps = ["Discord／語音／網頁", "SQLite 命令佇列", "TimerCommand-I", "Join → *Control-O",
         "裝置執行", "*-I → TimerNotify-O", "Discord 通知"]
for i, st in enumerate(steps):
    x = 0.6 + i * 1.78
    card(s, x, 1.8, 1.5, 1.3, MINT if i % 2 == 0 else LIGHT)
    text(s, x, 1.8, 1.5, 1.3, st, 13, DARK, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    if i < len(steps) - 1:
        arrow(s, x + 1.5, 2.3, 0.28)
guar = [("去重", "同一命令或事件重複送達只處理一次"),
        ("過期", "命令 120 秒、事件 300 秒；過期事件不改燈、不觸發情境"),
        ("防竄改與分流", "claim_command() 比對內容，並只接受 target 為自己的命令")]
for i, (h, b) in enumerate(guar):
    x = 0.6 + i * 4.1
    card(s, x, 3.7, 3.85, 2.6)
    text(s, x + 0.3, 3.9, 3.3, 0.6, h, 20, TEAL, True)
    text(s, x + 0.3, 4.55, 3.3, 1.6, b, 16)

# 6 light & weather -----------------------------------------------------------
s = page("燈光控制與 M2 環境資訊", "亮度問題的修正是本專題重要的除錯經驗。")
card(s, 0.6, 1.5, 5.9, 5.4)
text(s, 0.9, 1.7, 5.4, 0.6, "Discord／語音 → Bulb", 22, DARK, True)
text(s, 0.9, 2.4, 5.4, 4.3, [
    "/light red、/brightness 50、/off、/on 實測 PASS",
    "IoTtalk 對 Luminance-O 依 Min/Max 縮放：同樣送 0.5，三次觀察到 0.0、99、0.298",
    "修正：Join 3 改用 lum_full_314833008（固定 100），亮度改由 DiscordBridge 乘進 RGB",
    "結果：50% 呈暗紅、/off 為 rgb(0,0,0)"], 15, bullet=True)
card(s, 6.85, 1.5, 5.9, 5.4)
text(s, 7.15, 1.7, 5.4, 0.6, "M2 → WeatherReceiver → /weather", 22, DARK, True)
text(s, 7.15, 2.4, 5.4, 4.3, [
    "Join 5／6／7 以 IDF 函式加上 DF 名稱，送到 string ODF",
    "超過 30 秒未更新即標示「資料已過期」（M2 斷流期間實測 PASS）",
    "實測數值例：25.94 °C、61.71 %、459 ppm",
    "一律註明「遠端量測，非本房間」，不作健康判斷"], 15, bullet=True)

# 7 study & life ----------------------------------------------------------------
s = page("學習與生活：計時、提醒、待辦、音樂", "所有計時與音樂命令都經 IoTtalk；音樂只播放合法來源。")
items = [("⏱", "專注／休息", "/study /break /timer /stop\n到期藍燈→綠燈"),
         ("🔔", "提醒", "/remind /water /alarm\n鬧鐘使用台灣時區"),
         ("✅", "待辦", "/todo_add list done delete\n依使用者隔離"),
         ("🎵", "本機音樂", "播放、暫停、上下首、音量\n曲終自動下一首"),
         ("🎧", "Spotify", "/spotify 官方歌單連結\n不做語音控制"),
         ("🌙", "/sleep", "關燈、停止計時與喝水提醒\n保留鬧鐘並列出待辦")]
for i, (ic, h, b) in enumerate(items):
    x = 0.6 + (i % 3) * 4.1
    y = 1.5 + (i // 3) * 2.75
    card(s, x, y, 3.85, 2.5)
    text(s, x + 0.3, y + 0.25, 0.8, 0.7, ic, 26)
    text(s, x + 1.05, y + 0.3, 2.6, 0.6, h, 20, DARK, True)
    text(s, x + 0.3, y + 1.05, 3.3, 1.3, b.split("\n"), 15)

# 8 pose ------------------------------------------------------------------
s = page("Webcam 姿態辨識（MediaPipe，本機推論）",
         "使用者在鏡頭前完成校準、姿勢提醒、久坐 30 秒、離席、回座、停止的實測。")
states = [("UNKNOWN", GRAY), ("PRESENT", GREEN), ("POSTURE_WARNING", AMBER), ("AWAY", TEAL)]
for i, (st, c) in enumerate(states):
    x = 0.6 + i * 3.1
    sh = card(s, x, 1.6, 2.8, 0.9, c)
    text(s, x, 1.6, 2.8, 0.9, st, 16, WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
text(s, 0.6, 2.9, 6.0, 4.0, [
    "visibility < 0.5 → UNKNOWN，不硬判",
    "肩膀傾斜 > 0.18，或頭高低於校準值 70% → 姿勢提醒（冷卻 60 秒）",
    "離席需持續 5 秒；久坐門檻可設（Demo 30 秒），每次只提醒一次",
    "/posture_snapshot：只在下指令時拍原圖與骨架圖"], 16, bullet=True)
card(s, 7.0, 2.9, 5.7, 3.9, MINT)
text(s, 7.3, 3.1, 5.2, 3.6, [
    [("實測 PASS", {"bold": True, "color": DARK, "size": 20})],
    "校準完成 → 姿勢提醒 → 久坐提醒",
    "偵測到離席 → 偵測到回座",
    "/posture_stop 後攝影機可被其他程式重新開啟（確認已釋放）",
    "影像不儲存、不上傳、不經 IoTtalk"], 16)

# 9 gps -------------------------------------------------------------------
s = page("手機 GPS 行程與地理圍欄",
         "平台 GPS 頁面每次重新整理都會換名稱，需要重新綁定，這列在系統限制。")
flow = ["手機 GPS 頁面\n（授權定位）", "Geolocation\n[lat, lng]", "Join 18\nlatlng 字串函式",
        "TripLogger\n過濾・距離・圍欄", "Discord\n（僅本人可見）"]
for i, f in enumerate(flow):
    x = 0.6 + i * 2.5
    card(s, x, 1.6, 2.15, 1.4, MINT if i in (0, 4) else LIGHT)
    text(s, x, 1.6, 2.15, 1.4, f.split("\n"), 14, DARK, True, PP_ALIGN.CENTER,
         MSO_ANCHOR.MIDDLE, space=2)
    if i < 4:
        arrow(s, x + 2.17, 2.15, 0.3)
text(s, 0.6, 3.5, 12.1, 3.3, [
    "實測：手機 → IoTtalk → TripLogger 每秒收到定位（最後定位 0.2 秒前）",
    "過濾開頁時的 0,0、超出範圍、> 50 m/s 跳點；< 5 m 抖動不計距離；Haversine 計算",
    "地理圍欄 1.2 倍遲滯；進入時觸發 TTS「歡迎回家」",
    "Google Maps URL（不需 API key）：目前位置與步行路線；Leaflet + OSM 本機地圖",
    "座標不寫入紀錄檔，Dashboard 只綁定 127.0.0.1"], 16, bullet=True)

# 10 voice + scenes ------------------------------------------------------------
s = page("語音助理與情境自動化",
         "語音與情境都只送出白名單命令；Spotify 依開發者政策不接受語音控制。")
card(s, 0.6, 1.5, 5.3, 5.4)
text(s, 0.9, 1.7, 4.8, 0.6, "中文語音助理", 22, DARK, True)
text(s, 0.9, 2.4, 4.8, 4.3, [
    "STT：faster-whisper small（本機 CPU）",
    "TTS：Windows 系統語音 Yating／Zhiwei（離線）",
    "規則式意圖：燈光、溫度、讀書、音樂、待辦、晚安、拍照",
    "「用 Spotify 播放…」→ 拒絕並引導 /spotify",
    "角色：一般、熱血教練、科技發表（原創風格）"], 15, bullet=True)
rows = [("讀書模式", "計時＋藍燈＋專注音樂＋姿態＋TTS", "PASS"),
        ("專注結束", "綠燈＋休息曲＋TTS", "PASS"),
        ("睡前", "關燈＋停音樂＋釋放攝影機＋TTS 晚安", "PASS"),
        ("久坐／姿勢", "TTS 提醒", "NOT_RUN"),
        ("回家（圍欄）", "TTS 歡迎回家", "NOT_RUN")]
tbl = s.shapes.add_table(len(rows) + 1, 3, Inches(6.2), Inches(1.5),
                         Inches(6.5), Inches(4.6)).table
for c, wdt in enumerate((1.6, 3.6, 1.3)):
    tbl.columns[c].width = Inches(wdt)
for r, row in enumerate([("情境", "連動", "實測")] + rows):
    for c, val in enumerate(row):
        cell = tbl.cell(r, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = DARK if r == 0 else (LIGHT if r % 2 else WHITE)
        cell.text_frame.paragraphs[0].text = ""
        run = cell.text_frame.paragraphs[0].add_run()
        run.text = val
        col = WHITE if r == 0 else (GREEN if val == "PASS" else
                                    (AMBER if val == "NOT_RUN" else INK))
        font(run, 14, col, r == 0 or c == 2)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE

# 11 dashboard -------------------------------------------------------------
s = page("Web Dashboard（Flask，本機）",
         "網頁按鈕只送白名單意圖給 bot，由同一個控制器經 IoTtalk 執行，避免兩套控制邏輯互相衝突。")
tiles = ["燈泡狀態與顏色", "M2（過期標示）", "專注計時器", "本機音樂", "待辦",
         "姿態監測", "裝置近期活動", "GPS 地圖", "系統事件紀錄"]
for i, t in enumerate(tiles):
    x = 0.6 + (i % 3) * 2.45
    y = 1.5 + (i // 3) * 1.75
    card(s, x, y, 2.25, 1.5, MINT if i in (0, 2, 7) else LIGHT)
    text(s, x, y, 2.25, 1.5, t, 15, DARK, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
text(s, 8.2, 1.5, 4.5, 5.3, [
    [("運作方式", {"bold": True, "size": 20, "color": DARK})],
    "每 2 秒輪詢 /api/state",
    "按鈕 → ui_requests 表 → bot 執行 → IoTtalk → 裝置",
    "結果同步回 Discord 並 TTS 播報",
    [("實測", {"bold": True, "size": 20, "color": DARK})],
    "「停止並釋放攝影機」「⏹」→ Discord 收到裝置回報（PASS）"], 15)

# 12 tests -----------------------------------------------------------------
s = page("測試結果", "只列實際測試；不提供辨識率或延遲數據，因為沒有系統性量測。")
for i, (n, l, c) in enumerate([("6/6", "離線測試套件 PASS", GREEN),
                               ("15", "真實端到端項目 PASS", GREEN),
                               ("3", "NOT_RUN（待真人實測）", AMBER)]):
    x = 0.6 + i * 4.1
    card(s, x, 1.5, 3.85, 1.9, MINT)
    text(s, x, 1.55, 3.85, 1.1, n, 48, c, True, PP_ALIGN.CENTER)
    text(s, x, 2.7, 3.85, 0.5, l, 15, MUTED, align=PP_ALIGN.CENTER)
text(s, 0.6, 3.8, 6.0, 3.2, [
    [("端到端 PASS 例", {"bold": True, "color": DARK, "size": 18})],
    "燈光 4 指令、/weather 與過期、計時與鬧鐘",
    "音樂 8 指令、姿態全流程、手機 GPS",
    "語音意圖與 TTS、讀書模式、睡前、Dashboard"], 15)
text(s, 6.85, 3.8, 5.9, 3.2, [
    [("NOT_RUN", {"bold": True, "color": AMBER, "size": 18})],
    "真人語音辨識率、F8 熱鍵、角色切換",
    "實際走路的行程距離、圍欄進出、回家 TTS",
    "Discord 斷線重連（程式有防護）"], 15)

# 13 problems -------------------------------------------------------------
s = page("技術問題與修正", "這些問題都在實作中真實遇到並解決。")
probs = [("DA 下載被拆成 IDF／ODF 兩份", "合併為單一 DA，每個裝置只保留一個 UUID"),
         ("執行兩天後裝置變成未綁定", "重新綁定；Bulb／GPS 網頁重新整理會換名稱"),
         ("Luminance 數值被縮放", "Join 3 固定 100，亮度乘進 RGB；GPS 改傳字串"),
         ("多裝置共用命令佇列", "target／source 分流＋claim_command 驗證"),
         ("WeatherReceiver 收不到", "SA.py 直接實作 ODF 回呼，不依賴生成的空函式"),
         ("音樂授權", "不從 YouTube 下載；使用 Internet Archive 公有領域錄音")]
for i, (p_, f) in enumerate(probs):
    x = 0.6 + (i % 2) * 6.15
    y = 1.5 + (i // 2) * 1.8
    card(s, x, y, 5.9, 1.6)
    badge(s, x + 0.25, y + 0.45, "!", AMBER, 0.6)
    text(s, x + 1.05, y + 0.2, 4.7, 0.55, p_, 17, DARK, True)
    text(s, x + 1.05, y + 0.8, 4.7, 0.7, "→ " + f, 15)

# 14 conclusion ------------------------------------------------------------
s = page("結論與未來展望", "謝謝聆聽，歡迎提問。", dark=True)
text(s, 0.9, 1.6, 6.0, 4.8, [
    [("完成", {"bold": True, "color": AMBER, "size": 22})],
    "不另購硬體，以 IoTtalk 串起 11 種裝置模型、14 條 Join",
    "Discord、語音、網頁共用單一控制器",
    "命令與事件具去重、過期與確認",
    "影像、語音、定位皆以隱私優先"], 17, WHITE, space=10)
text(s, 7.2, 1.6, 5.4, 4.8, [
    [("未來", {"bold": True, "color": AMBER, "size": 22})],
    "喚醒詞與 LLM 結構化工具呼叫（仍限白名單）",
    "Bulb／GPS 固定 ID，免重新綁定",
    "每個裝置獨立的命令佇列",
    "系統性量測辨識率與延遲",
    "離席時自動暫停專注計時"], 17, WHITE, space=10)
text(s, 0.9, 6.5, 11.5, 0.6, "Q & A", 24, MINT, True)

prs.save(OUT)
print("wrote", OUT, len(prs.slides), "slides")
