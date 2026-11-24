"""Build docs/SmartLife_全面測試.mp4 from evidence/fulltest screenshots.
Each scene = 1920x1080 slide (title + image + caption) + spoken narration
(Qwen3-TTS service if running, else silent fallback duration).
Run: .venv-docs\\Scripts\\python.exe tools\\make_test_video.py
"""
import io
import json
import shutil
import subprocess
import tempfile
import urllib.request
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence" / "fulltest"
OUT = ROOT / "docs" / "SmartLife_全面測試.mp4"
W, H = 1920, 1080
BG, FG, ACC, MUT, OK = "#0e1a1f", "#e6edf0", "#f2a541", "#9aa8ae", "#3ccb7f"
FONT = "C:/Windows/Fonts/msjh.ttc"
FONT_B = "C:/Windows/Fonts/msjhbd.ttc"


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def wrap(draw, text, f, width):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=f) > width:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    return lines + [cur]


def slide(title, caption, image=None, bullets=None, table=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((80, 50), title, font=font(54, True), fill=FG)
    top, bottom = 150, H - 170
    if image is not None:
        pic = image.copy()
        pic.thumbnail((W - 160, bottom - top))
        im.paste(pic, ((W - pic.width) // 2, top + (bottom - top - pic.height) // 2))
    if bullets:
        y = top + 20
        for b in bullets:
            for i, line in enumerate(wrap(d, b, font(38), W - 260)):
                if i == 0:
                    d.ellipse((90, y + 14, 106, y + 30), fill=ACC)
                d.text((130, y), line, font=font(38), fill=FG)
                y += 56
            y += 14
    if table:
        y = top + 10
        for r, row in enumerate(table):
            x = 100
            widths = [700, 330, 330, 300][:len(row)]
            for c, cell in enumerate(row):
                col = ACC if r == 0 else (OK if "PASS" in cell or "100%" in cell else FG)
                d.text((x, y), cell, font=font(36, r == 0), fill=col)
                x += widths[c]
            y += 62
    for i, line in enumerate(wrap(d, caption, font(34), W - 160)[:2]):
        d.text((80, H - 140 + i * 48), line, font=font(34), fill=MUT)
    return im


def bulb_strip():
    rows = [l.split(",") for l in (EV / "bulb_dom.csv").read_text().splitlines()[1:]]
    im = Image.new("RGB", (W - 200, 560), BG)
    d = ImageDraw.Draw(im)
    names = {"light_red": "紅", "brightness_50": "亮度 50%", "light_off": "關燈",
             "light_on": "開燈", "study_mode": "讀書模式", "study_done": "到期休息",
             "sleep": "睡前"}
    step = (W - 200) // len(rows)
    for i, (name, rgb) in enumerate(rows):
        c = tuple(int(v) for v in rgb.split())
        cx = step * i + step // 2
        d.ellipse((cx - 85, 60, cx + 85, 230), fill=c, outline="#55636a", width=3)
        d.rectangle((cx - 40, 230, cx + 40, 290), fill="#b8bfc4")
        d.text((cx, 330), names.get(name, name), font=font(36, True), fill=FG, anchor="mm")
        d.text((cx, 385), f"rgb({rgb.replace(' ', ',')})", font=font(26), fill=MUT, anchor="mm")
    return im


def narrate(text, path):
    req = urllib.request.Request(
        "http://127.0.0.1:5051/tts",
        data=json.dumps({"text": text, "persona": "normal"}).encode(),
        headers={"Content-Type": "application/json"})
    try:
        data = urllib.request.urlopen(req, timeout=120).read()
    except Exception as e:
        print("TTS unavailable, silent scene:", e)
        return None
    path.write_bytes(data)
    with wave.open(io.BytesIO(data)) as w:
        return w.getnframes() / w.getframerate()


SCENES = [
    ("SmartLife 電腦端全面測試", "2026-11-24｜所有操作經 bot 控制器 → IoTtalk；地圖已模糊、人像為公有領域照片",
     dict(bullets=["7 套離線測試全部通過", "13 項實機端到端：11 通過、2 項修正後通過",
                   "發現並修正 3 個問題：伺服器重置、寫檔鎖定、LLM 曲名",
                   "語音合成評估 6 組中 5 組 100%"]),
     "SmartLife 電腦端全面測試報告。七套離線測試全部通過，十三項實機測試中十一項直接通過，兩項修正後通過。"),
    ("離線測試 7 / 7 PASS", "同批核心測試也在 GitHub Actions 與 Docker 容器內通過",
     dict(table=[["套件", "環境", "結果", "秒數"], ["test_smart_timer", "main", "PASS", "2.5"],
                 ["test_gps", "main", "PASS", "0.2"], ["test_assistant", "main", "PASS", "0.1"],
                 ["test_dashboard", "main", "PASS", "0.4"], ["test_music", "main", "PASS", "2.1"],
                 ["test_pose", ".venv-pose", "PASS", "8.8"], ["pose_fake_person_eval", ".venv-pose", "PASS", "39.6"]]),
     "首先是七套離線測試，涵蓋計時器、定位、意圖解析、網頁、音樂與姿態，全部通過。"),
    ("IoTtalk Project：SmartLife_314833008", "測試前發現伺服器重置導致全部裝置解綁；重新註冊與綁定後恢復",
     dict(image="01_iottalk_project.jpg"),
     "測試一開始發現 IoTtalk 伺服器重置，專案被關閉、所有裝置被解除綁定。重新啟動並全部重新綁定後，資料流恢復。"),
    ("燈泡控制（Bulb 網頁實際顏色）", "顏色由 Bulb 網頁 DOM 讀取的實際值繪製",
     dict(image="__bulbs__"),
     "燈泡測試：變紅、亮度一半、關燈、開燈，以及讀書模式、到期休息與睡前，七個狀態的實際顏色都正確。"),
    ("Web Dashboard", "助理角色、燈泡、M2、計時器、音樂、文字指令、待辦、姿態、裝置活動",
     dict(image="02_dashboard.jpg"),
     "這是網頁儀表板，所有按鈕都經過同一個控制器與 IoTtalk 執行。"),
    ("文字指令：M2、天氣預報、AI 理解", "第一次 LLM 回傳 classical 不在清單 → 已修正為只選實際檔名",
     dict(image="03_discord_light_weather_llm.jpg"),
     "文字指令測試：查詢溫度、明天天氣預報，以及由 AI 理解口語的播放音樂。測試中發現 AI 給的曲名不在清單，已經修正。"),
    ("一鍵讀書模式", "藍燈＋專注音樂＋姿態監測＋語音，同時啟動",
     dict(image="04_study_mode.jpg"),
     "一鍵讀書模式：燈變藍、播放月光奏鳴曲、啟動姿態監測，助理角色進入說話狀態。"),
    ("計時到期 → 休息情境", "[Scene] study_done：綠燈、自動改播蕭邦圓舞曲",
     dict(image="05_study_done_scene.jpg"),
     "一分鐘後計時到期，情境自動觸發，燈變綠並改播蕭邦圓舞曲。"),
    ("手機頁面（Tailscale HTTPS）", "固定 ID 的 PhoneGPS 與手機鏡頭；地圖已模糊",
     dict(image="06_phone_page.jpg"),
     "手機頁面透過私人網路的加密連線開啟，提供定位追蹤與手機鏡頭。"),
    ("手機鏡頭姿態（公有領域人像模擬）", "95 張畫面 → 校準 → 在座 → 快照 → 停止並釋放",
     dict(image="07_phone_cam_skeleton.jpg"),
     "以公有領域人像模擬手機鏡頭，系統完成校準、判斷在座並產生骨架快照。"),
    ("待辦、音樂、快照、睡前模式", "Discord 紀錄：所有回覆都來自經 IoTtalk 回傳的裝置事件",
     dict(image="08_discord_todo_music_pose_sleep.jpg"),
     "待辦、音樂控制、姿態快照與睡前模式都正確執行，睡前模式關燈、停止音樂並釋放鏡頭。"),
    ("穩健性：檔案鎖定壓力測試", "修正前：一次 PermissionError 就讓 WeatherReceiver 停止接收",
     dict(bullets=["30 秒內刻意佔住 weather_state.json 175 次",
                   "寫入成功 102 次、安全跳過 3 次、崩潰 0 次",
                   "修正：寫檔重試，並在 10 個 DA 的 on_message 加上例外保護"]),
     "壓力測試發現並修正一個嚴重問題：檔案被鎖定時，原本會讓氣象接收器整個停止。修正後在大量佔用下仍持續更新。"),
    ("語音管線（合成語音，非真人）", "同音字校正表可能過擬合；真人辨識率尚未評估",
     dict(table=[["聲線", "乾淨", "噪音 10dB", "秒／句"], ["Yating", "23/23 100%", "23/23 100%", "1.5"],
                 ["Zhiwei", "23/23 100%", "23/23 100%", "1.3"], ["Hanhan", "23/23 100%", "20/23 87%", "1.3"]]),
     "語音評估使用合成語音，六組中有五組完全正確，加入噪音的一組為百分之八十七。"),
    ("尚未涵蓋（需要手機或真人）", "下一步：手機實測、真人語音、資料過期自動告警",
     dict(bullets=["真實手機 GPS 與手機鏡頭", "真人語音辨識率與 F8 熱鍵",
                   "Discord 實際輸入指令（本次改用相同控制器路徑）", "實際走路的行程與地理圍欄"]),
     "尚未涵蓋的項目包括真實手機、真人語音與實地行走，將在下一階段測試。"),
]


def main():
    tmp = Path(tempfile.mkdtemp())
    parts = []
    for n, (title, cap, spec, voice) in enumerate(SCENES):
        img = None
        if spec.get("image") == "__bulbs__":
            img = bulb_strip()
        elif spec.get("image"):
            img = Image.open(EV / spec["image"]).convert("RGB")
        s = slide(title, cap, img, spec.get("bullets"), spec.get("table"))
        png, wav, mp4 = tmp / f"s{n}.png", tmp / f"s{n}.wav", tmp / f"s{n}.mp4"
        s.save(png)
        dur = narrate(voice, wav)
        audio = ["-i", str(wav)] if dur else ["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono"]
        length = (dur or 4.0) + 1.0
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-i", str(png),
                        *audio, "-t", f"{length:.2f}", "-af", "apad",
                        "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                        "-r", "30", "-c:a", "aac", "-ar", "48000", "-ac", "2", str(mp4)],
                       check=True)
        parts.append(mp4)
        print(f"scene {n + 1}/{len(SCENES)} {length:.1f}s", flush=True)
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-c", "copy", str(OUT)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print("wrote", OUT)


main()
