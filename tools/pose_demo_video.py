"""Side-by-side demo video of one `/posture_start camera:demo` run.

Left: evidence/pose_tests/demo_annotated.mp4 (MediaPipe skeleton, recorded by
PoseMonitor). Right: the messages of that run as the bot posted them in
Discord #iottalk (discord_log), shown at their real times.
Run with the pose venv after a demo run:
    .venv-pose\\Scripts\\python.exe tools\\pose_demo_video.py [since_ts]
since_ts: Unix time just before the run (default: the latest demo start).
Output: docs/SmartLife_Pose_Demo.mp4
"""
import re
import subprocess
import time as _t
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import discord_log

SRC = ROOT / "evidence" / "pose_tests" / "demo_annotated.mp4"
OUT = ROOT / "docs" / "SmartLife_Pose_Demo.mp4"
FONT = "C:/Windows/Fonts/msjh.ttc"
PANEL_W, FPS = 720, 5
START, END = "姿態監測已啟動（示範影片", "示範影片播放完畢"
# emoji -> short text tag (the CJK font has no emoji glyphs)
TAGS = {"📐": "[校準]", "📱": "[低頭]", "⚠️": "[姿勢]", "🚶": "[離席]", "🪑": "[回座]",
        "🎬": "[結束]", "⚙️": "[IoTtalk 規則]", "📵": "[流程]", "🤖": "[流程]", "🖥️": "[Dashboard]",
        "👀": "[轉頭]", "✓": "OK"}


def clean(text):
    for k, v in TAGS.items():
        text = text.replace(k, v)
    text = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", text)
    return re.sub(r"（\{.*?\}）", "", text).replace("[示範影片] ", "").strip()


def wrap(draw, text, font, width):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=font) > width:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    return lines + [cur] if cur else lines


def messages(since):
    msgs = sorted((float(m["ts"]), m["text"]) for m in discord_log.recent(200)
                  if float(m["ts"]) >= since)
    start = next(t for t, x in msgs if START in x)
    end = next(t for t, x in msgs if END in x and t > start)
    return [(t, clean(x)) for t, x in msgs if start - 3 <= t <= end], start, end


def main():
    since = float(sys.argv[1]) if len(sys.argv) > 1 else 0
    if not since:
        since = max(float(m["ts"]) for m in discord_log.recent(200) if START in m["text"]) - 5
    msgs, start, end = messages(since)
    cap = cv2.VideoCapture(str(SRC))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    big, small = ImageFont.truetype(FONT, 26), ImageFont.truetype(FONT, 21)
    tmp = Path(tempfile.mkdtemp()) / "raw.mp4"
    writer = None
    for i in range(n):
        ok, frame = cap.read()
        if not ok:
            break
        h = frame.shape[0]
        now = start + (end - start) * i / max(1, n - 1)   # video spans start..end
        panel = Image.new("RGB", (PANEL_W, h), (30, 31, 36))
        d = ImageDraw.Draw(panel)
        d.text((20, 14), "Discord #iottalk（經 IoTtalk 送達）", font=big, fill=(235, 235, 240))
        d.text((20, 50), "PoseMonitor → IoTtalk → Bot；時間為 Discord 送出時間", font=small,
               fill=(150, 160, 175))
        shown = [(t, x) for t, x in msgs if t <= now]
        y, rows = h - 16, []
        for t, x in reversed(shown):                   # newest at the bottom
            body = wrap(d, x, small, PANEL_W - 130)
            rows.append((t, body))
            y -= 30 * len(body) + 12
            if y < 90:
                rows.pop()
                break
        y = 92
        for k, (t, body) in enumerate(reversed(rows)):
            newest = k == len(rows) - 1 and now - t < 3
            color = (255, 200, 80) if newest else (220, 222, 228)
            d.text((20, y), _t.strftime("%H:%M:%S", _t.localtime(t)), font=small, fill=(120, 130, 145))
            for line in body:
                d.text((120, y), line, font=small, fill=color)
                y += 30
            y += 12
        cv2.rectangle(frame, (0, h - 34), (frame.shape[1], h), (0, 0, 0), -1)
        cap_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        ImageDraw.Draw(cap_img).text(
            (10, h - 31), "MediaPipe 本機推論・影片：CDC 公有領域（Wikimedia Commons），非使用者本人",
            font=small, fill=(200, 200, 200))
        out = np.hstack([cv2.cvtColor(np.array(cap_img), cv2.COLOR_RGB2BGR),
                         cv2.cvtColor(np.array(panel), cv2.COLOR_RGB2BGR)])
        if writer is None:
            writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*"mp4v"), FPS,
                                     (out.shape[1], out.shape[0]))
        writer.write(out)
    writer.release()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp), "-vf", "fps=25",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(OUT)], check=True)
    print(OUT)


if __name__ == "__main__":
    main()
