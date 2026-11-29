"""docs/SmartLife_期末簡報.pptx (python-pptx, .venv-docs). 17 slides, 16:9, with Dashboard screenshots (docs/shots).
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
SHOTS = DOCS / "shots"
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
text(s, 0.9, 1.7, 11.5, 1.0, "SmartLife Desktop", 48, WHITE, True)
text(s, 0.9, 2.75, 11.5, 0.8, "基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統",
     26, MINT)
for i, (lbl, t) in enumerate([("D", "Discord"), ("W", "Dashboard"),
                              ("I", "IoTtalk 自動化")]):
    badge(s, 0.9 + i * 2.6, 4.15, lbl, TEAL if i != 2 else AMBER)
    text(s, 1.6 + i * 2.6, 4.2, 1.9, 0.6, t, 16, WHITE)
text(s, 0.9, 5.6, 11.5, 0.9, ["物聯網應用設計與實作　｜　國立陽明交通大學",
                              "學號 314833008　｜　IoTtalk Project：SmartLife_314833008"],
     16, MINT)


def shot(s, name, x, y, w=None, h=None, caption=None):
    """Screenshot from docs/shots, fitted into the box (w x h inches), centred, thin border."""
    from PIL import Image
    iw, ih = Image.open(SHOTS / name).size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    pic = s.shapes.add_picture(str(SHOTS / name), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2),
                               Inches(pw), Inches(ph))
    pic.line.color.rgb = GRAY
    pic.line.width = Pt(0.75)
    if caption:
        text(s, x, y + (h + ph) / 2 + 0.05, w, 0.4, caption, 12, MUTED, align=PP_ALIGN.CENTER)
    return pic


def table(s, x, y, widths, rows, h=0.5, fs=14):
    tbl = s.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y),
                             Inches(sum(widths)), Inches(h * len(rows))).table
    for c, wdt in enumerate(widths):
        tbl.columns[c].width = Inches(wdt)
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = DARK if r == 0 else (LIGHT if r % 2 else WHITE)
            cell.text_frame.paragraphs[0].text = ""
            run = cell.text_frame.paragraphs[0].add_run()
            run.text = val
            col = WHITE if r == 0 else {"PASS": GREEN, "NOT_RUN": AMBER, "BLOCKED": AMBER}.get(val, INK)
            font(run, fs, col, r == 0 or val in ("PASS", "NOT_RUN", "BLOCKED"))
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE


def grid(s, items, cols=3, y0=1.5, h=2.5, gap=0.25):
    w = (12.1 - gap * (cols - 1)) / cols
    for i, (ic, hd, b) in enumerate(items):
        x = 0.6 + (i % cols) * (w + gap)
        y = y0 + (i // cols) * (h + gap)
        card(s, x, y, w, h)
        text(s, x + 0.3, y + 0.25, 0.8, 0.7, ic, 26)
        text(s, x + 1.05, y + 0.3, w - 1.3, 0.6, hd, 20, DARK, True)
        text(s, x + 0.3, y + 1.0, w - 0.6, h - 1.1, b.split("\n"), 14)


# 2 motivation ------------------------------------------------------------
s = page("動機：電腦是每天用最久的「IoT 裝置」",
         "參考 NTTU Hikari 專題，但不買硬體；2026-11-26 範圍調整為以 Windows 電腦為核心，語音與 GPS 取消。")
cards = [("不另購硬體", "使用課程 Cyber Device、既有 M2 氣象站、IoTtalk Bulb 與電腦本身"),
         ("IoTtalk 實際參與", "每個命令與裝置事件都經 Join 轉送；規則與舒適度直接在 IoTtalk 函式中計算"),
         ("以電腦為中心", "讀書、休息、分心、資源使用都發生在電腦上，最值得自動化"),
         ("安全優先", "破壞性操作預設只預覽，需 Discord confirm:True；測試只動 pc_test 資料夾")]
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
s = page("IoTtalk 實作規模", "數字皆為實際 Project 內容（專案快照）與 bot 註冊數。")
stats = [("19", "裝置物件"), ("33", "Joins"), ("100", "Slash Commands（上限）"),
         ("30", "離線測試檔 PASS")]
for i, (n, l) in enumerate(stats):
    x = 0.6 + i * 3.05
    card(s, x, 1.7, 2.8, 2.3, MINT)
    text(s, x, 1.85, 2.8, 1.3, n, 60, DARK, True, PP_ALIGN.CENTER)
    text(s, x, 3.15, 2.8, 0.6, l, 16, MUTED, align=PP_ALIGN.CENTER)
text(s, 0.6, 4.4, 12.1, 2.6, [
    [("電腦端裝置：", {"bold": True}), ("TimerBridge、SmartTimer、MusicPlayer、PCAgent、FunHub、"
                                      "MarketWatch、SceneController、InfoHub、AutoEngine", {})],
    [("專案畫面：", {"bold": True}), ("AutoEngine 把即時狀態寫在 DF 名稱上（csmapi set_alias），例：RuleFired-O｜2/5 條成立", {})],
    [("既有裝置：", {"bold": True}), ("DiscordBridge → Bulb、M2 → WeatherReceiver_v2（Join 2／3／5／6／7 不動）", {})],
    [("命令匯流：", {"bold": True}), ("TimerCommand-I → *Control-O／*Request-O／FlowCommand-O", {})],
    [("事件回流：", {"bold": True}), ("各裝置 *-I → TimerNotify-O → Discord／Dashboard", {})]],
     16, bullet=True)

# 5 protocol ------------------------------------------------------------------
s = page("命令／事件協定：一定經過 IoTtalk",
         "只有 TimerBridge ODF 收到（received=1）的事件才會通知 Discord，因此每個通知都證明資料走過 IoTtalk。")
steps = ["Discord／網頁／流程", "SQLite 命令佇列", "TimerCommand-I", "Join → *-O",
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

# 6 timer & life ----------------------------------------------------------------
s = page("SmartTimer、音樂與燈光", "所有計時與音樂命令都經 IoTtalk；音樂只播放合法來源。")
grid(s, [("⏱", "專注／休息", "/study /break /pomodoro\n藍燈 → 綠燈；離開電腦自動暫停"),
         ("🔔", "提醒", "/remind /water /alarm\n台灣時區；每日／每週總結"),
         ("✅", "待辦與行事曆", "/todo_*、/calendar\n重啟後資料仍在"),
         ("🎵", "本機音樂", "播放、暫停、上下首、音量\n先回已送出，再回已執行"),
         ("🎧", "Spotify", "官方歌單連結＋Windows 媒體控制\n不用 Web API、不轉播"),
         ("💡", "燈光與 M2", "Bulb 顏色亮度；M2 過期 30 秒即標示\n註明為遠端量測")])

# 7 pc ------------------------------------------------------------------
s = page("PC Monitor 與 Desktop Controller", "破壞性操作必須明確授權；Dashboard 只能預覽或操作測試資料夾。")
grid(s, [("📊", "監控", "CPU、RAM、磁碟、網路、程序\n吃滿 CPU、連續使用太久會提醒"),
         ("📵", "防分心", "分心網站／程式統計與每日上限\n讀書時自動專注模式（選用）"),
         ("🖥", "控制", "音量、通知、允許清單開程式\n鎖定、關螢幕"),
         ("🧹", "清理", "預設只預覽；confirm:True 才刪除\n測試只操作 pc_test/"),
         ("📸", "關閉前截圖", "關閉視窗前在本機存截圖\n不上傳"),
         ("🩺", "/health", "服務、IoTtalk、網路、裝置往返秒數\n一次檢查")])

# 8 hubs -------------------------------------------------------------------
s = page("FunHub、MarketWatch、InfoHub", "三個新 IoTtalk 裝置，各有自己的命令 ODF 與結果 IDF。")
grid(s, [("🔮", "FunHub", "塔羅、星座官方連結、梗圖\n幸運色 → Bulb、學習扭蛋、每日問答"),
         ("💹", "MarketWatch", "幣安公開行情、台股\n走勢圖、價格警示（不交易）"),
         ("🌦", "InfoHub", "天氣、地震、匯率、新聞、公車\n臺鐵／高鐵（票價、座位）、演唱會、星鐵／鳴潮")], h=3.0)
text(s, 0.6, 4.9, 12.1, 2.0, [
    "Join 22／23、24／25、28／29：TimerCommand-I → 裝置 ODF；結果 IDF → TimerNotify-O",
    "資料來源：中央氣象署、Open-Meteo、TDX、幣安、臺灣證交所等公開 API",
    "行情與運勢僅供參考或娛樂，不構成建議"], 16, bullet=True)

# 8b transit & concerts ---------------------------------------------------------
s = page("InfoHub：車票、剩餘座位、演唱會",
         "TDX：高鐵每一班的座位等級（官方只公開有位／少量／售完）；臺鐵沒有公開座位。演唱會：文化部開放資料＋KKTIX。結果經 IoTtalk 回傳成表格。")
shot(s, "info_hsr_seats.png", 0.5, 1.3, 6.3, 4.6, "高鐵臺北→左營（隔天 08:00 後）：票價與每班座位等級")
shot(s, "info_concert.png", 7.0, 1.3, 5.8, 4.6, "演唱會：依時間排序，點名稱到官方售票頁")
text(s, 0.6, 6.4, 12.1, 0.8, "可查任一天（明天、12/05）｜臺鐵：票價、誤點、山海線、設施｜系統不代訂、不搶票", 15, DARK, True,
     PP_ALIGN.CENTER)

# 8c gacha & games ----------------------------------------------------------------
s = page("學習扭蛋與星鐵／鳴潮",
         "讀書計時完成得抽卡券；兩種保底規則；卡片全部原創（程式繪製），不用遊戲角色或美術。抽卡規劃是精確機率（動態規劃），不是模擬。")
shot(s, "gacha_all_cards.png", 0.5, 1.3, 4.6, 5.6, "18 張原創卡面（5★ 金、4★ 紫、3★ 藍）")
text(s, 5.4, 1.35, 7.4, 2.4, [
    "讀書計時完成 → SmartTimer 事件 → IoTtalk → FunHub 發 1 張抽卡券",
    "星穹式：0.6%、第 74 抽起遞增、90 抽保底；鳴潮式：0.8%、第 66 抽起遞增、80 抽保底",
    "各自計算保底、50:50 與大保底，每週輪替 UP 卡",
    "星鐵／鳴潮：官方 YouTube 最新影片、角色／版本影片連結、抽卡規劃"], 15, bullet=True)
shot(s, "fun_games.png", 5.4, 4.0, 7.4, 2.6, "鳴潮抽卡規劃：保底 20、3200 星聲、2 張 → 拿到 UP 機率 9%")

# 9 iottalk compute ------------------------------------------------------------
s = page("在 IoTtalk 上運算：IDF 函式與多輸入 Join",
         "本機只送資料；判斷寫在 IoTtalk 的函式裡，改函式就能改行為。")
rows = [("Join", "輸入", "函式", "輸出"),
        ("30", "降雨機率 RainProb-I", "IDF 函式 rainalert", "≥60% → 帶傘提醒"),
        ("31", "M2 溫度＋室外溫度", "Join 函式 tempdiff", "室內外溫差"),
        ("34", "情境快照 Context-I", "IDF 函式 autorules", "成立的規則 → RuleFired-O"),
        ("37", "M2 溫度＋濕度＋CO₂", "Join 函式 comfort", "舒適度 0–100"),
        ("32／33", "SimPanel（不綁定）", "Simulation 示範", "Bulb 顏色、降雨提醒")]
table(s, 0.6, 1.5, [1.2, 3.6, 3.4, 3.9], rows, 0.62, 15)
text(s, 0.6, 5.5, 12.1, 1.5, [
    "每天 05:00 平台重置：自動重新綁定並開啟專案",
    "05:20 專案快照：與 Git 中的基準比對 Join、函式原始碼、參數順序，有差異才通知"], 16, bullet=True)

# 10 autoengine ----------------------------------------------------------------
s = page("AutoEngine：主動情境規則＋多步驟流程",
         "規則在 IoTtalk Join 34 判斷；流程只能用 automation.py 內固定的安全步驟。")
steps = ["情境快照\n每 15 秒", "Context-I", "Join 34\n判斷規則", "RuleFired-O", "多步驟流程", "Discord＋按鈕"]
for i, st in enumerate(steps):
    x = 0.6 + i * 2.08
    card(s, x, 1.5, 1.8, 1.2, MINT if i in (2, 4) else LIGHT)
    text(s, x, 1.5, 1.8, 1.2, st.split("\n"), 14, DARK, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, space=2)
    if i < len(steps) - 1:
        arrow(s, x + 1.8, 1.95, 0.28)
text(s, 0.6, 3.1, 6.0, 3.9, [
    [("規則", {"bold": True, "color": DARK, "size": 18})],
    "條件：CO₂、溫濕度、降雨、時間、星期、讀書中、CPU、閒置、公車、舒適度",
    "預測：CO₂ 趨勢、30 分鐘後預測、異常程度",
    "上升邊緣觸發＋冷卻＋暫停，不會重複轟炸",
    "一句中文建規則：「如果濕度超過 95 就提醒我開除濕機」"], 15)
text(s, 6.85, 3.1, 5.9, 3.9, [
    [("流程（9 種）", {"bold": True, "color": DARK, "size": 18})],
    "提醒、通風、下雨、離開、早晨、深度工作、CPU 過熱…",
    "每步經 IoTtalk 送出並等待裝置回應，失敗重試一次",
    "燈光暫存與還原、漸變、等待事件、條件跳過",
    "Discord 按鈕：停止流程／暫停 1 小時／停用規則"], 15)

# 10b flows & habits ------------------------------------------------------------
s = page("流程設計與習慣建議",
         "自己組流程，但裝置動作只能從固定清單挑；習慣建議從近 28 天紀錄找固定時段，使用者按採用才建立規則。")
shot(s, "flows.png", 0.5, 1.3, 8.4, 5.3, "流程編輯器（7 步自訂流程）、我的流程、習慣建議")
text(s, 9.2, 1.4, 3.6, 5.4, [
    [("流程編輯器", {"bold": True, "color": DARK, "size": 18})],
    "最多 20 步：訊息、通知、燈光、漸變、等待、等條件、等事件、裝置動作",
    "可手動執行，也可給規則用；每步經 IoTtalk Join 35",
    [("習慣建議", {"bold": True, "color": DARK, "size": 18})],
    "例：11 點左右室溫常超過 28 °C → 先提醒",
    "按「採用」才建立；「忽略」不再出現"], 14)

# 11 dashboard -------------------------------------------------------------
s = page("Web Dashboard（React＋Tailwind CSS）",
         "網頁按鈕只送白名單意圖給 bot，由同一個控制器經 IoTtalk 執行。")
shot(s, "overview.png", 0.5, 1.3, 7.9, 4.9, "總覽：裝置經 IoTtalk 回報時間、最新 Discord 訊息（Spotify 內容已模糊）")
text(s, 0.6, 6.55, 7.8, 0.6, "11 個分頁：總覽、生活、電腦、娛樂、行情、資訊、IoTtalk、自動化、流程設計、紀錄、設定", 13, MUTED)
text(s, 8.6, 1.6, 4.1, 5.3, [
    [("安全", {"bold": True, "size": 20, "color": DARK})],
    "只綁定 127.0.0.1",
    "CSP script-src 'self'",
    "白名單 API、數值範圍檢查",
    [("技術", {"bold": True, "size": 20, "color": DARK})],
    "React 19、Vite 7、Tailwind 4",
    "Flask 提供 API 與建置後的網頁",
    "舊版介面保留在 /classic"], 15)

# 12 tests -----------------------------------------------------------------
s = page("測試結果", "只列實際測試；不提供延遲或準確率統計，因為沒有系統性量測。")
for i, (n, l, c) in enumerate([("30/30", "離線測試檔 PASS", GREEN),
                               ("40/40", "端到端項目 PASS（11/26）", GREEN),
                               ("8＋9", "進階功能真實驗證 PASS（11/27–29）", GREEN)]):
    x = 0.6 + i * 4.1
    card(s, x, 1.5, 3.85, 1.9, MINT)
    text(s, x, 1.55, 3.85, 1.1, n, 48, c, True, PP_ALIGN.CENTER)
    text(s, x, 2.7, 3.85, 0.5, l, 15, MUTED, align=PP_ALIGN.CENTER)
text(s, 0.6, 3.8, 6.0, 3.2, [
    [("PASS 例", {"bold": True, "color": DARK, "size": 18})],
    "Bulb、M2、計時、音樂、電腦 7 項、桌面 8 項",
    "FunHub 7 項、行情 6 項、情境 4 項",
    "AutoEngine 往返、11 步流程、Discord 按鈕、Join 37",
    "自訂流程、DF 狀態名稱、高鐵座位、演唱會、星鐵／鳴潮、扭蛋",
    "Demo 錄影 14:56，75 段旁白（本機 Qwen3-TTS）"], 15)
text(s, 6.85, 3.8, 5.9, 3.2, [
    [("NOT_RUN／BLOCKED", {"bold": True, "color": AMBER, "size": 18})],
    "讀書自動專注模式：離線 PASS，真實情境未測",
    "每日重置後 Bulb 自動綁定：平台網頁需手動"], 15)

# 13 problems -------------------------------------------------------------
s = page("技術問題與修正", "這些問題都在實作中真實遇到並解決。")
probs = [("Luminance 數值被縮放", "Join 3 固定 100，亮度乘進 RGB"),
         ("每天 05:00 平台重置、專案被停止", "自動重新綁定＋開啟專案＋每日設定比對"),
         ("DM 網頁只存到 IDF", "classgui /save_device_model 存完整 DM"),
         ("多輸入 Join 參數順序", "明確指定 join_index，用已知輸出 100 驗證"),
         ("規則冷卻後不再觸發", "只有觸發或已成立時才保持「成立」狀態"),
         ("多裝置共用命令佇列", "target／source 分流＋claim_command 驗證")]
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
    "不另購硬體，以 IoTtalk 串起 19 個裝置物件、33 條 Join",
    "規則、舒適度、降雨、溫差在 IoTtalk 函式中運算",
    "命令與事件具去重、過期與確認",
    "平台每日重置後自動恢復並比對設定"], 17, WHITE, space=10)
text(s, 7.2, 1.6, 5.4, 4.8, [
    [("未來", {"bold": True, "color": AMBER, "size": 22})],
    "Bulb 固定 ID，免每日重新綁定",
    "每個裝置獨立的命令佇列",
    "系統性量測延遲與規則誤觸發率",
    "跨 IoTtalk 伺服器交換資料"], 17, WHITE, space=10)
text(s, 0.9, 6.5, 11.5, 0.6, "Q & A", 24, MINT, True)

prs.save(OUT)
print("wrote", OUT, len(prs.slides), "slides")
