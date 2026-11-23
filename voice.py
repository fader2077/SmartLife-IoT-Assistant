"""VoiceAssistant DA logic (.venv-voice): microphone + STT in, TTS out.

  /voice_listen (or F8 push-to-talk on this PC)
      -> record -> faster-whisper -> emit(source="voice", transcript=...)
  VoiceAssistant IDF VoiceCommand-I -> IoTtalk Join -> TimerBridge ODF
      TimerNotify-O -> bot event hook -> assistant.parse -> devices
  Reply text -> TimerBridge IDF TimerCommand-I (target "voice", "speak")
      -> IoTtalk Join -> VoiceAssistant ODF VoiceControl-O -> TTS speaker

STT/TTS failure never breaks Discord: errors are reported as events.
"""

import os
import threading

import smart_timer as st
import speech

state = {"persona": "normal", "busy": threading.Lock(), "channel": None}
HOTKEY_SECONDS = 5


def listen(seconds, rid=None):
    """Record + transcribe; emit the transcript (rid None = anchor for F8)."""
    if not state["busy"].acquire(blocking=False):
        return "語音助理忙碌中（正在錄音或播放）。"
    try:
        try:
            text = speech.transcribe(speech.record(seconds))
        except Exception as e:
            return f"🎙️ 錄音或語音辨識失敗：{e!r}"
        with st.database() as db:
            if rid is None:
                channel = state["channel"] or os.getenv("SMARTLIFE_CHANNEL_ID")
                if not channel:
                    return "尚未知道要回覆的 Discord 頻道，請先用一次 /voice_listen。"
                rid = st.anchor(db, channel, "voice")
            st.emit(db, rid, f"🎙️ 聽到：「{text or '（無聲音）'}」",
                    source="voice", transcript=text)
        return None   # transcript event already sent
    finally:
        state["busy"].release()


def execute(cmd):
    action, value = cmd["action"], cmd.get("value")
    if action == "listen":
        return listen(int(value or 5), cmd["id"])
    if action == "speak":
        try:
            with state["busy"]:
                speech.speak(str(value)[:300], state["persona"])
            return ""          # silent ack: nothing to post in Discord
        except Exception as e:
            return f"🔇 語音播放失敗：{e!r}"
    if action == "persona":
        if value not in speech.PERSONAS:
            return f"未知角色：{value}"
        state["persona"] = value
        speech.speak("角色切換完成。", value)
        return f"語音角色已切換為 {value}（原創風格聲線，AI 合成）。"
    return f"不支援的語音指令：{action}"


def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "voice")
        if not cmd:
            return
        row = db.execute("SELECT channel FROM timer_commands WHERE id = ?",
                         (cmd["id"],)).fetchone()
        state["channel"] = row["channel"]    # reply channel for F8 too
    text = execute(cmd)     # may record/speak for seconds: outside DB lock
    if text is not None:
        with st.database() as db:
            st.emit(db, cmd["id"], text, ack=True, source="voice")
    elif cmd["action"] == "listen":
        # transcript event exists; acknowledge the command explicitly
        with st.database() as db:
            st.emit(db, cmd["id"], "", ack=True, source="voice")
    print("[Voice Command]", cmd["action"], flush=True)


def start_hotkey():
    """F8 = push-to-talk on this PC (records HOTKEY_SECONDS seconds)."""
    from pynput import keyboard

    def on_press(key):
        if key == keyboard.Key.f8:
            threading.Thread(target=lambda: print(
                "[Voice F8]", listen(HOTKEY_SECONDS) or "sent", flush=True),
                daemon=True).start()

    keyboard.Listener(on_press=on_press, daemon=True).start()
