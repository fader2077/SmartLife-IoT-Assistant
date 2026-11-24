"""MusicPlayer: local music controlled through IoTtalk.

  Discord /music_* -> smart_timer.submit(target="music") -> timer_commands
  TimerBridge IDF TimerCommand-I -> IoTtalk Join -> MusicPlayer ODF MusicControl-O
      -> receive_command(): pygame plays on this PC's speaker, then emits a
         status event (source="music")
  MusicPlayer IDF MusicStatus-I -> IoTtalk Join -> TimerBridge ODF TimerNotify-O
      -> Bot notify_loop -> Discord

Discord first answers "已送出命令"; "播放器已執行" only arrives after the
player really executed the command and the event came back through IoTtalk.

Only legally obtained local files in D:\\iot\\SmartLife\\music are played.
Spotify is never controlled from here (see /spotify in register_music).
"""

import os
import time
from pathlib import Path

import smart_timer as st

MUSIC_DIR = st.BASE / "music"
EXTENSIONS = {".mp3", ".wav", ".ogg"}

# Player state lives in the MusicPlayer DA process only
player = {"index": 0, "state": "STOPPED", "volume": 50, "started": 0.0}
_mixer = None


def playlist():
    if not MUSIC_DIR.is_dir():
        return []
    return sorted(p for p in MUSIC_DIR.iterdir()
                  if p.suffix.lower() in EXTENSIONS)


def mixer():
    global _mixer
    if _mixer is None:
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame
        pygame.mixer.init()
        _mixer = pygame.mixer
    return _mixer


def _load_and_play(tracks):
    m = mixer()
    player["index"] %= len(tracks)
    m.music.load(str(tracks[player["index"]]))
    m.music.set_volume(player["volume"] / 100)
    m.music.play()
    player["state"] = "PLAYING"
    player["started"] = time.time()


def status_text(tracks=None):
    tracks = playlist() if tracks is None else tracks
    name = tracks[player["index"] % len(tracks)].name if tracks else "（無曲目）"
    state = {"PLAYING": "播放中", "PAUSED": "已暫停",
             "STOPPED": "已停止"}[player["state"]]
    return (f"🎵 {state}：{name}（{player['index'] % max(len(tracks), 1) + 1}"
            f"/{len(tracks)}），音量 {player['volume']}%")


def execute(action, value=None):
    """Run one player action; returns the reply text. Raises nothing."""
    tracks = playlist()
    if action != "status" and not tracks:
        return f"播放器無法執行：{MUSIC_DIR} 沒有音樂檔"

    m = mixer() if tracks else None

    if action == "play":
        if isinstance(value, str) and not value.isdigit():
            # voice: play by (partial) file name, case-insensitive
            hits = [n for n, p in enumerate(tracks)
                    if value.lower() in p.stem.lower()]
            note = ""
            if hits:
                player["index"] = hits[0]
            else:
                note = f"（清單中沒有「{value}」，改播目前曲目）"
            _load_and_play(tracks)
            return "播放器已執行。" + note + "\n" + status_text(tracks)
        elif value is not None:
            if not 1 <= int(value) <= len(tracks):
                return f"曲目編號需在 1–{len(tracks)}"
            player["index"] = int(value) - 1
        _load_and_play(tracks)
    elif action == "pause":
        if player["state"] != "PLAYING":
            return "播放器未在播放，無法暫停。\n" + status_text(tracks)
        m.music.pause()
        player["state"] = "PAUSED"
    elif action == "resume":
        if player["state"] == "PAUSED":
            m.music.unpause()
            player["state"] = "PLAYING"
        elif player["state"] == "STOPPED":
            _load_and_play(tracks)
    elif action == "stop":
        if m:
            m.music.stop()
        player["state"] = "STOPPED"
    elif action in ("next", "previous"):
        player["index"] += 1 if action == "next" else -1
        _load_and_play(tracks)
    elif action == "volume":
        player["volume"] = max(0, min(100, int(value)))
        if m:
            m.music.set_volume(player["volume"] / 100)
    elif action != "status":
        return f"不支援的音樂指令：{action}"

    return "播放器已執行。\n" + status_text(tracks)


def auto_advance():
    """Called every second by the IDF: go to the next track at track end."""
    if player["state"] == "PLAYING" and _mixer is not None \
            and not _mixer.music.get_busy() \
            and time.time() - player["started"] > 1:
        player["index"] += 1
        tracks = playlist()
        if tracks:
            _load_and_play(tracks)
            print("[Music] auto next", status_text(tracks), flush=True)


# =================================
# MusicPlayer DA callbacks
# =================================

def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "music")
        if not cmd:
            return
        try:
            text = execute(cmd["action"], cmd.get("value"))
        except Exception as e:  # player failure must still answer Discord
            text = f"播放器執行失敗：{e!r}"
        st.emit(db, cmd["id"], text, ack=True, source="music")

    print("[Music Command]", cmd["action"], "->", text.splitlines()[-1],
          flush=True)


def next_status():
    auto_advance()
    return st.next_event("music")


# =================================
# Discord Slash Commands
# =================================

def register_music(bot):
    import asyncio
    import discord
    from discord import app_commands

    async def send(i, action, **extra):
        await asyncio.to_thread(st.submit, action, i.channel_id,
                                target="music", **extra)
        await i.response.send_message(
            "已送出命令至 IoTtalk，等待 MusicPlayer 回應…", ephemeral=True
        )

    def simple(name, action, desc):
        @bot.tree.command(name=name, description=desc)
        async def command(i: discord.Interaction):
            await send(i, action)

    @bot.tree.command(name="music_play", description="播放本機音樂（可指定曲目編號）")
    async def music_play(
        i: discord.Interaction,
        track: app_commands.Range[int, 1, 999] | None = None
    ):
        await send(i, "play", value=track)

    simple("music_pause", "pause", "暫停音樂")
    simple("music_resume", "resume", "繼續播放")
    simple("music_stop", "stop", "停止音樂")
    simple("music_next", "next", "下一首")
    simple("music_previous", "previous", "上一首")
    simple("music_status", "status", "查詢播放器狀態（由播放器回報）")

    @bot.tree.command(name="music_volume", description="音量 0–100")
    async def music_volume(
        i: discord.Interaction, level: app_commands.Range[int, 0, 100]
    ):
        await send(i, "volume", value=level)

    @bot.tree.command(name="playlist", description="列出本機播放清單")
    async def show_playlist(i: discord.Interaction):
        tracks = playlist()
        text = "\n".join(f"{n}. {p.stem}" for n, p in
                         enumerate(tracks[:25], 1)) or "music 資料夾沒有音樂檔。"
        await i.response.send_message(text, ephemeral=True)

    @bot.tree.command(name="spotify", description="開啟 Spotify 官方歌單連結")
    async def spotify(i: discord.Interaction):
        # Official link only: no API control, no voice control, no re-streaming
        url = os.getenv("SPOTIFY_PLAYLIST_URL")
        await i.response.send_message(
            f"🎧 Spotify 官方歌單：{url}\n（請在 Spotify 官方 App 播放）"
            if url else "尚未設定 SPOTIFY_PLAYLIST_URL（.env）。",
            ephemeral=True
        )
