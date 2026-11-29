"""docs/REPORT.md -> docs/SmartLife_期末報告.docx (python-docx, .venv-docs).
Run: .venv-docs\\Scripts\\python.exe tools\\make_report_docx.py
Supports the Markdown subset used in REPORT.md: #/##/### headings, quotes,
bullets, numbered lists, tables, `code`, **bold**, and the mermaid block
(replaced by docs/architecture.png), and ![caption](path) images (path from the repo root).
"""
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt, Cm, RGBColor

DOCS = Path(__file__).resolve().parent.parent / "docs"
import sys
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else DOCS / "REPORT.md"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else DOCS / "SmartLife_期末報告.docx"
FONT, CJK, MONO = "Calibri", "Microsoft JhengHei", "Consolas"
# narrow / tall screenshots are placed smaller (fraction of the 16.5 cm text width)
WIDTH = {"docs/shots/iottalk_project.png": .55, "docs/shots/auto_flow.png": .5,
         "docs/shots/info_hsr_seats.png": .75, "docs/shots/info_concert.png": .7,
         "docs/shots/gacha_all_cards.png": .6}


def set_font(run_or_style, size=None, bold=None, mono=False, color=None):
    f = run_or_style.font
    f.name = MONO if mono else FONT
    if size:
        f.size = Pt(size)
    if bold is not None:
        f.bold = bold
    if color:
        f.color.rgb = RGBColor.from_string(color)
    el = run_or_style.element
    rpr = el.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    fonts.set(qn("w:eastAsia"), CJK)


def add_inline(par, text, size=11):
    # split on `code` and **bold**
    for part in re.split(r"(`[^`]+`|\*\*[^*]+\*\*)", text):
        if not part:
            continue
        if part.startswith("`"):
            set_font(par.add_run(part[1:-1]), size - 1, mono=True, color="1F4E79")
        elif part.startswith("**"):
            set_font(par.add_run(part[2:-2]), size, bold=True)
        else:
            set_font(par.add_run(part), size)


def shade(cell, hex_fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcpr.append(shd)


def add_table(doc, rows):
    header, body = rows[0], rows[1:]
    t = doc.add_table(rows=1 + len(body), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    # column widths proportional to the longest text (clamped), 16.6 cm total
    weight = [min(max(max(len(r[c]) for r in rows), 4), 40)
              for c in range(len(header))]
    widths = [Cm(16.6 * w / sum(weight)) for w in weight]
    for r, cells in enumerate([header] + body):
        for c, text in enumerate(cells):
            cell = t.cell(r, c)
            cell.width = widths[c]
            cell.paragraphs[0].text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            if r == 0:
                set_font(p.add_run(text), 10, bold=True)
                shade(cell, "DCE6F2")
            else:
                add_inline(p, text, 10)
    doc.add_paragraph()


def main():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Cm(2.2))
    normal = doc.styles["Normal"]
    set_font(normal, 11)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.25
    for name, size in (("Title", 22), ("Heading 1", 16), ("Heading 2", 13)):
        st = doc.styles[name]
        set_font(st, size, bold=True, color="1F3864")
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.space_before = Pt(14 if name != "Title" else 0)
        st.paragraph_format.space_after = Pt(6)

    lines = SRC.read_text(encoding="utf-8").splitlines()
    fig = [1]                                   # figure 1 is the architecture diagram
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if line.startswith("```"):
            lang = line[3:].strip()
            block = []
            i += 1
            while not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            if lang == "mermaid":
                doc.add_picture(str(DOCS / "architecture.png"), width=Cm(16.5))
                cap = doc.add_paragraph()
                add_inline(cap, "圖 1　SmartLife 系統架構（所有命令與事件經 IoTtalk Join 轉送）", 9)
            else:
                for b in block:
                    set_font(doc.add_paragraph().add_run(b), 9, mono=True)
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            add_table(doc, rows)
            continue
        elif re.match(r"^!\[[^\]]*\]\([^)]+\)$", line):
            cap_text, path = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", line).groups()
            fig[0] += 1
            doc.add_picture(str(DOCS.parent / path), width=Cm(16.5 * float(WIDTH.get(path, 1))))
            doc.paragraphs[-1].alignment = 1
            cap = doc.add_paragraph()
            cap.alignment = 1
            add_inline(cap, f"圖 {fig[0]}　{cap_text}", 9)
        elif line.startswith("# "):
            p = doc.add_paragraph(style="Title")
            set_font(p.add_run(line[2:]), 22, bold=True, color="1F3864")
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=1)
        elif line.startswith("### "):
            doc.add_heading(line[4:], level=2)
        elif line.startswith("> "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            add_inline(p, line[2:], 10)
        elif re.match(r"^\s+- ", line):
            p = doc.add_paragraph(style="List Bullet 2")
            add_inline(p, re.sub(r"^\s*- ", "", line))
        elif re.match(r"^- ", line):
            p = doc.add_paragraph(style="List Bullet")
            add_inline(p, re.sub(r"^\s*- ", "", line))
        elif re.match(r"^\d+\. ", line):
            # literal numbers: Word's List Number style keeps counting across sections
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.75)
            p.paragraph_format.first_line_indent = Cm(-0.75)
            add_inline(p, line)
        elif line.strip() in ("", "---"):
            pass
        else:
            add_inline(doc.add_paragraph(), line)
        i += 1

    # headings and list styles keep the CJK font too
    for name in ("Heading 1", "Heading 2", "List Bullet", "List Bullet 2",
                 "List Number"):
        set_font(doc.styles[name])
    for h in doc.paragraphs:
        if h.style.name.startswith("Heading"):
            for r in h.runs:
                set_font(r, 16 if h.style.name == "Heading 1" else 13,
                         bold=True, color="1F3864")
    doc.save(OUT)
    print("wrote", OUT)


main()
