"""docs/SmartLife_期末簡報.pptx (python-pptx, .venv-docs), 16:9, editable shapes.

Style: Open Design "knowledge-arch-blueprint" deck (D:/open-design/design-templates/
html-ppt-knowledge-arch-blueprint): cream paper #F0EAE0, one rust accent #B5392A,
48px blueprint grid, 2px black hard cards, one raised rust card per pipeline,
letter-spaced eyebrow labels, rust "key insight" callout, zero gradients.

Covers the course checklist (2026-12-16 planning / 2026-12-23 video): purpose
story, input -> IoTtalk -> output architecture, IoTtalk GUI connection page,
demo plan, division of labour (to be filled by the team), cross-group interface.
Real results only (docs/REPORT.md, CHANGELOG.md). Speaker notes on every slide.
Two versions from one script:
  .venv-docs\\Scripts\\python.exe tools\\make_slides.py proposal  -> docs/SmartLife_提案簡報.pptx
      12/16 planning deck: story, architecture, IoTtalk GUI, plan, cross-group call,
      timeline, risks, division of labour. No results / screenshots-of-results slides.
  .venv-docs\\Scripts\\python.exe tools\\make_slides.py           -> docs/SmartLife_期末簡報.pptx
      12/23 final deck with protocol, UI screenshots, pose, test results, limits.
An extra argument ending in .pptx names the output file in docs/ instead
(e.g. `make_slides.py proposal SmartLife_提案簡報3.pptx`).
"""
import sys
import re
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PROPOSAL = "proposal" in sys.argv[1:]
OUT = next((DOCS / arg for arg in sys.argv[1:] if arg.endswith(".pptx")),
           DOCS / ("SmartLife_提案簡報.pptx" if PROPOSAL else "SmartLife_期末簡報.pptx"))

CREAM = RGBColor(0xF0, 0xEA, 0xE0)
GRID = RGBColor(0xE6, 0xDD, 0xCF)
RUST = RGBColor(0xB5, 0x39, 0x2A)
INK = RGBColor(0x14, 0x14, 0x14)
PAPER = RGBColor(0xFF, 0xFF, 0xFF)
MUTED = RGBColor(0x6B, 0x62, 0x59)
HAIR = RGBColor(0xC9, 0xBF, 0xB1)
TINT = RGBColor(0xF7, 0xE4, 0xE0)       # rust tint for table header rows
OK = RGBColor(0x2E, 0x7D, 0x32)
CJK, LATIN, MONO = "Microsoft JhengHei", "Segoe UI", "Consolas"
FOOT = "SMARTLIFE DESKTOP · 314833008 · " + ("PROPOSAL 2026.12.16" if PROPOSAL else "FINAL 2026.12.23")

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5
X0, XW = 0.65, 12.03                      # content left edge / width
PAGES = []                                # (slide, eyebrow shape, label, only), numbered at the end


# ---------------------------------------------------------------- primitives
def setfont(run, size, color=INK, bold=False, latin=LATIN, ea=CJK, spc=None):
    f = run.font
    f.size, f.bold, f.name = Pt(size), bold, latin
    f.color.rgb = color
    rpr = run._r.get_or_add_rPr()
    for tag, face in (("a:ea", ea), ("a:cs", ea)):
        el = rpr.find(qn(tag))
        if el is None:
            el = rpr.makeelement(qn(tag), {})
            rpr.append(el)
        el.set("typeface", face)
    if spc:
        rpr.set("spc", str(spc))


def text(s, x, y, w, h, paras, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, space=4, mono=False, spc=None, bullet=False, line=None):
    """paras: str | [para]; para: str | [(text, {size,color,bold,mono})]."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap, tf.vertical_anchor = True, anchor
    tf.margin_left = tf.margin_right = Inches(0.02)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    for i, para in enumerate([paras] if isinstance(paras, str) else paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment, p.space_after = align, Pt(space)
        if line:
            p.line_spacing = line
        if bullet:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", "190500")
            pPr.set("indent", "-190500")
            bu = pPr.makeelement(qn("a:buChar"), {"char": "■"})
            pPr.append(bu)
        for seg, o in (para if isinstance(para, list) else [(para, {})]):
            r = p.add_run()
            r.text = seg
            m = o.get("mono", mono)
            setfont(r, o.get("size", size), o.get("color", color), o.get("bold", bold),
                    MONO if m else LATIN, MONO if m else CJK, o.get("spc", spc))
    return tb


def box(s, x, y, w, h, fill=PAPER, border=INK, weight=2.0, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.shadow.inherit = False
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if border is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb, sh.line.width = border, Pt(weight)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    return sh


def hline(s, x, y, w, color=HAIR, weight=0.75):
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y), Inches(x + w), Inches(y))
    ln.line.color.rgb, ln.line.width = color, Pt(weight)
    return ln


def arrow(s, x1, y1, x2, y2, color=INK, weight=1.75, dash=False):
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    ln.line.color.rgb, ln.line.width = color, Pt(weight)
    lnx = ln.line._get_or_add_ln()
    lnx.append(lnx.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    if dash:
        lnx.append(lnx.makeelement(qn("a:prstDash"), {"val": "dash"}))
    return ln


def eyebrow(s, x, y, label, color=RUST, w=8):
    return text(s, x, y, w, 0.3, label, 10.5, color, True, spc=300)


def card(s, x, y, w, h, step, title, body, raised=False, title_size=17, body_size=11.5):
    """Pipeline / feature card. raised = the one rust card, shifted up like the template."""
    if raised:
        y -= 0.1
    box(s, x, y, w, h, RUST if raised else PAPER, None if raised else INK)
    fg, sub = (PAPER, RGBColor(0xF6, 0xD5, 0xCF)) if raised else (INK, MUTED)
    tall = h >= 1.6                       # short cards: tighter stack
    ey, ty, by = (0.18, 0.45, 0.98) if tall else (0.1, 0.32, 0.68)
    eyebrow(s, x + 0.2, y + ey, step, sub, w - 0.4)
    text(s, x + 0.2, y + ty, w - 0.4, 0.45, title, title_size, fg, True)
    if body:
        text(s, x + 0.2, y + by, w - 0.4, h - by - 0.08, body, body_size, fg, space=3)


def insight(s, x, y, w, h, body, label="KEY INSIGHT"):
    box(s, x, y, w, h, RUST, None, radius=0.08)
    eyebrow(s, x + 0.22, y + 0.17, label, RGBColor(0xF6, 0xD5, 0xCF), w - 0.44)
    text(s, x + 0.22, y + 0.45, w - 0.44, h - 0.55, body, 13, PAPER, True, space=3)


def picture(s, path, x, y, w, h, caption=None, border=True):
    """Fit inside the box, centred; thin ink border; caption under the image."""
    path = Path(path)
    iw, ih = Image.open(path).size
    k = min(w / iw, h / ih)
    pw, ph = iw * k, ih * k
    px, py = x + (w - pw) / 2, y + (h - ph) / 2
    pic = s.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        pic.line.color.rgb, pic.line.width = INK, Pt(1.5)
    if caption:
        text(s, x, py + ph + 0.06, w, 0.35, caption, 10, MUTED, align=PP_ALIGN.CENTER)
    return pic


def table(s, x, y, widths, rows, rh=0.36, fs=11, mono_cols=(), status_col=None):
    t = s.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y),
                           Inches(sum(widths)), Inches(rh * len(rows))).table
    tblPr = t._tbl.tblPr
    style = tblPr.find(qn("a:tableStyleId"))
    if style is None:
        style = tblPr.makeelement(qn("a:tableStyleId"), {})
        tblPr.append(style)
    style.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"          # "No Style, Table Grid"
    for c, wd in enumerate(widths):
        t.columns[c].width = Inches(wd)
    for r, row in enumerate(rows):
        t.rows[r].height = Inches(rh)
        for c, val in enumerate(row):
            cell = t.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = INK if r == 0 else (PAPER if r % 2 else CREAM)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.text = ""
            run = p.add_run()
            run.text = str(val)
            col = PAPER if r == 0 else INK
            bold = r == 0
            if r and status_col == c:
                col = OK if val == "PASS" else RUST
                bold = True
            m = r > 0 and c in mono_cols
            setfont(run, fs, col, bold, MONO if m else LATIN, MONO if m else CJK)
    return t


def grid_png():
    """48 px blueprint grid on cream paper, drawn once as a crisp background
    (connector lines pick up theme shadows and render blurry)."""
    p = ROOT / "docs" / "shots" / "_blueprint_grid.png"
    if not p.exists():
        from PIL import ImageDraw
        im = Image.new("RGB", (1600, 900), (0xF0, 0xEA, 0xE0))
        d = ImageDraw.Draw(im)
        for x in range(48, 1600, 48):
            d.line([(x, 0), (x, 900)], fill=(0xE7, 0xDF, 0xD2), width=1)
        for y in range(48, 900, 48):
            d.line([(0, y), (1600, y)], fill=(0xE7, 0xDF, 0xD2), width=1)
        im.save(p)
    return p


def slide(eyebrow_text, title, notes, sub=None, only=None):
    """Cream page with blueprint grid, eyebrow, big title (list of (text, rust?)), footer."""
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = CREAM
    s.shapes.add_picture(str(grid_png()), 0, 0, Inches(W), Inches(H))   # blueprint grid
    eb = eyebrow(s, X0, 0.42, eyebrow_text) if eyebrow_text else None
    if title:
        parts = title if isinstance(title, list) else [(title, False)]
        text(s, X0, 0.68, XW - 3.2 if sub == "narrow" else XW, 0.9,
             [[(t, {"color": RUST if hot else INK}) for t, hot in parts]], 30, INK, True)
    hline(s, X0, 6.92, XW, HAIR)
    s.notes_slide.notes_text_frame.text = notes
    PAGES.append((s, eb, eyebrow_text, only))
    return s


def numbers():
    keep = []
    ids = prs.slides._sldIdLst
    for s, eb, label, only in PAGES:
        if only and only != ("proposal" if PROPOSAL else "final"):
            sid = next(x for x in ids if x.rId and prs.part.related_part(x.rId) is s.part)
            prs.part.drop_rel(sid.rId)
            ids.remove(sid)
        else:
            keep.append((s, eb, label))
    n = 0
    for s, eb, label in keep:
        m = re.match(r"\d\d · (.*)", label or "")
        if m:
            n += 1
            eb.text_frame.paragraphs[0].runs[0].text = f"{n:02d} · {m.group(1)}"
    PAGES[:] = [k[0] for k in keep]
    total = len(PAGES)
    for i, s in enumerate(PAGES, 1):
        text(s, X0, 7.0, 6, 0.3, FOOT, 9, MUTED, spc=200)
        text(s, W - X0 - 2, 7.0, 2, 0.3, f"{i:02d} / {total:02d}", 9, MUTED, align=PP_ALIGN.RIGHT, spc=200)


SHOT = DOCS / "shots"
TEAM = DOCS / "team"
FIGS = DOCS / "paper" / "figs"

# ======================================================================= 1
s = slide(("PROPOSAL · 期末專題提案（12/16）" if PROPOSAL else "IOT FINAL PROJECT · 物聯網應用設計與實作"), None,
          "開場。SmartLife Desktop 把 Windows 電腦本身變成 IoTtalk 裝置：Discord 和網頁控制台下的每個指令，"
          "都經過 IoTtalk 的 IDF、Join、ODF 才送到燈泡、電腦、音樂和資訊服務，裝置的回報也經 IoTtalk 回來。")
text(s, X0, 1.0, 9, 2.4, [[("SmartLife ", {"color": INK}), ("Desktop", {"color": RUST})],
                          [("把電腦變成 IoTtalk 裝置", {"color": INK})]], 50, INK, True, space=0, line=1.0)
text(s, X0, 3.65, 8.6, 0.9, "基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統：Discord、網頁控制台、M2 氣象站與"
     "Webcam 的資料全部經 IoTtalk 轉送與運算。", 15, MUTED, line=1.2)
insight(s, 9.75, 1.0, 2.93, 1.3, "所有指令都經過 IoTtalk；連規則判斷都在 Join 函式裡執行。")
hline(s, X0 + 3.1, 4.72, XW - 3.1)
eyebrow(s, X0, 4.6, "PIPELINE · END-TO-END", MUTED)
steps = [("STEP 01", "輸入", "Discord 斜線指令、網頁控制台、M2、Webcam", False, 2.75),
         ("STEP 02", "IDF", "Python DA 把指令或感測值送進 IoTtalk", False, 2.75),
         ("STEP 03 · CORE", "IoTtalk Join", "46 條 Join；IDF／Join 函式在伺服器上運算", True, 3.4),
         ("STEP 04", "ODF → 裝置", "燈泡、電腦、音樂、通知；結果再回報", False, 2.75)]
x = X0
for st, t, b, hot, w in steps:
    card(s, x, 5.0, w, 1.7, st, t, b, hot)
    x += w + 0.13
text(s, X0, 3.18, 9, 0.4, [[("國立陽明交通大學　｜　學號 314833008　｜　IoTtalk 專案 ", {}),
                           ("SmartLife_314833008", {"mono": True})]], 13, MUTED)

# ======================================================================= 2
s = slide("01 · PURPOSE", [("一個在電腦前讀書的人，", False), ("需要什麼？", True)],
          "故事：使用者是在宿舍用電腦讀書的學生。四個痛點：分心、久坐姿勢、環境不舒服、生活雜事分散在很多 App。"
          "我們的做法是不另外買硬體，把電腦本身、課程提供的 Bulb 與 M2 氣象站都變成 IoTtalk 裝置，用規則把它們串起來。")
text(s, X0, 1.55, 7.5, 0.9, "目標使用者是每天在電腦前讀書、寫程式的學生。我們不另購感測器，只用電腦、Webcam、"
     "課程的 Bulb 與 M2 氣象站，讓它們透過 IoTtalk 互相合作。", 15, MUTED, line=1.25)
pains = [("PAIN 01", "容易分心", "手機、聊天、遊戲視窗；讀書計時一結束就忘記休息"),
         ("PAIN 02", "姿勢與久坐", "低頭看手機、離開座位、駝背，自己察覺不到"),
         ("PAIN 03", "環境不舒服", "CO₂ 升高、悶熱潮濕會讓人想睡，但沒有人提醒"),
         ("PAIN 04", "雜事分散", "天氣、交通、提醒、音樂分散在很多 App 裡")]
for i, (st, t, b) in enumerate(pains):
    card(s, X0 + i * 3.03, 2.75, 2.9, 1.9, st, t, b)
hline(s, X0, 5.0, XW)
eyebrow(s, X0, 5.12, "OUR ANSWER", RUST)
text(s, X0, 5.42, 8.3, 1.4, [
    [("讀書：", {"bold": True}), ("計時開始時 Bulb 變藍、播專注音樂、縮小聊天視窗；結束時經 IoTtalk 通知休息", {})],
    [("姿勢：", {"bold": True}), ("Webcam 只在本機推論，低頭、離座、姿勢不良的事件經 IoTtalk 提醒", {})],
    [("環境：", {"bold": True}), ("M2 的溫度、濕度、CO₂ 在 IoTtalk Join 函式算出舒適度，不舒服就提醒", {})]],
    13, INK, space=5)
insight(s, 9.4, 5.15, 3.28, 1.55, "電腦本身就是 IoT 裝置：輸入、運算、輸出都能接上 IoTtalk。", "IDEA")

# ======================================================================= 3
s = slide("02 · RELATED WORK", [("相關研究與", False), ("技術基礎", True)],
          "技術基礎：IoTtalk 的核心概念是 IDF 與 ODF 透過 Join 連接，可以在 Join 上掛函式做轉換，這張圖是依論文 [1] 的概念重畫。"
          "姿態辨識使用 Google 的 BlazePose [4]（MediaPipe），在本機即時推論 33 個關鍵點。"
          "其他用到的函式庫、開放資料與 Windows 介面列在左邊的表裡，對應參考文獻 [5] 到 [7]。")
table(s, X0, 1.6, [2.45, 3.5, 0.8], [
    ["技術", "在本專題的角色", "文獻"],
    ["IoTtalk 平台", "IDF／ODF 經 Join 連接，Join 函式判斷規則", "[1] [2]"],
    ["MediaPipe BlazePose", "本機推論 33 個關鍵點，不上傳影像", "[3] [4]"],
    ["discord.py、psutil、SQLite", "Discord 指令、電腦監控、資料儲存", "[5]"],
    ["氣象署、TDX 開放資料", "天氣與交通資訊", "[6]"],
    ["Windows 媒體工作階段", "背景音樂控制，不用 Spotify Web API", "[7]"]], rh=0.55, fs=11.5)
eyebrow(s, 7.75, 1.6, "FIG 1 · IOTTALK 概念（依 [1] 重繪）", MUTED, 5)
bx = 7.75
box(s, bx, 2.0, 1.3, 1.05)
text(s, bx, 2.2, 1.3, 0.8, [[("Device A", {"bold": True})], [("IDF", {"mono": True, "color": RUST})]], 12, INK, align=PP_ALIGN.CENTER)
box(s, bx + 1.65, 1.9, 1.6, 1.25, RUST, None)
text(s, bx + 1.65, 2.15, 1.6, 0.9, [[("IoTtalk", {"bold": True})], [("Join + 函式", {})]], 12, PAPER, align=PP_ALIGN.CENTER)
box(s, bx + 3.6, 2.0, 1.3, 1.05)
text(s, bx + 3.6, 2.2, 1.3, 0.8, [[("Device B", {"bold": True})], [("ODF", {"mono": True, "color": RUST})]], 12, INK, align=PP_ALIGN.CENTER)
arrow(s, bx + 1.3, 2.52, bx + 1.65, 2.52)
arrow(s, bx + 3.25, 2.52, bx + 3.6, 2.52)
text(s, bx, 3.25, 4.93, 0.6, "裝置只描述自己的輸入／輸出（DF）；換連線只改 Join，不改裝置程式。", 10.5, MUTED)
eyebrow(s, 7.75, 3.95, "FIG 2 · BLAZEPOSE [4] 關鍵點（本專題畫面）", MUTED, 5)
picture(s, FIGS / "pose_demo.png", 7.75, 4.28, 4.93, 2.35,
        "示範人物：Wikimedia Commons 公有領域影片（CDC），非本人")

# ======================================================================= 4
s = slide("03 · ARCHITECTURE", [("輸入 → ", False), ("IoTtalk", True), (" → 輸出", False)],
          "系統架構。左邊是所有輸入：Discord、網頁控制台、M2、Webcam、計時排程，以及別組的 IDF。"
          "中間全部經過 IoTtalk 專案 SmartLife_314833008，共 46 條 Join、19 個裝置模型。右邊是輸出：燈泡、Windows 電腦、"
          "本機音樂、通知，以及別組的 ODF。命令走 TimerCommand-I，事件走 TimerNotify-O，沒有繞過 IoTtalk 的捷徑。")
ins = ["Discord 斜線指令（100 個）", "網頁控制台＋AI 聊天", "M2 微氣象站", "戶外氣象站（氣象署 876 站可切換）",
       "Webcam 姿態（本機推論）", "電腦耗電（nvidia-smi＋CPU）",
       "計時器・提醒・鬧鐘"] + ([] if PROPOSAL else ["別組的 IDF"])
outs = ["IoTtalk Bulb（顏色、亮度）", "Windows（音量、通知、視窗）", "本機音樂播放器", "Discord／控制台通知",
        "生活資訊＋AI 助理回答", "電費與省電提醒"] + ([] if PROPOSAL else ["別組的 ODF"])
eyebrow(s, X0, 1.55, "INPUT · IDF", MUTED, 3.4)
eyebrow(s, 9.28, 1.55, "OUTPUT · ODF", MUTED, 3.4)
for i, t in enumerate(ins):
    y = 1.9 + i * min(0.8, 4.4 / max(len(ins) - 1, 1))
    box(s, X0, y, 3.4, 0.62)
    text(s, X0 + 0.15, y, 3.1, 0.62, t, 12.5, INK, True, anchor=MSO_ANCHOR.MIDDLE)
    arrow(s, X0 + 3.4, y + 0.31, 4.55, 1.9 + 2.4)
for i, t in enumerate(outs):
    y = 1.9 + i * min(0.8, 4.4 / max(len(outs) - 1, 1))
    box(s, 9.28, y, 3.4, 0.62)
    text(s, 9.43, y, 3.1, 0.62, t, 12.5, INK, True, anchor=MSO_ANCHOR.MIDDLE)
    arrow(s, 8.78, 1.9 + 2.4, 9.28, y + 0.31)
box(s, 4.55, 1.85, 4.23, 4.85, RUST, None, radius=0.04)
eyebrow(s, 4.8, 2.05, "CORE · SMARTLIFE_314833008", RGBColor(0xF6, 0xD5, 0xCF), 3.8)
text(s, 4.8, 2.4, 3.8, 0.6, "IoTtalk", 30, PAPER, True)
for i, (k, v) in enumerate([("46", "條 Join"), ("19", "個裝置模型"), ("10", "個 IoTtalk 端函式")]):
    text(s, 4.8 + i * 1.3, 3.15, 1.3, 0.9, [[(k, {"size": 30, "bold": True})], [(v, {"size": 10.5})]], 12, PAPER)
text(s, 4.8, 4.35, 3.8, 2.2, [
    [("命令", {"bold": True}), ("：TimerCommand-I → Join → 各裝置 ODF", {})],
    [("事件", {"bold": True}), ("：各裝置 IDF → Join → TimerNotify-O", {})],
    [("運算", {"bold": True}), ("：規則、舒適度、降雨、溫差、電費都在 Join 函式", {})],
    [("協定", {"bold": True}), ("：event_id 去重、簽章、過期拒絕、確認回報", {})]], 11.5, PAPER, space=5)

# ======================================================================= 5
s = slide("04 · DEVICES & FEATURES", [("IoTtalk ", False), ("裝置與 DF", True), (" 一覽", False)],
          "裝置一覽。每個功能都是獨立的 IoTtalk 裝置，有自己的 IDF 與 ODF。燈泡和 M2 是課程提供的；"
          "TimerBridge 是命令與事件的總橋接；其他裝置都是我們寫的 Python DA。DF 名稱都帶學號，避免和別組衝突。")
table(s, X0, 1.5, [2.55, 3.5, 3.45, 2.53], [
    ["裝置（Device Name）", "IDF（輸入）", "ODF（輸出）", "用途"],
    ["discordbridge314833008", "DiscordColor-I、DiscordBrightness-I", "→ Bulb Color-O、Luminance-O", "燈光（Join 2、3）"],
    ["m2hw7314833008", "CO2、Humidity、Temperature", "→ WeatherReceiver message-o", "環境（Join 5–7、37、38）"],
    ["timerbridge314833008", "TimerCommand-I", "TimerNotify-O", "命令／事件總橋接"],
    ["smarttimer314833008", "TimerEvent-I", "TimerControl-O", "計時、待辦、提醒"],
    ["musicplayer314833008", "MusicStatus-I", "MusicControl-O", "本機音樂、音量"],
    ["pcagent314833008", "PCStatus-I", "PCControl-O", "電腦監控與控制"],
    ["posemonitor314833008", "Posture-I", "PoseControl-O", "Webcam 姿態（選配）"],
    ["funhub · marketwatch", "FunResult-I、MarketEvent-I", "FunRequest-O、MarketRequest-O", "娛樂、行情"],
    ["scenecontroller · infohub", "SceneResult-I、InfoResult-I", "SceneCommand-O、InfoRequest-O", "情境、生活資訊"],
    ["autoengine314833008", "Context-I、FlowResult-I", "RuleFired-O、FlowCommand-O", "規則與多步驟流程"],
    ["remotecontrol314833008", "Knob1、Knob2、Switch1", "（官方 Remote_control）", "虛擬遙控器（Join 39）"],
    ["cwastation314833008", "HC_Temperature、HC_Humidity、HC_Weather、HC_Station、HC_Compare、StationResult", "StationSelect-O（切換測站）", "戶外測站、比較、開窗建議（Join 42–50）"],
    ["powermeter314833008", "PCPower-I、PowerPrice-I、PowerResult-I", "PowerRequest-O", "耗電與電費（Join 51–54）"],
    *([] if PROPOSAL else [["smartlifelink314833008", "FocusMode-I、Comfort-I、LifeEvent-I", "PeerMessage-O、PeerValue-O", "跨組介接（Join 40、41）"]])],
    rh=0.345, fs=10, mono_cols=(0,))

# ======================================================================= 6
s = slide("05 · IOTTALK GUI", [("IoTtalk 專案", False), ("連線頁", True)],
          "IoTtalk 專案 GUI 的實際連線頁，2026-12-13 錄影時截圖，頁面很長所以分成上下兩段。左邊是 IDF，右邊是 ODF，"
          "中間的小圓圈是 Join。上段是燈泡、M2 和計時器；TimerCommand-I 一條線拉出很多 Join，送到每個裝置。"
          "下段是各功能裝置的回報。藍色名稱代表裝置已經綁定。")
picture(s, SHOT / "iottalk_gui_c.png", X0, 1.45, 4.25, 5.0, "上段：Bulb、M2、TimerBridge 命令分送")
picture(s, SHOT / "iottalk_gui_d.png", X0 + 4.4, 1.45, 4.25, 5.0, "下段：自動化、跨組、戶外測站、PowerMeter")
lx = X0 + 8.95
for i, (k, v) in enumerate([("46", "條 Join"), ("19", "個裝置模型")]):
    box(s, lx + i * 1.58, 1.45, 1.5, 1.15)
    text(s, lx + i * 1.58 + 0.15, 1.53, 1.3, 1.0, [[(k, {"size": 26, "bold": True, "color": RUST})], [(v, {"size": 10.5})]], 12, INK)
eyebrow(s, lx, 2.85, "HOW TO READ", MUTED, 3.1)
text(s, lx, 3.15, 3.08, 2.2, [[("左欄　", {"bold": True, "color": RUST}), ("IDF：裝置送進 IoTtalk 的資料", {})],
                             [("右欄　", {"bold": True, "color": RUST}), ("ODF：IoTtalk 送給裝置的資料", {})],
                             [("圓圈　", {"bold": True, "color": RUST}), ("Join：連線與函式", {})],
                             [("藍字　", {"bold": True, "color": RUST}), ("已綁定的實際裝置", {})]], 12, INK, space=7)
insight(s, lx, 5.25, 3.08, 1.2, "Bulb 名稱每天會變，只綁完整名稱，不誤綁別組燈泡。", "NOTE")

# ======================================================================= 7
s = slide("06 · COMPUTE IN IOTTALK", [("運算在 ", False), ("IoTtalk Join 函式", True), (" 裡完成", False)],
          "IoTtalk 不只是轉送資料。這些判斷都寫成 IoTtalk 的 IDF 函式或 Join 函式，在伺服器上執行："
          "降雨機率超過 60% 才發警示、M2 和氣象署的溫差、三個 M2 數值合成舒適度、CO₂ 和戶外溫度用 variant 模式抓突然的變化、"
          "瓦數和電價在 Join 53 算電費、Join 54 抓耗電暴增、"
          "三個遙控器輸入合成一個指令，以及整套自動化規則判斷。")
table(s, X0, 1.5, [1.05, 3.75, 2.2, 5.03], [
    ["Join", "輸入（IDF）", "函式", "在 IoTtalk 上做什麼"],
    ["30", "RainProb-I（降雨機率 %）", "rainalert", "≥ 60% 才輸出 RainAlert，提醒帶傘"],
    ["31", "M2 Temperature＋OutdoorTemp-I", "tempdiff（Join）", "室內 M2 減氣象署戶外溫度"],
    ["34", "Context-I（情境快照）", "autorules", "使用者的自動化規則在這裡判斷是否成立"],
    ["37", "M2 溫度＋濕度＋CO₂", "comfort（Join）", "三個輸入合成 0–100 舒適度"],
    ["38", "M2 CO₂（variant 模式）", "airjump", "IoTtalk 送「與上一筆的差」，|Δ| ≥ 15 ppm 才輸出"],
    ["39", "Knob1＋Knob2＋Switch1", "remote（Join）", "官方遙控器三個輸入合成一個指令"],
    ["42", "M2 CO₂＋戶外測站濕度＋溫度＋天氣", "windowadvice（Join）", "室內 CO₂ 高、戶外溫和沒下雨 → 建議開窗"],
    ["49", "戶外溫度（variant 模式）", "tempjump", "|Δ| ≥ 2°C 才輸出，剛切換測站不通知"],
    ["53", "PCPower-I＋PowerPrice-I", "powercost（Join）", "瓦數 × 台電累進電價 → 每小時電費與耗電等級"],
    ["54", "PCPower-I（variant 模式）", "powerjump", "|Δ| ≥ 150 W 才輸出，抓耗電暴增"],
    *([["40", "FocusMode-I", "x1", "跨組自我測試：讀書狀態 → PeerValue-O"],
       ["41", "LifeEvent-I", "x1", "跨組自我測試：生活事件 → PeerMessage-O"]] if PROPOSAL else [])],
    rh=0.37, fs=10.5, mono_cols=(2,))
insight(s, X0, 6.12, XW, 0.72, "規則判斷放在 IoTtalk：Python 只負責送情境、收結果，所以換規則不必改裝置程式。", "WHY IT MATTERS")

# ======================================================================= 8
s = slide("07 · COMMAND / EVENT PROTOCOL", [("可靠的", False), ("命令與事件", True), ("協定", False)],
          "IoTtalk 每秒推送最新值，同一筆資料可能被收到很多次。所以我們定了統一的協定：每筆命令有唯一 id，"
          "帶時間戳與簽章，過期就拒絕；裝置執行後經 IoTtalk 送確認事件，控制台才顯示「已執行」，不是只顯示「已送出」。", only="final")
steps = [("STEP 01", "送出命令", "控制台或 Discord 寫入命令佇列（SQLite）"),
         ("STEP 02", "TimerCommand-I", "TimerBridge 的 IDF 送進 IoTtalk"),
         ("STEP 03 · CORE", "Join → ODF", "IoTtalk 依 target 送到對應裝置；裝置驗證 id、簽章、時效"),
         ("STEP 04", "執行＋確認", "裝置執行後由自己的 IDF 回報 ack"),
         ("STEP 05", "TimerNotify-O", "Bot 收到確認才算已執行")]
for i, (st, t, b) in enumerate(steps):
    card(s, X0 + i * 2.42, 1.75, 2.3, 2.15, st, t, b, i == 2, title_size=15, body_size=11)
for i in range(4):
    arrow(s, X0 + i * 2.42 + 2.3, 2.8, X0 + (i + 1) * 2.42, 2.8, RUST)
table(s, X0, 4.4, [2.6, 9.43], [
    ["機制", "解決的問題"],
    ["event_id 去重", "IoTtalk 每秒重送最新值，同一事件只處理一次"],
    ["簽章＋時效", "過期或被竄改的命令直接拒絕（多主機部署也安全）"],
    ["確認回報（ack）", "區分「已送出」與「裝置已執行」"],
    ["輪流重送", "一筆遺失的事件不會卡住整個佇列"]], rh=0.42, fs=11.5, mono_cols=(0,))

# ======================================================================= 9
s = slide("08 · WEB DASHBOARD", [("網頁控制台：", False), ("主要操作介面", True)],
          "網頁控制台是主要的操作介面，有 12 個分頁。左邊是總覽：裝置在線狀態、IoTtalk 資料流、最新 Discord 訊息。"
          "右邊是生活分頁：點色塊就經 IoTtalk 改燈泡顏色，下面是 M2、計時器、情境、音樂和待辦。"
          "截圖中模糊的部分是私人資訊。", only="final")
picture(s, TEAM / "overview.png", X0, 1.5, 5.9, 4.0, "總覽：裝置狀態、IoTtalk 資料流、Discord 訊息")
picture(s, TEAM / "life.png", 6.78, 1.5, 5.9, 4.0, "生活：燈泡、M2、計時器、情境、音樂、待辦")
text(s, X0, 6.05, XW, 0.8, [[("12 個分頁：", {"bold": True}),
     ("總覽、生活、電腦、娛樂、AI 助理、行情、資訊、IoTtalk、自動化、流程設計、紀錄、設定。所有按鈕都送到同一個命令佇列，"
      "經 IoTtalk 執行；破壞性操作只能預覽或動測試資料夾。", {})]], 12, INK)

# ======================================================================= 10
s = slide("09 · DISCORD & AUTOMATION", [("Discord 與", False), ("自動化規則", True)],
          "Discord 是第二個操作介面，有 100 個斜線指令，已經到上限，新功能都併進既有指令。左圖是讀書計時的回覆："
          "計時、音樂、姿態監測一起啟動，結束時經 IoTtalk 通知並獲得一張抽卡券。右圖是自動化分頁："
          "規則由 IoTtalk 的 Join 34 判斷，成立時執行多步驟流程。", only="final")
picture(s, FIGS / "dc_study.png", X0, 1.5, 4.6, 4.2, "Discord：讀書計時、音樂、姿態、抽卡券")
picture(s, TEAM / "auto.png", 5.45, 1.5, 7.23, 4.2, "自動化：規則在 IoTtalk Join 34 判斷，成立就跑流程")
text(s, X0, 6.4, XW, 0.45, [[("一句中文就能建規則：", {"bold": True}),
     ("「CO2 超過 1000 而且在讀書就提醒我通風」→ 規則經 IoTtalk 新增，由 Join 34 判斷。", {})]], 12, INK)

# ======================================================================= 11
s = slide("10 · FEATURES", [("功能模組", True), ("（每個都是 IoTtalk 裝置）", False)],
          "功能模組總覽。每個模組都是獨立的 IoTtalk 裝置，用相同的命令／事件協定。"
          "破壞性操作，例如刪檔、關程式，預設只預覽；真的要執行只能從 Discord 加 confirm，且關視窗前會先在本機存截圖。")
feats = [("SMARTTIMER", "計時與提醒", "讀書／休息、番茄鐘、待辦、提醒、喝水、鬧鐘、睡前模式"),
         ("MUSICPLAYER", "音樂與音量", "本機音樂、系統音量、Spotify 背景控制（Windows 媒體工作階段）"),
         ("PCAGENT · POWER", "電腦監控與用電", "CPU、RAM、磁碟、程序、分心網站；耗電瓦數、電費、各程式耗電"),
         ("DESKTOP", "桌面控制", "專注模式、Windows 通知、允許清單開程式、清理預覽"),
         ("SCENE", "生活情境", "讀書、實驗、會議、遊戲、休息、睡前；工作區視窗排列"),
         ("INFOHUB · AI", "生活資訊＋AI 助理", "天氣、地震、交通、匯率、新聞、演唱會；本機 LLM 用 14 個唯讀工具回答"),
         ("FUNHUB · MARKET", "娛樂與行情", "塔羅、梗圖、學習扭蛋；幣安與台股行情（僅供參考）"),
         ("AUTOENGINE", "自動化", "規則在 IoTtalk 判斷；多步驟流程；流程編輯器")]
for i, (st, t, b) in enumerate(feats):
    card(s, X0 + (i % 4) * 3.03, 1.6 + (i // 4) * 2.55, 2.9, 2.35, st, t, b, i == 7, title_size=16, body_size=11.5)

# --------------------------------------------- feature screenshots (final only)
def gallery(label, title, notes, shots, cols, rows, top=1.5, height=5.15):
    s = slide(label, title, notes, only="final")
    gap = 0.25
    cw, ch = (XW - gap * (cols - 1)) / cols, (height - gap * (rows - 1)) / rows - 0.32
    for i, (name, cap) in enumerate(shots):
        picture(s, SHOT / f"feat_{name}.png", X0 + (i % cols) * (cw + gap),
                top + (i // cols) * (ch + 0.32 + gap), cw, ch, cap)
    return s


gallery("10 · SCREENSHOTS", [("功能截圖：", False), ("生活", True)],
        "生活分頁的實際畫面，都是錄影時同一次操作的截圖。燈泡經 Join 2/3 到 Bulb；M2 卡片下方是 IoTtalk Join 函式算出的結果；"
        "計時器、音樂、情境都是送命令經 IoTtalk 給各自的裝置；生活紀錄只存程式名稱。",
        [("02_bulb", "燈泡：顏色、亮度經 Join 2/3"), ("03_m2", "M2＋IoTtalk 端運算（Join 30–45）"),
         ("04_timer", "專注計時器 SmartTimer"), ("05_music", "本機音樂 MusicPlayer"),
         ("05b_scene", "生活情境 SceneController"), ("06b_life", "生活紀錄：電腦時間分類")], 3, 2)
gallery("10 · SCREENSHOTS", [("功能截圖：", False), ("電腦、娛樂、行情、資訊", True)],
        "桌面控制：Spotify 背景播放、系統音量、專注與分心上限、允許清單開程式，清理只預覽。"
        "FunHub 的學習扭蛋、每日問答；幣安與台股行情；InfoHub 查演唱會、交通、天氣，訂票只開官方網站。",
        [("07_desktop", "桌面控制（清理只預覽）"), ("08_funhub", "FunHub：扭蛋、問答"),
         ("09_market", "MarketWatch：幣安、台股"), ("12_info", "InfoHub：演唱會、交通、天氣")], 4, 1)
s = slide("10 · SCREENSHOTS", [("功能截圖：", False), ("自動化與 IoTtalk 工具", True)],
          "自動化流程每一步都經 IoTtalk 送出並等裝置回報；流程編輯器可以自己組步驟，裝置動作只能選固定清單。"
          "右下是 IoTtalk Simulation 示範和專案設定與基準的每日比對。", only="final")
picture(s, SHOT / "feat_14_auto.png", X0, 1.45, 4.0, 4.95, "自動化流程：逐步經 IoTtalk")
picture(s, SHOT / "feat_14b_flows.png", X0 + 4.3, 1.45, 7.73, 2.75, "流程編輯器")
picture(s, SHOT / "feat_13_sim.png", X0 + 4.3, 4.95, 3.75, 1.2, "IoTtalk Simulation 示範")
picture(s, SHOT / "feat_13b_drift.png", X0 + 8.28, 4.95, 3.75, 1.2, "專案設定與基準比對（每天 05:20）")

def fig_gallery(label, title, notes, shots, cols, rows, folder=FIGS):
    s = slide(label, title, notes, only="final")
    gap, height = 0.25, 5.15
    cw, ch = (XW - gap * (cols - 1)) / cols, (height - gap * (rows - 1)) / rows - 0.32
    for i, (path, cap) in enumerate(shots):
        picture(s, folder / path, X0 + (i % cols) * (cw + gap), 1.5 + (i // cols) * (ch + 0.32 + gap), cw, ch, cap)
    return s


fig_gallery("10 · DISCORD", [("Discord：", False), ("指令與自動回報", True)],
            "Discord 是第二操作介面。左上：讀書模式一鍵啟動燈光、音樂、姿態監測；右上：番茄鐘每輪到期都經 IoTtalk 通知；"
            "左下：自動化流程逐步回報；右下：用一句中文建立規則，IoTtalk Join 34 判斷成立就執行。",
            [("dc_d24_study.png", "讀書模式：燈光、音樂、姿態一起啟動"), ("dc_d26_pomodoro.png", "番茄鐘：每輪到期經 IoTtalk 通知"),
             ("dc_flow.png", "自動化流程逐步回報"), ("dc_d30_rule.png", "一句話建立規則（Join 34 判斷）")], 2, 2)
fig_gallery("10 · DISCORD", [("Discord：", False), ("生活資訊與提醒", True)],
            "早安簡報、高鐵班次與座位等級、情境切換、久坐與護眼提醒、資料過期告警，全部由裝置經 IoTtalk 回報後才貼到 Discord。",
            [("dc_d30_morning.png", "早安簡報"), ("dc_hsr.png", "高鐵班次與座位等級（InfoHub）"),
             ("dc_d27_scene.png", "生活情境切換"), ("dc_d27_sedentary.png", "距離、護眼、久坐提醒"),
             ("dc_d25_stale.png", "資料過期告警與恢復"), ("dc_concert.png", "演唱會查詢（文化部＋KKTIX）")], 3, 2)
s = slide("11 · POSE LIVE", [("姿態辨識：", False), ("本人實測", True)],
          "本人用電腦 Webcam 實測。MediaPipe 只在本機推論，畫面上的骨架與分數即時更新；只有按「拍照」才把快照傳 Discord、存 SQLite。"
          "右邊是 Discord 收到的姿態提醒，以及一週的姿態事件統計。", only="final")
picture(s, ROOT / "evidence" / "desktop_shots" / "pose_live_a.png", X0, 1.5, 3.4, 4.95, "Webcam 本人實測：骨架、分數、拍照存 SQLite")
picture(s, ROOT / "evidence" / "desktop_shots" / "pose_live_b.png", X0 + 3.6, 1.5, 3.4, 4.0, "離座偵測")
picture(s, FIGS / "dc_d24_pose.png", X0 + 7.2, 1.5, 4.83, 1.75, "Discord：校準、姿勢、久坐提醒")
picture(s, FIGS / "pose.png", X0 + 7.2, 3.75, 4.83, 2.55, "姿態事件統計（11/23–11/29）")

# ======================================================================= 12
s = slide("11 · POSE MONITOR", [("Webcam 姿態辨識：", False), ("只在本機推論", True)],
          "姿態辨識是選配功能。Webcam 影像只在本機用 MediaPipe（BlazePose）推論，不錄音、不上傳影像；"
          "只有校準後的狀態事件，例如低頭、轉頭、離座、回座、姿勢不良，才經 IoTtalk 送出。"
          "只有使用者按「拍照」時，才會把原圖與骨架圖傳到 Discord、存進後端 SQLite。", only="final")
picture(s, FIGS / "pose_demo.png", X0, 1.5, 6.6, 3.7, "示範影片：在場、低頭、離座、回座（Wikimedia Commons 公有領域，CDC）")
steps = [("STEP 01", "Webcam", "本機擷取畫面"),
         ("STEP 02", "MediaPipe", "33 個關鍵點 [4]；校準正常姿勢"),
         ("STEP 03 · CORE", "Posture-I", "只送狀態事件到 IoTtalk"),
         ("STEP 04", "通知＋規則", "Discord 提醒、AutoEngine 條件")]
for i, (st, t, b) in enumerate(steps):
    card(s, 7.55, 1.5 + i * 1.32, 5.13, 1.18, st, t, b, i == 2, title_size=14, body_size=10.5)
table(s, X0, 5.75, [2.0, 4.6], [
    ["隱私原則", "做法"],
    ["影像", "只在本機推論；按「拍照」才上傳"],
    ["低信心", "輸出 UNKNOWN，不做醫療判斷"]], rh=0.36, fs=10.5)

# ======================================================================= 12b
s = slide("12 · AI ASSISTANT", [("AI 助理：", False), ("LLM 選工具查真實資料", True)], only="final", notes=
          "AI 助理。控制台有一個像 ChatGPT 的聊天分頁，問題不是直接丟給模型：每一則都變成 InfoHub 的 ask 命令，"
          "經 TimerCommand-I、Join 28 到 InfoHub，本機的 Qwen2.5 7B 模型自己挑工具查真實資料，答案經 Join 29 回來。"
          "工具有 14 個，全部唯讀，AI 不能控制任何東西。對話會記得前幾輪，接續問「那歐元呢？」也會重新查工具；"
          "每則回答下面標出用了哪個工具、哪個模型、AI 花幾秒、IoTtalk 來回幾秒。")
picture(s, SHOT / "ai_chat.png", X0, 1.5, 7.4, 4.25, "控制台「AI 助理」分頁：多輪對話，每則標出工具、模型與 IoTtalk 往返秒數")
steps = [("STEP 01", "提問", "打字或按 🎤（本機 faster-whisper 轉文字）"),
         ("STEP 02", "TimerCommand-I → Join 28", "問題＋最近 6 輪對話送到 InfoHub"),
         ("STEP 03 · CORE", "LLM 選工具", "Qwen2.5 7B（Ollama 本機）呼叫唯讀工具"),
         ("STEP 04", "InfoResult-I → Join 29", "答案回到聊天頁；排程答案貼 Discord")]
for i, (st, t, b) in enumerate(steps):
    card(s, 8.3, 1.5 + i * 1.08, 4.38, 0.98, st, t, b, i == 2, title_size=13, body_size=10)
text(s, X0, 6.05, XW, 0.8, [[("14 個工具：", {"bold": True}),
     ("天氣、戶外測站＋M2、幣價、台股、臺鐵高鐵、公車、電腦狀況、耗電電費、待辦、地震、匯率、新聞、演唱會、抽卡規劃。"
      "排程用規則解析（「每天早上 8 點告訴我天氣」），到期仍經 IoTtalk 再問一次。", {})]], 11.5, INK)

# ======================================================================= 12c
s = slide("13 · POWER & RELIABILITY", [("用電與電費，", False), ("以及系統自己修好自己", True)], only="final", notes=
          "PowerMeter。顯卡瓦數用 nvidia-smi 實測，CPU 依使用率估算，加上主機板等固定耗電，再除以電源效率。"
          "瓦數和台電住宅累進電價每 30 秒一起送進 IoTtalk，Join 53 的函式算出每小時電費，Join 54 用 variant 模式抓耗電暴增。"
          "下面是可靠性：服務活著卻聽不到 IoTtalk 時自動重啟；每天 05:00 平台重置後自動把裝置綁回專案。")
picture(s, SHOT / "power_card.png", X0, 1.5, XW, 2.75, "控制台電腦分頁卡片 24：讓 CPU 全速跑時 274 W，Join 54 抓到 +177 W，Join 53 算出每小時 0.49 元")
for i, (st, t, b) in enumerate([
        ("POWER", "各程式耗電＋週報", "CPU 依使用比例、顯卡依 Windows GPU 計數器分攤；每週一 9:00 經 Join 51／52 送週報"),
        ("AUTO", "離開還在高耗電", "離開 30 分鐘且 ≥ 150 W：Join 34 判斷成立 → 用電報告＋關螢幕"),
        ("SELF-HEAL", "聽不到就重啟", "命令送出 40 秒沒被裝置收下＝聽不到；自動重啟該服務並通知 Discord"),
        ("REBIND", "每日重置後綁回", "05:00 重置後自動綁回 20 個裝置；測試確保新裝置不會漏掉")]):
    card(s, X0 + i * 3.03, 4.75, 2.9, 2.0, st, t, b, i == 2, title_size=14, body_size=10.5)

# ======================================================================= 13
s = slide("12 · CROSS-GROUP INTERFACE", [("跨組介接：", False), ("SmartLifeLink", True)], only="final", notes=
          "跨組介接。我們建了一個專門給別組接的公開裝置 SmartLifeLink。型態故意用最簡單的整數和字串，別組不用解析 JSON。"
          "我們送出三個 IDF：讀書狀態、房間舒適度、生活事件；接收兩個 ODF：別組的文字和數值。"
          "文字會貼到我們的 Discord，數值可以當自動化規則的條件。別組不能控制我們的電腦。", sub="narrow")
table(s, X0, 1.5, [2.75, 0.85, 1.25, 3.0], [
    ["DF（_314833008）", "方向", "型態", "內容"],
    ["FocusMode-I", "送出", "int 0–2", "0 待命、1 讀書、2 休息"],
    ["Comfort-I", "送出", "int 0–100", "房間舒適度（Join 37）"],
    ["LifeEvent-I", "送出", "string", "STUDY／BREAK／IDLE／AWAY／BACK／POSTURE"],
    ["PeerMessage-O", "接收", "string", "貼到 Discord＋控制台"],
    ["PeerValue-O", "接收", "float", "控制台＋規則條件「別組數值」"]], rh=0.5, fs=11.5, mono_cols=(0,))
insight(s, 8.85, 1.5, 3.83, 1.45, "我們知道「人在做什麼」；別組有燈、機器人和感測器。接起來，雙方都多一個輸入或輸出。", "STORY")
eyebrow(s, 8.85, 3.2, "保護雙方", MUTED, 3.8)
text(s, 8.85, 3.5, 3.83, 2.2, ["文字最多 120 字，@ 換成全形，不會標記任何人",
                               "同一段文字 60 秒內只貼一次 Discord",
                               "數值必須是有限的數字，10 分鐘沒更新視為過期",
                               "不接受控制指令"], 11.5, INK, bullet=True, space=5)
eyebrow(s, X0, 4.75, "可以一起做的情境", MUTED)
for i, (t, b) in enumerate([("別組的燈・機器人", "FocusMode-I → 你們的 ODF：讀書時變藍、休息變綠"),
                            ("別組的感測器", "門磁、噪音、心率 → PeerMessage-O：事件出現在我們的 Discord"),
                            ("別組的數值", "任何數值 → PeerValue-O：觸發我們的自動化規則")]):
    card(s, X0 + i * 2.62, 5.05, 2.5, 1.7, f"SCENE 0{i + 1}", t, b, title_size=13.5, body_size=10.5)

# ======================================================================= 14
s = slide("13 · HOW TO JOIN", [("別組", False), ("怎麼接", True), ("，我們怎麼驗證", False)], only="final", notes=
          "別組要接時有兩個方法。方法 A：在他們的專案用 Model 加入 SmartLifeLink_314833008，綁我們的裝置，拉 Join。"
          "方法 B：他們給我們裝置名稱，我們拉進我們的專案。同一個裝置能不能同時在兩個專案，還沒跟別組實測，第一次接時一起確認。"
          "我們自己已經用 Join 40、41 做自我測試，資料真的經 IoTtalk 繞回來。完整規格在 docs/INTERFACE.md。")
steps = [("STEP 01", "加入 Model", "你們的專案 Model 選單選 SmartLifeLink_314833008"),
         ("STEP 02", "綁定裝置", "齒輪選 smartlifelink314833008（藍色＝我們的 DA 在跑）"),
         ("STEP 03 · CORE", "拉 Join", "我們的 IDF → 你們的 ODF，或你們的 IDF → PeerMessage／PeerValue"),
         ("STEP 04", "一起驗收", "看 Discord 與控制台卡片 75")]
for i, (st, t, b) in enumerate(steps):
    card(s, X0, 1.5 + i * 1.3, 4.3, 1.17, st, t, b, i == 2, title_size=14, body_size=10.5)
picture(s, TEAM / "iot.png", 5.2, 1.5, 4.55, 3.05, "控制台 IoTtalk 分頁：接線圖與跨組卡片 75")
table(s, 5.2, 4.95, [1.0, 3.55], [
    ["自我測試", "結果（2026-12-08）"],
    ["Join 40", "待命 0 → PeerValue 收到 0：PASS"],
    ["Join 41", "BREAK、IDLE 經 IoTtalk 回來：PASS"]], rh=0.42, fs=10.5)
text(s, 10.05, 1.5, 2.63, 0.4, "轉換函式範例", 12, RUST, True)
box(s, 10.05, 1.9, 2.63, 2.7, INK, None, radius=0.03)
text(s, 10.17, 2.0, 2.4, 2.5, ["# FocusMode → RGB", "def run(*args):", "  return {", "    0: (255,255,255),",
                               "    1: (0,0,255),", "    2: (0,255,0),", "  }.get(args[0])"], 10, PAPER, mono=True, space=1)
insight(s, 10.05, 4.85, 2.63, 1.9, ("徵求合作：想接的組請直接找第 18 組，我們提供規格與測試。" if PROPOSAL else
                                     "規格公開在 GitHub：docs/INTERFACE.md，12/16 投影片互看時直接給連結。"),
        "PARTNERS" if PROPOSAL else "NEXT")

# ======================================================================= 15
s = slide("14 · DEMO PLAN", [("Demo 計畫", True), ("（12/23 影片）", False)],
          "Demo 計畫。影片依這個順序錄，每段都先在 IoTtalk 專案頁指出經過的 Join，再看結果。"
          "破壞性操作只在測試資料夾 pc_test 和測試視窗示範；畫面中的私人資訊會模糊處理。"
          "時間是規劃值，實際錄影時再調整。")
plan = [("0:00", "IoTtalk 專案頁", "40 條 Join、裝置綁定、Simulation 關閉", False),
        ("0:40", "燈光", "Discord /light、控制台色塊 → Join 2 → Bulb", False),
        ("1:30", "讀書模式", "計時 → Bulb 變藍、音樂、專注；到期經 IoTtalk 通知", False),
        ("3:00", "環境", "M2 → Join 37 舒適度、Join 38 CO₂ 變化", False),
        ("3:50", "姿態辨識", "低頭、離座、拍照存 Discord 與 SQLite", False),
        ("5:00", "自動化", "一句中文建規則 → Join 34 判斷 → 流程", False),
        (("6:00", "Discord 遠端", "手機 Discord 下指令 → IoTtalk → 電腦執行並回報", True) if PROPOSAL else
         ("6:00", "跨組介接", "別組 IDF → PeerMessage-O → 我們的 Discord", True)),
        ("7:00", "AI 助理＋用電", "聊天經 Join 28／29 查資料；CPU 全速 → Join 54 抓到耗電暴增", False)]
for i, (tm, t, b, hot) in enumerate(plan):
    col, row = i % 4, i // 4
    card(s, X0 + col * 3.03, 1.6 + row * 2.6, 2.9, 2.35, tm, t, b, hot, title_size=16, body_size=11.5)

# ======================================================================= 16
s = slide("15 · RESULTS", [("測試結果：", False), ("只列真的測過的", True)],
          "測試結果。離線測試 36 個檔案，GitHub Actions 每次推送都會跑。真實端到端測試是從 Discord 或控制台送出，"
          "經過 IoTtalk 和實際裝置，再經 IoTtalk 回來，每一項都有收到回報的證據。我們沒有做系統性的延遲或準確率量測，"
          "所以不列這類數字。", only="final")
for i, (k, v) in enumerate([("40/40", "全功能端到端 PASS（11/26）"), ("36", "個離線測試檔（CI）"),
                            ("100", "個 Discord 指令同步"), ("2/2", "跨組自我測試 PASS")]):
    box(s, X0 + i * 3.03, 1.55, 2.9, 1.25, RUST if i == 0 else PAPER, None if i == 0 else INK)
    fg = PAPER if i == 0 else INK
    text(s, X0 + i * 3.03 + 0.2, 1.62, 2.6, 1.1, [[(k, {"size": 28, "bold": True, "color": fg if i == 0 else RUST})],
                                                  [(v, {"size": 11, "color": fg})]], 12, fg)
table(s, X0, 3.1, [4.4, 1.1, 6.53], [
    ["項目", "結果", "證據"],
    ["Discord／控制台 → IoTtalk → Bulb", "PASS", "燈變藍、還原白色，約 1 秒（單次觀察）"],
    ["SmartTimer 計時到期通知", "PASS", "休息 1 分鐘、停止計時，事件經 IoTtalk 回報"],
    ["AutoEngine 規則（Join 34）", "PASS", "示範流程 11/11 步完成"],
    ["Join 37 舒適度", "PASS", "輸出 100，確認參數順序（溫度、濕度、CO₂）"],
    ["姿態快照（Discord＋SQLite）", "PASS", "原圖＋骨架圖兩個附件，pose_photos 有資料"],
    ["跨組 Join 40／41", "PASS", "FocusMode、LifeEvent 經 IoTtalk 回到控制台"],
    ["AI 聊天（Join 28／29）", "PASS", "「日圓匯率」→ 接續問「那歐元呢」，兩次都查匯率工具；IoTtalk 往返約 3 秒"],
    ["PowerMeter（Join 53／54）", "PASS", "CPU 全速 274 W：Join 54 輸出 +177 W，Join 53 算出每小時 0.49 元"],
    ["自我修復", "PASS", "InfoHub 聽不到 IoTtalk：67 秒自動重啟，82 秒收到回答"],
    ["每日重置後 Bulb 自動綁定", "BLOCKED", "Bulb 網頁每次名稱都變，需手動重新整理後綁定"]],
    rh=0.34, fs=10.5, status_col=1)


# ======================================================================= P1
s = slide("15 · TIMELINE", [("時程", False), ("規劃", True)],
          "時程規劃。12/16 上傳提案並在線上課程互看投影片；12/16 到 12/20 把全部功能經 IoTtalk 再測一次；"
          "12/21、12/22 錄 Demo 和報告影片；12/23 下午 1:20 前上傳影片、投影片和原始碼。",
          only="proposal")
tl = [("12/16", "提案上傳", "線上課程互看投影片", True),
      ("12/16–12/20", "整合測試", "全部功能經 IoTtalk 端到端再測一次", False),
      ("12/21–12/22", "錄影", "Demo 錄影＋簡報講解，畫面去除私人資訊", False),
      ("12/23 13:20", "繳交", "影片、投影片、原始碼 zip 上傳 E3", False)]
hline(s, X0, 3.35, XW, INK, 2.0)
for i, (d, t, b, hot) in enumerate(tl):
    x = X0 + i * 3.03
    dot = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.05), Inches(3.2), Inches(0.3), Inches(0.3))
    dot.fill.solid()
    dot.fill.fore_color.rgb = RUST if hot else PAPER
    dot.line.color.rgb, dot.line.width = INK, Pt(2)
    text(s, x, 2.55, 2.9, 0.5, d, 20, RUST if hot else INK, True)
    card(s, x, 3.85, 2.9, 2.0, f"MILESTONE 0{i + 1}", t, b, hot, title_size=16)
text(s, X0, 6.2, XW, 0.5, "目前系統已可運作；提案後的時間主要用在整合測試與錄影。", 12.5, MUTED)

# ======================================================================= 17
s = slide("16 · TEAM", [("分工與", False), ("貢獻比例", True)],
          "分工。分工和貢獻比例跟提案時一樣：李捷新負責系統架構、IoTtalk 裝置和 Join，陳思琳負責網頁控制台，"
          "曾慶哲負責姿態辨識，林佑家負責 IoTtalk 端函式，每人 25%。")
table(s, X0, 1.55, [2.6, 4.8, 1.6], [
    ["成員", "負責項目", "貢獻 %"],
    ["李捷新（314833008）", "系統架構與 IoTtalk 裝置、Join", "25%"],
    ["陳思琳", "網頁控制台（React）", "25%"],
    ["曾慶哲", "姿態辨識（MediaPipe）", "25%"],
    ["林佑家", "IoTtalk 端函式", "25%"]], rh=0.62, fs=13)

# ======================================================================= 18
s = slide("17 · LIMITS & FUTURE", [("限制與", False), ("未來展望", True)],
          "限制：Bulb 每天重置後名稱會變，要手動綁定；M2 的位置不一定在使用者旁邊，所以只當參考，不當室內健康判斷；"
          "沒有做延遲與準確率的系統性量測；跨組裝置還沒跟別組實測。未來：完成跨組實測、量測延遲、為每個裝置分開命令佇列。", only="final")
for i, (t, b) in enumerate([("Bulb 每日重新綁定", "平台 05:00 重置後 Bulb 名稱改變，需重新整理網頁後只綁完整名稱"),
                            ("M2 位置", "M2 不一定在使用者旁邊：數值只當參考，不做室內健康判斷"),
                            ("沒有系統性量測", "表中秒數是單次觀察，不提供延遲統計或準確率"),
                            ("跨組未實測", "SmartLifeLink 已自我測試；與別組的實際連線待 12/16 後進行")]):
    card(s, X0 + (i % 2) * 3.05, 1.55 + (i // 2) * 2.55, 2.93, 2.35, f"LIMIT 0{i + 1}", t, b, title_size=15)
eyebrow(s, 6.95, 1.55, "FUTURE", RUST, 5)
for i, (t, b) in enumerate([("跨組實測", "與至少一組完成雙向資料交換並錄影"),
                            ("量測", "端到端延遲、規則誤觸發率"),
                            ("每裝置佇列", "命令佇列依裝置分開，互不影響"),
                            ("數位分身", "Unity 3D 房間同步燈泡、M2 與姿態（進行中）")]):
    y = 1.9 + i * 1.22
    box(s, 6.95, y, 5.73, 1.05)
    text(s, 7.15, y + 0.12, 5.4, 0.9, [[(t, {"bold": True, "size": 14})], [(b, {"size": 11.5, "color": MUTED})]], 12, INK)

# ======================================================================= 19
s = slide("REFERENCES", [("參考文獻", True)],
          "參考文獻。學術文獻是 IoTtalk 平台論文和 BlazePose 論文；其他是實作用到的官方文件與開放資料。")
refs = [
    "[1] Y.-B. Lin, Y.-W. Lin, C.-M. Huang, C.-Y. Chih, P. Lin, “IoTtalk: A Management Platform for Reconfigurable "
    "Sensor Devices,” IEEE Internet of Things Journal, vol. 4, no. 5, pp. 1552–1562, 2017. doi:10.1109/JIOT.2017.2682100",
    "[2] IoTtalk 操作手冊 https://iottalk.vip/static/iottalk/01/indexNew.html；Python DA "
    "https://github.com/IoTtalk/Dummy_Device_IoTtalk_v1_py",
    "[3] MediaPipe Pose Landmarker https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker",
    "[4] V. Bazarevsky, I. Grishchenko, K. Raveendran, T. Zhu, F. Zhang, M. Grundmann, “BlazePose: On-device "
    "Real-time Body Pose tracking,” CVPR Workshop on CV for AR/VR, 2020. arXiv:2006.10204",
    "[5] discord.py https://discordpy.readthedocs.io/；psutil https://psutil.readthedocs.io/；"
    "Python sqlite3 https://docs.python.org/3/library/sqlite3.html",
    "[6] 中央氣象署開放資料 https://opendata.cwa.gov.tw/；TDX 運輸資料流通服務 https://tdx.transportdata.tw/",
    "[7] Microsoft GlobalSystemMediaTransportControlsSessionManager（Windows 媒體工作階段）；"
    "Spotify Developer Policy https://developer.spotify.com/policy",
    "[8] 姿態示範影片：Wikimedia Commons 公有領域影片（U.S. CDC）",
    "[9] Ollama https://ollama.com/；Qwen2.5 https://qwenlm.github.io/blog/qwen2.5/；NVIDIA nvidia-smi",
    "[10] 台灣電力公司 電價表（表燈非時間電價，2025-10-01 起）https://www.taipower.com.tw/",
]
text(s, X0, 1.5, XW, 5.3, refs, 10.5, INK, space=5, line=1.08)

numbers()
prs.save(OUT)
print("saved", OUT, len(PAGES), "slides")
