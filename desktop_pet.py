"""Desktop pet: floating, always-on-top assistant (like the Codex app pet).

- Sits on the desktop over other windows; transparent background, drag to move
  (position remembered), double-click opens the Dashboard.
- Animates the same Pixel Weaver states as the Dashboard (/api/state avatar).
- Speech bubble pops up for new events (timer done, scenes, music, replies) and
  stays while a data-staleness alert is active.
- Right-click menu runs common actions through /api/action, i.e. the same bot
  controller -> IoTtalk path as Discord and voice. It never writes device state.

Run (Dashboard must be running): py desktop_pet.py
"""

import json
import os
import threading
import time
import tkinter as tk
import urllib.request
import webbrowser
from pathlib import Path
from tkinter import simpledialog

from PIL import Image, ImageTk

BASE = Path(__file__).resolve().parent
URL = os.getenv("DASHBOARD_URL", "http://127.0.0.1:5000")
POS = Path(os.getenv("SMARTLIFE_DATA", BASE)) / "pet_pos.json"
SCALE = float(os.getenv("PET_SCALE", 0.75))
KEY = "#ff00fe"                   # window colour made transparent
INK, PANEL, SIGNAL = "#191919", "#f5f4f0", "#e96a26"
FONT = ("Microsoft JhengHei", 10)
BUBBLE_FONT = ("Microsoft JhengHei", 11, "bold")
TYPE_STEP = 2                     # characters added per 40 ms tick (typewriter)
CELL_W, CELL_H = 192, 208         # web/static/pet.webp: 8 x 11 cells
STATES = {"hot": (6, 6), "tired": (5, 8),
          "idle": (0, 7), "waving": (3, 4), "waiting": (6, 6),
          "jumping": (4, 5), "review": (8, 6), "failed": (5, 8)}
BUBBLE_SECONDS = 8


def status_line(data):
    """'🍅2/4 專注 12:34（暫停）　姿勢 85' from /api/state."""
    data = data or {}
    t, ps, pomo = data.get("timer"), data.get("pose_score"), data.get("pomodoro")
    timer = ""
    if t:
        r = t["remaining"]
        timer = (f"{'專注' if t['mode'] == 'study' else '休息'} {r // 60:02d}:{r % 60:02d}"
                 + ("（暫停）" if t.get("paused") else ""))
        if pomo:
            timer = f"🍅{pomo['k']}/{pomo['n']} " + timer
    return "　".join(x for x in (timer, f"姿勢 {ps}" if ps is not None else "") if x)
W, BUBBLE_H = 300, 104


def subtitle(text, limit=40):
    """Device replies -> one short spoken-style line: first line, no
    parenthesised notes, first sentence, at most `limit` characters."""
    import re
    t = str(text or "").split("\n")[0]
    t = re.sub(r"（[^）]*）|\([^)]*\)", "", t)
    t = re.sub(r"https?://\S+", "", t)                    # links stay in Discord
    t = re.split(r"[；。]", t)[0].strip(" ，、：")
    return t if len(t) <= limit else t[:limit - 1] + "…"


def rounded(c, x0, y0, x1, y1, r, **kw):
    """Rounded rectangle on a Tk canvas (smoothed polygon)."""
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
           x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, **kw)


def load_frames():
    sheet = Image.open(BASE / "web" / "static" / "pet.webp").convert("RGBA")
    size = (int(CELL_W * SCALE), int(CELL_H * SCALE))
    frames = {}
    for name, (row, n) in STATES.items():
        frames[name] = []
        for i in range(n):
            cell = sheet.crop((i * CELL_W, row * CELL_H,
                               (i + 1) * CELL_W, (row + 1) * CELL_H))
            cell = cell.resize(size, Image.NEAREST)
            # hard alpha edge: colour-key transparency has no partial alpha
            bg = Image.new("RGBA", size, KEY)
            mask = cell.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
            bg.paste(cell, (0, 0), mask)
            frames[name].append(bg.convert("RGB"))
    return frames, size


def api(path, body=None):
    req = urllib.request.Request(
        URL + path, data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3) as r:
        return json.loads(r.read())


class Pet:
    def __init__(self):
        self.root = root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-transparentcolor", KEY)
        root.configure(bg=KEY)

        frames, (pw, ph) = load_frames()
        self.frames = {k: [ImageTk.PhotoImage(f) for f in v]
                       for k, v in frames.items()}
        self.h = BUBBLE_H + ph + 22
        self.c = tk.Canvas(root, width=W, height=self.h, bg=KEY,
                           highlightthickness=0)
        self.c.pack()
        self.sprite = self.c.create_image(W - pw // 2 - 8, BUBBLE_H + ph // 2,
                                          image=self.frames["idle"][0])
        self.status = self.c.create_text(W - pw // 2 - 8, self.h - 9, text="",
                                         font=("Consolas", 9, "bold"), fill=INK)
        self.state, self.frame = "idle", 0
        self.data, self.alerts, self.last_event = None, [], None
        self.bubble_until, self.bubble_text, self.typed = 0, "", 0
        self.head_x = W - pw // 2 - 8

        try:
            x, y = json.loads(POS.read_text())
        except (OSError, ValueError):
            x = root.winfo_screenwidth() - W - 24
            y = root.winfo_screenheight() - self.h - 64
        root.geometry(f"{W}x{self.h}+{x}+{y}")

        for seq, fn in (("<ButtonPress-1>", self.press), ("<B1-Motion>", self.drag),
                        ("<ButtonRelease-1>", self.release),
                        ("<Double-Button-1>", lambda e: webbrowser.open(URL)),
                        ("<Button-3>", self.menu)):
            self.c.bind(seq, fn)

        threading.Thread(target=self.poll, daemon=True).start()
        self.animate()
        self.render()

    # ---- window movement ----
    def press(self, e):
        self.dx, self.dy = e.x, e.y

    def drag(self, e):
        self.root.geometry(f"+{e.x_root - self.dx}+{e.y_root - self.dy}")

    def release(self, e):
        try:
            POS.write_text(json.dumps([self.root.winfo_x(), self.root.winfo_y()]))
        except OSError:
            pass

    # ---- actions (same whitelist as the Dashboard) ----
    def send(self, intent, note="已送出，等待 IoTtalk 裝置回應…"):
        def run():
            try:
                api("/api/action", intent)
                self.say(note)
            except Exception:
                self.say("命令沒有送出：Dashboard 未執行？")
        threading.Thread(target=run, daemon=True).start()

    def ask_text(self):
        text = simpledialog.askstring("對助理說", "例如：我想聽點輕鬆的音樂",
                                      parent=self.root)
        if text and text.strip():
            self.send({"intent": "text", "text": text.strip()[:100]})

    def menu(self, e):
        m = tk.Menu(self.root, tearoff=0, font=FONT)
        m.add_command(label="對助理說…", command=self.ask_text)
        m.add_separator()
        m.add_command(label="讀書模式 25 分", command=lambda: self.send(
            {"intent": "timer", "action": "study", "minutes": 25}))
        m.add_command(label="休息 5 分", command=lambda: self.send(
            {"intent": "timer", "action": "break", "minutes": 5}))
        m.add_command(label="暫停計時", command=lambda: self.send(
            {"intent": "timer", "action": "pause"}))
        m.add_command(label="繼續計時", command=lambda: self.send(
            {"intent": "timer", "action": "resume"}))
        m.add_command(label="番茄鐘 4 輪", command=lambda: self.send(
            {"intent": "pomodoro", "rounds": 4}))
        m.add_command(label="停止計時", command=lambda: self.send(
            {"intent": "timer", "action": "stop"}))
        m.add_separator()
        m.add_command(label="開燈", command=lambda: self.send({"intent": "light_on"}))
        m.add_command(label="關燈", command=lambda: self.send({"intent": "light_off"}))
        m.add_command(label="音樂 播放／暫停", command=self.toggle_music)
        m.add_command(label="睡前模式", command=lambda: self.send({"intent": "sleep"}))
        m.add_command(label="喚醒詞 開", command=lambda: self.send(
            {"intent": "voice_wake", "on": True}))
        m.add_command(label="喚醒詞 關", command=lambda: self.send(
            {"intent": "voice_wake", "on": False}))
        m.add_command(label="姿勢提醒暫停 30 分", command=lambda: self.send(
            {"intent": "pose_snooze", "minutes": 30}))
        m.add_separator()
        m.add_command(label="開啟控制台", command=lambda: webbrowser.open(URL))
        m.add_command(label="結束桌寵", command=self.root.destroy)
        m.tk_popup(e.x_root, e.y_root)

    def toggle_music(self):
        playing = "▶" in ((self.data or {}).get("music") or "")
        self.send({"intent": "music", "action": "pause" if playing else "play"})

    # ---- state ----
    def poll(self):
        while True:
            try:
                s = api("/api/state")
                self.root.after(0, self.update, s)
            except Exception:
                self.root.after(0, self.update, None)
            time.sleep(2)

    def say(self, text, seconds=BUBBLE_SECONDS):
        text = subtitle(text)
        if text != self.bubble_text:
            self.typed = 0                        # restart the typewriter
        self.bubble_text, self.bubble_until = text, time.time() + seconds

    def update(self, s):
        self.data = s
        if s is None:
            self.state, self.alerts = "failed", ["Dashboard 沒有回應（py dashboard.py）"]
            return
        new_alerts = s.get("alerts", [])
        if new_alerts and new_alerts != self.alerts:
            self.say(new_alerts[0], 30)
        self.alerts = new_alerts
        ev = s["events"][0] if s["events"] else None
        key = ev and (ev["time"], ev["text"])
        if key and self.last_event is not None and key != self.last_event:
            self.say(ev["text"])
        if key:
            self.last_event = key
        state = "failed" if self.alerts else s.get("avatar", "idle")
        if state != self.state:
            self.state, self.frame = state, 0

    def animate(self):
        frames = self.frames.get(self.state, self.frames["idle"])
        self.frame = (self.frame + 1) % len(frames)
        self.c.itemconfigure(self.sprite, image=frames[self.frame])
        self.root.after(160, self.animate)

    def render(self):
        c = self.c
        c.delete("bubble")
        c.itemconfigure(self.status, text=status_line(self.data))
        alert = subtitle(self.alerts[0]) if self.alerts else ""
        text = self.bubble_text if time.time() < self.bubble_until else alert
        if text:
            self.typed = min(len(text), self.typed + TYPE_STEP)
            shown = text[:self.typed]
            x1 = min(W - 4, self.head_x + 40)
            wrap = x1 - 4 - 24                        # widest text that fits inside the bubble
            full = c.create_text(0, 0, text=text, anchor="nw", width=wrap,
                                 font=BUBBLE_FONT, tags="bubble")
            fx0, fy0, fx1, fy1 = c.bbox(full)        # size of the finished line
            c.delete(full)
            bw, bh = fx1 - fx0 + 24, fy1 - fy0 + 16
            x0 = max(4, x1 - bw)
            y1 = BUBBLE_H - 12                        # bottom just above the head
            y0 = max(2, y1 - bh)
            edge = SIGNAL if text == alert and alert else INK
            rounded(c, x0, y0, x1, y1, 12, fill=PANEL, outline=edge, width=2, tags="bubble")
            hx = max(x0 + 18, min(x1 - 18, self.head_x))   # tail points at the head
            c.create_polygon(hx - 8, y1 - 1, hx + 8, y1 - 1, hx, y1 + 10,
                             fill=PANEL, outline=edge, width=2, tags="bubble")
            c.create_line(hx - 7, y1 - 1, hx + 7, y1 - 1, fill=PANEL, width=3, tags="bubble")
            c.create_text(x0 + 12, y0 + 8, text=shown, anchor="nw", width=wrap,
                          font=BUBBLE_FONT, fill=INK, tags="bubble")
            c.tag_bind("bubble", "<Button-1>", lambda e: self.say("", 0))
        else:
            self.typed = 0
        self.root.after(40 if text and self.typed < len(text) else 250, self.render)


if __name__ == "__main__":
    Pet().root.mainloop()
