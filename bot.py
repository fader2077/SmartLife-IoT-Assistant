

import os
import json
import time
import discord

from pathlib import Path
from typing import Literal
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

# ===== SmartLife IoT Assistant (main entry; bot_v2.py kept as backup) =====

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

# token.txt (git-ignored) takes priority over DISCORD_TOKEN in .env
TOKEN_FILE = Path(os.getenv("DISCORD_TOKEN_FILE", BASE_DIR / "token.txt"))
TOKEN = (
    TOKEN_FILE.read_text(encoding="utf-8").strip()
    if TOKEN_FILE.exists() else os.getenv("DISCORD_TOKEN")
)
GUILD_ID = int(os.getenv("DISCORD_GUILD_ID"))
DATA_DIR = Path(os.getenv("SMARTLIFE_DATA", BASE_DIR))   # Docker volume
STATE_FILE = DATA_DIR / "bulb_state.json"
WEATHER_FILE = DATA_DIR / "weather_state.json"

COLORS = {
    "red": [255, 0, 0],
    "green": [0, 255, 0],
    "blue": [0, 0, 255],
    "yellow": [255, 255, 0],
    "purple": [128, 0, 255],
    "cyan": [0, 255, 255],
    "white": [255, 255, 255],
    "orange": [255, 165, 0]
}


# ===== JSON State Management =====

def load_json(path, default):
    try:
        data = json.loads(
            path.read_text(encoding="utf-8")
        )
        return data if isinstance(data, dict) else default
    except (OSError, ValueError):
        return default


def save_state():
    temp = STATE_FILE.with_suffix(".tmp")
    temp.write_text(
        json.dumps(state, indent=4),
        encoding="utf-8"
    )
    # Windows: replace fails while the dashboard/DA is reading the file
    for attempt in range(10):
        try:
            os.replace(temp, STATE_FILE)
            return
        except PermissionError:
            time.sleep(0.05 * (attempt + 1))
    print("[Bulb] state write skipped (file locked)")


state = load_json(
    STATE_FILE,
    {
        "color": [255, 255, 255],
        "brightness": 1.0
    }
)

state.setdefault("color", [255, 255, 255])
state.setdefault("brightness", 1.0)

save_state()


# ===== Discord Bot =====

class SmartLifeBot(commands.Bot):
    async def setup_hook(self):
        guild = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=guild)
        synced = await self.tree.sync(guild=guild)
        print(f"已註冊 {len(synced)} 個指令")


import discord_log
discord_log.install()      # every channel post is also kept in SQLite for the Dashboard

bot = SmartLifeBot(
    command_prefix="!",
    intents=discord.Intents.default()
)


@bot.event
async def on_ready():
    print("=" * 40)
    print("SmartLife IoT Assistant V2")
    print(f"Bot 已上線：{bot.user}")
    print("=" * 40)


# ===== System Ping =====

@bot.tree.command(
    name="ping",
    description="測試系統連線"
)
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(
        "SmartLife IoT Assistant V2 運作正常！"
    )


# ===== RGB Control =====

@bot.tree.command(
    name="light",
    description="控制 IoTtalk 燈泡顏色"
)
async def light(
    interaction: discord.Interaction,
    color: Literal[
        "red", "green", "blue", "yellow",
        "purple", "cyan", "white", "orange"
    ]
):
    state["color"] = COLORS[color]
    save_state()

    await interaction.response.send_message(
        f"已設定燈泡目標顏色：{color}"
    )


# ===== Brightness Control =====

@bot.tree.command(
    name="brightness",
    description="調整燈泡亮度"
)
async def brightness(
    interaction: discord.Interaction,
    level: app_commands.Range[int, 0, 100]
):
    state["brightness"] = level / 100
    save_state()

    await interaction.response.send_message(
        f"已設定目標亮度：{level}%"
    )


@bot.tree.command(name="on", description="開燈")
async def light_on(interaction: discord.Interaction):
    state["brightness"] = 1.0
    save_state()

    await interaction.response.send_message(
        "已送出開燈指令"
    )


@bot.tree.command(name="off", description="關燈")
async def light_off(interaction: discord.Interaction):
    state["brightness"] = 0.0
    save_state()

    await interaction.response.send_message(
        "已送出關燈指令"
    )


# ===== Bulb Status =====

@bot.tree.command(
    name="status",
    description="查看燈泡目標狀態"
)
async def status(interaction: discord.Interaction):

    embed = discord.Embed(
        title="SmartLife V2 燈泡控制面板",
        color=discord.Color.from_rgb(*state["color"])
    )

    embed.add_field(
        name="RGB",
        value=str(state["color"])
    )

    embed.add_field(
        name="目標亮度",
        value=f'{state["brightness"] * 100:.0f}%'
    )

    embed.set_footer(text="SmartLife V2 | IoTtalk")

    await interaction.response.send_message(embed=embed)


# ===== M2 Weather Station =====

@bot.tree.command(
    name="weather",
    description="M2 與戶外氣象站即時資訊；station 可切換測站（例：屏東、高雄）"
)
@app_commands.describe(station="切換戶外氣象站：縣市或測站名（例：屏東、高雄、臺北、恆春），經 IoTtalk Join 46")
async def weather(interaction: discord.Interaction, station: str = ""):

    if station.strip():
        from smart_timer import submit
        submit("select", interaction.channel_id, target="station",
               label="station", value=station.strip()[:20])
        await interaction.response.send_message(
            f"已送出切換氣象站：{station.strip()[:20]}（TimerCommand-I → IoTtalk Join 46 → 氣象站；結果會回報在這裡）")
        return

    data = load_json(WEATHER_FILE, {})

    if not data:
        await interaction.response.send_message(
            "目前尚未收到 M2 氣象資料。"
        )
        return

    embed = discord.Embed(
        title="M2 氣象站即時監測",
        color=discord.Color.blue()
    )

    fields = [
        ("temperature", "🌡️ 溫度", "°C"),
        ("humidity", "💧 濕度", "%"),
        ("co2", "🌿 二氧化碳", "ppm")
    ]

    valid_count = 0

    for key, label, unit in fields:

        entry = data.get(key)

        try:
            age = time.time() - float(entry["timestamp"])

            if age > 30 or age < 0:
                value = "⚠️ 資料已過期"
            else:
                number = float(entry["value"])
                value = f"{number:.2f} {unit}"
                valid_count += 1

        except (TypeError, KeyError, ValueError):
            value = "尚無資料"

        embed.add_field(
            name=label,
            value=value,
            inline=False
        )

    embed.add_field(
        name="資料接收狀態",
        value=f"{valid_count}/3 項近期有效資料",
        inline=False
    )

    import info
    h = info.station()                  # Hsinchu cyber station, Joins 43-45
    if h:
        parts = [f"{h['temp']:.1f} °C" if "temp" in h else None,
                 f"濕度 {h['hum']:.0f}%" if "hum" in h else None, h.get("weather")]
        w = info._load().get("window", {})
        advice = ("　🪟 建議開窗" if w.get("value") == 1 else "　開窗建議：不需要") \
            if time.time() - w.get("timestamp", 0) < info.STATION_TTL else ""
        embed.add_field(name=f"🏫 戶外氣象站 {h.get('station', '')}（氣象署，經 IoTtalk Join 43–45、48；可用 station 切換）",
                        value="　".join(p for p in parts if p) + advice, inline=False)

    embed.set_footer(
        text="SmartLife V2 | 來源：M2、Cyber 氣象站（氣象署）/ IoTtalk"
    )

    await interaction.response.send_message(embed=embed)


# ===== Phase 3: SmartTimer / Todo (smart_timer.py) =====

from smart_timer import register_timer

register_timer(bot, state, save_state)


# ===== Phase 4: MusicPlayer / Spotify link (music.py) =====

from music import register_music

register_music(bot)


# ===== PCAgent: the computer as an IoTtalk device (pc.py) =====

from pc import register_pc
from funhub import register_fun
from market import register_market
from scene import register_scene
from info import register_info

register_pc(bot)
register_fun(bot)
register_market(bot)
register_scene(bot)
register_info(bot)          # command 100 of Discord's 100

# ===== Phase 5: PoseMonitor commands (pose.py; inference runs in its DA) =====

from pose import register_pose

register_pose(bot)


# ===== Phase 6: phone GPS trips (gps.py) =====

from gps import register_gps

register_gps(bot)


# ===== Phase 7: voice assistant intents (assistant.py; mic/TTS in its DA) =====

from assistant import register_assistant

register_assistant(bot, state, save_state, COLORS)


# ===== Phase 8: scenario automation (scenes.py); dashboard runs separately =====

from scenes import register_scenes

register_scenes(bot)


# ===== Data-staleness alerts (watchdog.py) =====

from watchdog import register_watchdog

register_watchdog(bot)


# ===== Start =====

if not TOKEN:
    raise RuntimeError("請設定 DISCORD_TOKEN")

bot.run(TOKEN)
