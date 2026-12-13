# CHANGELOG

## 2026-11-23 — Phase 3 SmartTimer

- `bot.py` is now the main entry: contents of the working `bot_v2.py` plus `register_timer()`. `bot_v2.py` unchanged as backup. Old `bot.py` (which reset bulb state on every start) moved to `backup\2026-11-23\`.
- `smart_timer.py`:
  - No top-level `discord` import, so DA processes can import it.
  - `SMARTLIFE_OWNER_ID` / `SMARTLIFE_CHANNEL_ID` optional (previously `KeyError` crash when missing). Notifications go to the channel the command came from.
  - Notify loop marks events notified even on send failure (previously a mismatched channel caused a retry every second forever).
  - Events not received through IoTtalk within 300 s are skipped so one lost event cannot block the queue.
  - Added `/sleep` (light off, stop focus + water, keep alarms/reminders, list todos) and `/todo_delete`.
  - Replacing an active study/break timer is announced explicitly.
  - Todos store `created_at` / `completed_at`.
  - Light events: blue (study), green (break / study finished), white (stop / break finished), off (sleep).
- DA: the DA Generator downloads were split (IDF-only and ODF-only zips per device). Merged into one DA per device: `smarttimer314833008\` and `timerbridge314833008\`. SA calls `smart_timer` directly instead of the generated `safuncs` stubs (same approach that fixed WeatherReceiver).
- Decision: Todos stay local SQLite only (no IoTtalk device); timer, reminder, water, alarm and sleep go through IoTtalk.
- Added `tests\test_smart_timer.py` (offline, simulated IoTtalk hop).

## 2026-11-23 (later) — IoTtalk integration

- Bound TimerBridge/SmartTimer DM instances in SmartLife_314833008 via Browser MCP (Join 10/11 already existed).
- Real end-to-end PASS: Discord /study demo_seconds:15 -> IoTtalk Join 11 -> SmartTimer -> Join 10 -> TimerBridge -> Discord notice + bulb_state.json blue->green.
- Switched running bot from bot_v2.py to bot.py (19 commands registered).
- Restarted the 3 old DAs (running since 2026-11-21); all re-registered with same IDs.
- Found: M2 IDF publishes to iot.iottalk.tw but Join 5/6/7 deliver nothing to WeatherReceiver since 2026-11-21 05:00; Bulb web DA registration expired (now 1cfa.Bulb, unbound). Both need Project GUI, which now requires the project password.

## 2026-11-23 (late) — Bindings and brightness fix

- Root cause of the dead light and M2 paths: DiscordBridge, M2 and Bulb were unbound in the project. Rebound them, including Bulb under its new name 1cfa.Bulb.
- bot.py reads the Discord token from token.txt (git-ignored) and falls back to .env.
- Brightness: IoTtalk rescales Luminance-O unpredictably while Color-O passes raw values. Join 3 ODF function is now lum_full_314833008 (constant 100). DiscordBridge sends color * brightness on DiscordColor-I. The bulb_state.json contract is unchanged.

## 2026-11-23 (night) — Phase 4 MusicPlayer

- New music.py: pygame 2.6.1 local player with play/pause/resume/stop/next/previous/volume/status and auto-advance at track end. Added /playlist and /spotify (official link only, from SPOTIFY_PLAYLIST_URL).
- smart_timer.py: commands carry a target (timer or music) and events carry a source. claim_command() is shared validation. next_event(source) is filtered per device. DB migration adds the timer_events.source column.
- IoTtalk: new DFs MusicStatus-I_314833008 and MusicControl-O_314833008, new DM MusicPlayer_314833008, Join 12 (TimerCommand-I -> MusicControl-O) and Join 13 (MusicStatus-I -> TimerNotify-O).
- New DA folder musicplayer314833008\ (DAI/DAN copied from the generated DAs; SA calls music.py).
- Demo audio: tools\make_demo_music.py synthesizes three original tones into music\.
- Decision: reuse the TimerBridge command queue instead of a second bridge device (fewer DFs/Joins). Trade-off: a single FIFO.

## 2026-11-23 (late night) — Phase 5 PoseMonitor

- New pose.py: MediaPipe Pose Landmarker (lite, models\pose_landmarker_lite.task) with local inference at 5 fps. Frames are never stored or uploaded.
  - classify(): AWAY, UNKNOWN (visibility below 0.5), POSTURE_WARNING (shoulder tilt over 0.18, or head height below 70 % of the calibrated baseline), PRESENT.
  - Monitor: debounced transitions (AWAY needs 5 s), auto-calibration from 10 samples, away/return notices, posture warning with 60 s cooldown, one sedentary notice per sitting.
- Separate venv .venv-pose (requirements-pose.txt) so the main env is untouched. The main bot imports pose.py without mediapipe.
- IoTtalk: DFs Posture-I_314833008 (IDF string) and PoseControl-O_314833008 (ODF string), DM PoseMonitor_314833008, Join 14 (TimerCommand-I -> PoseControl-O) and Join 15 (Posture-I -> TimerNotify-O).
- Discord: /posture_start, /posture_stop, /posture, /sedentary (seconds).
- Camera source comes from POSE_CAMERA (index, URL or file). Camera-open failure is reported to Discord. The camera is released on every exit path (verified by reopening it).

## 2026-11-24 — Phase 6 GPS trips

- Plan A: use the platform GPS Cyber Device (phone page /da/GPS/, IDF Geolocation). The Smartphone DA has no location data.
- New DF Location-O_314833008 (ODF string) and DM TripLogger_314833008. Join 18: Geolocation -> Location-O with ODF function latlng_314833008 (formats "lat,lng" to avoid IoTtalk numeric rescaling).
- New gps.py and DA triplogger314833008\: point filtering, Haversine distance, trips, geofence with hysteresis, Leaflet map file. Location replies are ephemeral only, and the DA log does not print coordinates.
- smart_timer.notify_direct() sends Discord notices for data that already passed through IoTtalk without using the command queue.
- Removed two accidental duplicate TripLogger device objects from the project (unbound, no joins).
- SPOTIFY_PLAYLIST_URL appended to .env; /spotify verified.

## 2026-11-24 (later) — Google Maps links, posture snapshot

- Real phone GPS flows end to end (GPS object auto-bound to 9d4d.GPS).
- /location adds a Google Maps search link; /trip_history adds a Google Maps walking-route link (Maps URLs, no API key).
- /posture_snapshot saves raw + skeleton JPEGs to evidence\snapshots\ and attaches them in Discord. Only on explicit command; images stay local and never pass through IoTtalk.
- emit(files=...) attaches files in notify_loop, restricted to files under the project folder.

## 2026-11-24 (night) — Phase 7 voice assistant

- New speech.py: WinRT zh-TW system TTS (Yating; Zhiwei for coach and keynote personas) and faster-whisper small STT, both local. New voice.py for the device side (listen, speak, persona, F8 push-to-talk).
- New assistant.py: rule-based whitelisted intents (light, brightness, M2 weather, study/break/timer/stop, music play-by-name/control, todo add/list, sleep, snapshot, posture). Spotify voice requests are refused per policy.
- smart_timer: event_hooks so the bot can react to device events, emit(**extra), anchor(), and silent events (empty text) are not posted.
- music.execute(play) accepts a name substring.
- IoTtalk: DFs VoiceCommand-I_314833008 and VoiceControl-O_314833008, DM VoiceAssistant_314833008, Join 16 (TimerCommand-I -> VoiceControl-O) and Join 17 (VoiceCommand-I -> TimerNotify-O).
- Separate .venv-voice (requirements-voice.txt).
- Music: four public-domain recordings from Internet Archive, with licenses in music\LICENSES.md.

## 2026-11-24 (night) — Phase 8 scenes and dashboard

- Reviewed the reference Hikari demo video (keyframes) and the Canva deck through the browser, with no download and no third-party plugin.
- New scenes.py: the single scene controller. study_mode (timer + focus music + posture + TTS), reactions keyed by event kind (study_done, break_done, sleep, sedentary, posture_warning, fence_enter). Stale events are ignored, and break music plays only in study-mode sessions.
- Device events now carry a structured kind.
- New dashboard.py (Flask, 127.0.0.1 only) and web\dashboard.html. Whitelisted intents go to the ui_requests table, and the bot executes them with the shared assistant executor, so every action goes through IoTtalk. Voice 開始讀書 maps to study_mode.
- tests\test_dashboard.py added; test_music no longer hard-codes the track count.

## 2026-11-24 (late night) — Phase 9 docs

- Sleep scene verified end to end.
- docs\REPORT.md (full report from real test results only) and docs\DEMO_SCRIPT.md (demo shot list).
- Word report (docs\SmartLife_期末報告.docx) and a 14-slide deck (docs\SmartLife_期末簡報.pptx), generated by tools\make_*.py in .venv-docs and checked through Office PDF renders.

## 2026-11-24 (early morning) — phone GPS, voice eval, Qwen3-TTS, avatar, DevOps

- PhoneGPS_314833008 (fixed device_id) with phone page /phone (token), Join 21 to TripLogger. Platform GPS (Join 18) kept as fallback.
- Voice: STT vocabulary prompt and homophone normalization; synthetic-speech eval moved from 71-86% to 95-100% (docs\voice_eval.md).
- Qwen3-TTS local server (GPU) as primary TTS with Windows-voice fallback; synthesized chime before speech.
- Pose: side-view fix (narrow shoulders become UNKNOWN), selectable POSE_MODEL, fake-person evaluation with openly licensed photos.
- Dashboard avatar from the user's sprite sheet.
- SMARTLIFE_DATA data directory, Dockerfile, docker-compose.yml, GitHub Actions CI; image built and tests passed in the container.

## 2026-11-24 (morning) — phone camera, forecast, LLM fallback

- Phone camera: phone page streams JPEG (~3 fps) to /api/phone/frame (token, memory only). /api/phone/mjpeg relays it to OpenCV. /posture_start camera:phone. Verified end to end (calibration, present, release).
- Open-Meteo forecast (forecast.py, /forecast, voice 明天天氣/會不會下雨) using a location rounded to 2 decimals.
- Gemini LLM fallback (llm.py) only for rule-unknown sentences: schema-constrained JSON plus assistant.validate() whitelist (shared with the dashboard). Retries on a second model.
- CI action versions bumped (checkout@v5, setup-python@v6). Removed the stray Discord DM messages.

## 2026-11-24 (09:00) — full PC test, robustness fixes

- Full PC-side test (docs\TEST_REPORT.md, docs\SmartLife_全面測試報告.docx, docs\SmartLife_全面測試.mp4 with Qwen narration).
- Fix: an exception in any ODF callback stopped the paho MQTT loop (seen as WeatherReceiver PermissionError on os.replace). All DAI.on_message calls are now guarded; WeatherReceiver and bot save_state retry os.replace. Stress test: 175 forced locks, 102 writes, 3 skips, 0 crashes.
- Incident: an IoTtalk server reset turned the project off and unbound every device. Recovered by switching the project on, re-registering the DAs and rebinding (Bulb is now 82d3.Bulb).
- LLM prompt lists the real playlist names; play-by-name falls back to the current track instead of failing.
- Dashboard free-text command box goes through the same handle() as voice (rules, then LLM).

## 2026-11-24 (12:40) — staleness alerts, dashboard redesign, desktop pet

- watchdog.py: alerts once per outage (and once on recovery) when the M2 stream through IoTtalk is older than 120 s or a queued command is not claimed by its device within 60 s. Goes through the normal event queue, so Discord, the Dashboard banner and the desktop pet all show it. tests/test_watchdog.py added to CI.
- Dashboard redesigned with the web-design-engineer skill (Dieter Rams / Braun panel: one orange signal colour, IBM Plex, 3 px radius, hairline grid, dark mode). All element IDs, intents and API endpoints unchanged.
- desktop_pet.py: floating always-on-top Pixel Weaver (similar to the Codex app pet). It has a transparent background, can be dragged (position saved), and opens the Dashboard on double-click. It shows speech bubbles for new events and alerts, and has a right-click menu of actions that use the same /api/action whitelist.
- Live test: stopped the M2 DA. The alert arrived about 2 min later in Discord, the Dashboard and the pet. After the DA was restarted, the recovery message was posted.

## 2026-11-24 (evening) — 雲端／電腦分離部署：只靠 IoTtalk 連線

- 問題：裝置收命令（`claim_command`）與 Bot 收事件（`receive_event`）都要求資料列已存在於同一個 smartlife.db。Bot 放雲端、音樂／姿態／語音 DA 留在電腦時，兩邊資料庫不同，所有命令與回覆都被丟棄。
- `smart_timer.py`：
  - 命令與事件 JSON 加上 `channel`、`ts`（命令）與 HMAC-SHA256 簽章 `sig`（金鑰 `SMARTLIFE_LINK_KEY`，兩台主機設同一個值）。
  - 本機資料庫查不到時，只接受簽章正確且未過期（命令 120 秒、事件 300 秒）的訊息，並寫入本機資料庫，重複推送仍會被擋下。沒有金鑰時行為與以前相同（只接受同一台主機的訊息）。
  - 事件重送改成輪流（`last_sent` 欄位）：新事件優先，遺失的事件不會卡住佇列。
  - 收到裝置確認時同時把雲端命令標成已處理，watchdog 不會誤報。
  - 會自己讀取 `.env`（DA 程序原本不讀）。
- 新增 `tests/test_split_host.py`（兩個資料庫模擬兩台主機：往返、重複、偽造、過期、未簽章、錯誤金鑰、輪流重送），已加入 CI。
- `.venv-voice` 補裝 python-dotenv。

## 2026-11-24 (night) — 一鍵啟動、姿態加強、喚醒詞、M2 歷史曲線

參考 Kayxue IoTtalk Rust DA（自動重啟）、desk.ai、BatesPosture、Hikari（openWakeWord）、HomeTalk。

- `start_all.py`：一次啟動 14 個程序並監控，掛掉自動重啟，經事件佇列通知 Discord／Dashboard／桌寵。已在執行的程序直接沿用，不重複啟動（同一 device_id 不可雙開）。5 分鐘內重啟 5 次就停止重啟並發告警。另有 `status`、`stop`、`--skip`。改成每輪只掃描一次程序表（原本每個服務各掃一次，Windows 上每次約 5 秒）。
- `pose.py`：
  - 姿勢分數 0–100（任一規則達到警告門檻時扣 50 分），每 30 秒經 IoTtalk 送一次不發 Discord 的心跳事件，給 Dashboard 畫 10 分鐘趨勢。
  - 離螢幕太近提醒（肩寬 > 校準值 135%）。
  - 20-20-20 護眼提醒（`POSE_EYE_REST`，預設 1200 秒，0 為關閉）。
  - `/posture_snooze`：暫停提醒，Dashboard 與桌寵也有按鈕。
- `voice.py`：openWakeWord 喚醒詞（預設「hey jarvis」，ONNX 在本機執行，不錄音也不上傳）。預設關閉，用 `/voice_wake on|off`、桌寵選單或環境變數 `VOICE_WAKE=1` 開啟。偵測時若自己的 TTS 正在播放就不觸發；偵測到時先關閉麥克風串流，再錄製指令。
- WeatherReceiver SA：每個量測項目每分鐘寫一筆到 `weather_history`，保留 7 天。只盡力寫入，失敗也不影響 weather_state.json。
- Dashboard：M2 三張 24 小時小圖（10 分鐘平均，十字線與提示框）、姿勢分數加趨勢線、提醒暫停按鈕。
- `watchdog.py`：M2 CO₂ 提醒（`WATCHDOG_CO2_HIGH`，預設 1000 ppm，降到 90% 以下才解除）。只看新鮮資料，並註明 M2 位置未確認。
- 測試：test_pose（分數、距離、護眼、暫停、心跳）、test_watchdog（CO₂）、test_dashboard（新 API）、`tests/wake_synthetic_eval.py`。

## 2026-11-25 — watchdog false recoveries

- `watchdog.environment()` returns `None` when there is no fresh M2 reading; the step keeps the CO₂ reminder state instead of announcing "back below 900 ppm" when M2 merely went stale.
- New `watchdog.delivered(target)`: a command alert only clears when the newest command for that device was actually claimed. Previously a command that expired after COMMAND_TTL triggered "✅ 已恢復" and then a fresh alert on the next command (seen live on 2026-11-25 while IoTtalk bindings were lost).
- Diagnosis note: after the class.iottalk.tw error at 05:00 every DA re-registered, but no `SET_DF_STATUS` arrived on `__Ctl_O__`, so data stops until the devices are re-bound in the project GUI. Restarting DAs does not fix this.

## 2026-11-25 (late) — PCAgent, rebinding after server reset

- Re-bound all 15 devices after the class.iottalk.tw reset (Joins untouched). Bulb page now `cd4e.Bulb`.
- New `pc.py` + DA `pcagent314833008`: the computer as an IoTtalk device (idle/lock, foreground app, CPU/RAM/disk/battery; away/back and distraction alerts during study; battery low; remote lock / screen off; local per-app usage log). Window titles are only matched locally, never stored or sent.
- New DFs PCStatus-I_314833008 / PCControl-O_314833008, DM PCAgent_314833008, Join 19 and Join 20.
- `watchdog`: stale M2 text shows seconds under one minute ("已 0 分鐘" before).

## 2026-11-26 — PCAgent cleanup suggestions

- `pc.rank_idle` / `idle_report`: windowed apps unused for `PC_CLEANUP_IDLE` (1800 s), sorted by private bytes. Idle time counts only from when tracking began, so long-running processes are not reported as "unused for 400 hours".
- `/pc_cleanup`, `/pc_close` (WM_CLOSE only, and only for apps on the current list), Dashboard list with close buttons, RAM ≥ `PC_MEM_HIGH` (85 %) reminder with 1 h cooldown.

## 2026-11-26 — IoTtalk health ping

- `smart_timer.claim_command` answers a `ping` action with a silent `pong` ack for any device (old body moved to `_claim`).
- `watchdog` pings `WATCHDOG_PING_TARGETS` every `WATCHDOG_PING_EVERY` s (600); an unanswered ping triggers the existing stale-command alert. Reason: after the 2026-11-25 server reset only the M2 stream exposed the lost bindings. `__Ctl_O__` was checked first and is not a usable binding signal (empty for a bound device after re-registration).

## 2026-11-26 — PCAgent disk report

- `pc.disk_scan` / `fmt_disk`: Recycle Bin (SHQueryRecycleBinW), Downloads, Temp, pip / npm / Hugging Face caches, old big downloads. Report only; nothing is deleted. `/pc_disk`, Dashboard button, daily reminder when C: >= `PC_DISK_HIGH` (90 %).

## 2026-11-26 — daily summary

- New `summary.py` (focus minutes cut at the next timer command, app usage, posture average, M2 min/max, todos, stale alerts). PCAgent sends it daily at `PC_SUMMARY_AT` (22:00) via IoTtalk; `/daily_summary` and a Dashboard button on demand. Sent day and disk-alert day stored in a `kv` table so restarts do not resend.

## 2026-11-26 — sleep scene turns the screen off

- `scenes.REACTIONS["sleep"]` adds a PCAgent `screen_off` command with `SLEEP_SCREEN_DELAY` (30 s, `off` to disable). PCAgent `screen_off` accepts a delay (0–600 s).

## 2026-11-26 — weekly computer-use chart

- `pc.week_usage()` (7 days, oldest first) rides in the PCAgent `pc_stats` heartbeat; Dashboard draws a single-series bar chart with hover details (`pc_week` in `/api/state`).

## 2026-11-26 — continuous-use break reminder

- `pc.Agent.step` emits `pc_break` after `PC_BREAK_AFTER` s (3000) of continuous input; idle >= `PC_BREAK_RESET` (300 s) or a locked screen resets it; repeats every 600 s; suppressed while a study timer runs.

## 2026-11-26 — network vs IoTtalk server alerts

- `watchdog.probe_iottalk`, `internet`, `classify`: the step raises a `net` alert ("IoTtalk server down, local network fine" vs "this PC is offline") after 2 failed checks, with recovery notice. `/iottalk_status` shows server latency, local network and per-device ping round trips (`ping_rtt`).

## 2026-11-26 — CPU hog notice, safer close

- `pc.cpu_by_app` + `Agent.cpu_hogs`: a program at >= `PC_CPU_HOG` % of one core for `PC_CPU_HOLD` s raises `pc_cpu` (1 h cooldown per program); system processes excluded. `/pc_close` also accepts current CPU hogs.
- Shells, terminals and Claude added to `KEEP`: closing by exe name would close every window of that program, including the terminal running SmartLife.

## 2026-11-26 — daily database backup

- New `dbbackup.py` (SQLite online backup, integrity check, keep 7). PCAgent runs it once a day and alerts only on failure; `/backup_status` via IoTtalk.

## 2026-11-26 — weekly summary

- `summary.collect_week` / `fmt_week` / `week_text`; PCAgent sends it with the Sunday daily summary; `/weekly_summary` and the `weekly` Dashboard action on demand.

## 2026-11-26 — calendar reminders

- New `calendar_ics.py` (minimal iCalendar reader with RRULE/EXDATE via dateutil). PCAgent reminds `CALENDAR_LEAD` s before each timed occurrence, once (`cal_sent` table); `/calendar` agenda. `CALENDAR_ICS` lives in `.env` only. Pinned python-dateutil.

## 2026-11-26 — timer pause/resume, auto-pause when away

- SmartTimer `pause` / `resume` (PAUSED state from the AGENTS.md spec): `timer_jobs.paused_left` column (migrated in `init_db`), paused job parked at `PAUSED_DUE`. `/pause`, `/resume`, Dashboard buttons, rule-based text intents, `/timer` shows paused time.
- Scenes: PCAgent `pc_away` during study -> pause, `pc_back` -> resume (`PC_AUTO_PAUSE`, no speech). `pc.studying()` is false while paused; `Agent` reports back when the absence started during study. Summary focus minutes exclude paused time.

## 2026-11-26 — agenda on the Dashboard and in the daily summary

- `calendar_ics.agenda_items`; PCAgent heartbeat carries `agenda` (None when no calendar is configured); Dashboard agenda list under todos; daily summary adds tomorrow's items.

## 2026-11-26 — /health

- New `health.py` (services via `start_all.snapshot`, supervisor check, `watchdog.status_text`, M2 age, C: usage, `dbbackup.status`, active alerts). PCAgent `health` action, `/health`, Dashboard button.

## 2026-11-26 — pomodoro cycle, quiet hours

- `scenes.pomodoro_start` / `pomodoro_step` driven by SmartTimer `study_done` / `break_done` / new `stopped` events; state in kv. `/pomodoro`, Dashboard intent `pomodoro`.
- `scenes.quiet()` / `QUIET_HOURS` (23-7): scene speech and the Dashboard spoken echo are skipped at night (the Dashboard echo previously always spoke, including during automated tests).

## 2026-11-26 — logon autostart, single supervisor

- `tools/autostart.py` (Startup-folder .vbs, hidden, logs to `logs/autostart.log`; not installed by default).
- `start_all.other_supervisors()` (excludes this process and all ancestors); a second supervisor exits immediately; `stop` uses it.

## 2026-11-26 — distraction time, 05:00 reset, delivered() fix

- PCAgent logs per-category distraction seconds (`pc_distract`, no titles); shown in `/pc_usage` and the daily / weekly summaries.
- class.iottalk.tw reset again at 05:00 (bindings lost); the health ping alerted within ~3 min. Rebound in the GUI (Bulb now `9163.Bulb`).
- `watchdog.delivered()` ignores device `notice` anchor rows (they caused a false "recovered").

## 2026-11-26 — automatic IoTtalk re-binding

- New `iottalk_rebind.py` (classgui HTTP API, binds only our device names, never guesses, skips Bulb / GPS, `--dry-run`). Password from `IOTTALK_PROJECT_PWD` or the git-ignored pass.txt.
- `watchdog.should_rebind`: >= 3 dead command paths (or M2 + 1), not offline, at most every 10 min -> re-bind and report in Discord.

## 2026-11-26 — pomodoro / pause on the pet and Dashboard

- `/api/state.pomodoro`; `desktop_pet.status_line()` shows round, mode, time and pause; pet menu gains pause / resume / 4-round pomodoro.

## 2026-11-26 — daily focus score

- `summary.score()` (focus vs `SUMMARY_FOCUS_GOAL`, distraction, posture; rescaled without posture) with a tip for the weakest part; daily line and weekly average. `collect()` adds `away` (PCAgent away events).

## 2026-11-26 — Dashboard "today" card

- `summary.today_card()` in the PCAgent heartbeat; `/api/state.today`; Dashboard shows score, focus / distraction minutes, away count and the tip.

## 2026-11-26 — log rotation

- `start_all.rotate` / `rotate_all` (LOG_MAX_MB, keep 2; locked files skipped) before each service start and at supervisor start. Dashboard silences werkzeug request logging.

## 2026-11-26 — grouped alerts, alert state across restarts

- `watchdog.messages()` merges >= 3 simultaneous data-path alerts (and recoveries) into one Discord line. Announced alerts persist in kv `watchdog_active` so a restarted bot still sends "recovered".

## 2026-11-26 — command queue round-robin

- `next_command()` now round-robins unacknowledged commands (`timer_commands.last_sent`, migrated in `init_db`), so an offline device no longer blocks every other device's commands until COMMAND_TTL.

## 2026-11-26 — morning briefing

- `summary.morning()`; PCAgent sends it at `PC_MORNING_AT` (08:00, before noon, once per day via kv `morning_day`); `/morning`.

## 2026-11-26 — PC tools

- `pctools.py`: `/pc_clean` (pip / Temp / Recycle Bin, preview unless confirm), `/pc_limit` (daily distraction limit, optional Ctrl+W on the foreground tab), `/pc_focus` (minimize chat / game windows, restore only those), `/pc_downloads` (duplicates by SHA-256 to the Recycle Bin on confirm), `/pc_startup` (read-only).
- Real deletes are Discord slash commands only; Dashboard / voice / LLM intents may preview or touch the `pc_test/` sandbox.

## 2026-11-26 — SmartLife Desktop scope

- Project re-scoped to SmartLife Desktop (AGENTS.md section 0, README.md). Phone GPS, trip log, voice assistant, STT and TTS are retired: services removed from `start_all.SERVICES` (opt-in `SMARTLIFE_GPS=1` / `SMARTLIFE_VOICE=1`), code kept as history; watchdog no longer pings voice.
- `scenes.say()` now sends a Windows toast through IoTtalk (`pc notify`) instead of TTS.
- `desktop.py`: background media control via Windows GlobalSystemMediaTransportControls (Spotify by default), system volume (pycaw), toast, allowlisted launcher, PrintWindow snapshot before closing windows (`closed_snapshots/`).
- `pc.py`: network rate and `/pc_net`; `pctools.py`: read-only `/pc_ls`, `/pc_cd`.
- `/ask` replaces `/voice_text` for text commands; the LLM stays optional.

## 2026-11-26 — FunHub

- New IoTtalk device FunHub_314833008 (FunRequest-O / FunResult-I, Joins 22 and 23) and `funhub.py`: tarot, horoscope (official click108 link plus an own fun card), lucky colour to the Bulb, Pillow memes, study gacha (ticket per finished study timer, 90/10 pity), cat pictures.
- Event `light` accepts `[r, g, b]`.
- Fix: an empty slash-command choice made Discord reject the command sync and crash-looped the bot.

## 2026-11-26 — Dashboard desktop / FunHub cards, daily quiz

- Dashboard: Desktop Controller and FunHub cards (latest FunHub image via `/fun_out/<name>.png`), network rate; GPS map card and Leaflet removed.
- FunHub `/quiz`, `/quiz_answer` (Open Trivia DB, one question and one answer per day).

## 2026-11-26 — demo video

- `tools/record_demo.py` records `docs/SmartLife_Desktop_Demo.mp4` in a separate headless Edge (Playwright, docs venv): only the IoTtalk project page and the local Dashboard are on screen; captions are drawn in the page; the project password is typed under a full-page cover and the run aborts if login fails.

## 2026-11-26 — MarketWatch

- New IoTtalk device MarketWatch_314833008 (MarketRequest-O / MarketEvent-I, Joins 24 and 25) and `market.py`: Binance public price lookup, history chart, per-minute price log, above/below alerts (fire once) and 1 h big-move notices; Dashboard card. No account, no key, no trading.

## 2026-11-26 — stocks, full test, video, report

- MarketWatch stocks via the public Yahoo Finance chart endpoint (default TSMC 2330, .TW/.TWO/US), whole-Binance ranking `/crypto_all`.
- `tools/full_e2e.py` (real IoTtalk end-to-end, delivery flags checked), `tools/make_desktop_report.py` (docx report with screenshots); `tools/record_demo.py` covers MarketWatch, takes card screenshots, blurs folder / startup listings.

## 2026-11-26 — scenes, life analytics, Discord log, Dashboard tabs, composite demo video

- SceneController_314833008 (Joins 26/27, `scene.py`): six life scenes and window workspaces; `life.py` category analytics and read-only Defender status; SmartPet hot/tired states.
- `discord_log.py` records every channel post; Dashboard split into tabs with separate css/js, per-card renderers and ARIA tabs.
- `tools/record_demo.py --bulb x,y,w,h` composites the Dashboard, the real IoTtalk Bulb page region and the Discord log; slash commands trimmed to 99 (Discord limit 100).

## 2026-11-26 — full-screen dashboard, motion, pet subtitles

- Per-tab full-viewport grids, #/tab routing, motion effects (reduced-motion aware); desktop pet subtitle() + typewriter rounded bubble.


## 2026-11-26 — modular dashboard, proportional sizing, full demo video

- Dashboard split into ES modules: `web/static/js/` (`core`, `tabs`, `pet`, `fx`, `main`, `cards/<tab>.js`, one `render(s)` per tab) and `web/static/css/` (`tokens`, `base`, `layout`, `components`, `motion`). The old `dashboard.js` / `dashboard.css` (overrides appended on top of each other) were removed.
- Proportional sizing: everything in rem, root size `clamp(13px, .55vw + 4.5px, 22px)`; grids use fractions. Checked at 1280, 1920, 2560 and 390 wide.
- Motion: boot sequence, background grid with data packets (burst on a sent command or a new IoTtalk event), numbers count to the new value, typewriter bubbles, CPU/RAM conic gauges, timer drain bar, chart lines draw in, bars grow, ripple, cursor light, tab slide direction. All off with reduced motion.
- Fixes: cards shrank SVG charts to 10 px (flex children now never shrink); tile sheen stuck after its animation; pet bubble text could run 12 px past the bubble; watch list crashed after prices went empty and came back; emoji could be cut in half in subtitles.
- `iottalk_rebind.bind_bulb(name)` / `py iottalk_rebind.py --bulb NAME`: binds the Bulb block to one exact Bulb page name (other students' bulbs never picked).
- Installed the official `frontend-design` skill (anthropics/skills) in `.claude/skills/`.
- `tools/record_demo.py`: opens its own IoTtalk Bulb page and binds it for the recording (restores the previous binding after), captures the desktop pet, and covers every Dashboard feature. Deletes only in `pc_test/`, window actions only on two test windows it opens.

## 2026-11-27 — card spacing, web security, narrated demo

- Layout: cards now sit apart with a real gap (fluid, 0.6–1.4 rem), rounded corners, shadow, a signal edge drawn on boot / tab change, hover lift. Overview tiles are separate cards too.
- Security (OWASP practices) in `dashboard.py`:
  - Content-Security-Policy with `script-src 'self'` (no inline script), `frame-ancestors 'none'`, plus nosniff, X-Frame-Options DENY, no-referrer, Permissions-Policy, `Cache-Control: no-store` on `/api/*`. Phone routes keep their own token and skip CSP / Permissions-Policy (they need camera and location).
  - DNS rebinding: only local Host names served (`DASHBOARD_HOSTS` adds more).
  - CSRF: POST with a foreign `Origin` refused; POST must be JSON (no form / text/plain simple requests).
  - Body size limit 1 MB.
  - SQL: every query already uses `?` placeholders; the new test proves an injection string is stored as plain data.
- `web/dashboard.html`: the 79 inline `onclick` handlers became `data-act` (JSON intent) / `data-from` / `data-do` attributes, handled by one delegated listener in `main.js`, so the CSP can block inline script.
- New `tests/test_dashboard_security.py` (headers, Host, Origin, content type, whitelist, SQL injection, path traversal, body size, phone token).
- Demo narration: `tools/narrate.py` makes one clip per caption with the local Qwen3-TTS model (`.venv-qwen`, GPU, offline, built-in "vivian" voice, nobody cloned). `record_demo.py` waits for each clip before the next caption so voice and caption stay in sync, then muxes one AAC track.

## 2026-11-27 — InfoHub (Taiwan weather, rates, news, train / HSR / bus)

- New IoTtalk device InfoHub: DF `InfoResult-I_314833008` (IDF string, df_id 799), `InfoRequest-O_314833008` (ODF string, df_id 800), DM `InfoHub_314833008` (dm_id 322), device `infohub314833008`; Join 28 TimerCommand-I -> InfoRequest-O, Join 29 InfoResult-I -> TimerNotify-O. Created through the same classgui calls the GUI makes (DF/DM page driven in Browser MCP; project objects and joins over HTTP with the project password from pass.txt, never printed).
- `info.py`: weather (CWA county 36 h or township 3-day; Open-Meteo without a key), latest felt earthquake (CWA), exchange rates (open.er-api.com daily mid rates; Bank of Taiwan's CSV is behind an anti-bot challenge, so only linked), news (Google News, CNA RSS), TRA / THSR timetables and bus arrival estimates for all 22 counties (TDX), official booking links. No automated booking: the sites need CAPTCHA, ID and payment and forbid bots.
- CWA JSON has shipped in camelCase and PascalCase: keys are lower-cased before parsing; districts match by prefix (前鎮 -> 前鎮區, 竹北 -> 竹北市).
- Discord `/info kind query` (command 100 of Discord's 100: new features must now go into existing commands). Dashboard tab 資訊 (cards/info.js; reply text escaped, only https links made clickable). Whitelist entry in `assistant.validate`.
- Real E2E through IoTtalk: rate 2.0 s, news 2.5 s, weather 2.6 s, train / book 1.0 s. `tests/test_info.py` covers both CWA formats, TDX train / HSR / bus parsing, missing keys, network failure and the whitelist.

## 2026-11-27 — logic inside IoTtalk: typed IDFs, IDF function, multi-input Join function

- InfoHub DM now has 3 IDFs: `InfoResult-I` (string), `RainProb-I_314833008` (int 0–100, df_id 801), `OutdoorTemp-I_314833008` (float, df_id 802). Values come from CWA for `INFO_HOME` (default 臺北市中正區), one sample a minute.
- Join 30: RainProb-I -> WeatherReceiver `message-o-314833008-v2`, IDF function `rainalert_314833008` (fn 998): >= 60 % sends `RainAlert_314833008: N`, else `RainProb_314833008: N`.
- Join 31: M2 `Temperature_314833008` + `OutdoorTemp-I` -> `message-o-314833008-v2`, join function `tempdiff_314833008` (fn 999): `TempDiff_314833008: M2 - CWA`. Joins 5/6/7 unchanged (checked: IDF function 979, ODF x1).
- WeatherReceiver SA: rainprob / rainalert / tempdiff go to `info.receive_derived` (outdoor_state.json, git-ignored); a RainAlert posts one Discord notice per 3 h via `smart_timer.notify_direct`. Dashboard M2 card shows both values.
- The DM could not be edited while in the project: the InfoHub object was removed and re-added (new object ids), Joins 28/29 recreated with the same names.
- Keys: `info.secret()` reads .env, else `openweatherapi.txt` (CWA), `Client Id.txt` / `Client Secret.txt` (TDX). Those files and `tdcpass.txt`, `eduac.txt` were not git-ignored; added to .gitignore (never committed, checked).
- TDX free tier returns 429 on bursts: retry after 1.5 s and 3 s. Bus stops sorted by soonest arrival.
- Incident 05:00–05:15: after IoTtalk's daily reset the project was left stopped (classgui status "Exec" means stopped) and every binding was gone; 9163.Bulb expired. Rebound all, Bulb is now b9bb.Bulb, turned the project on. `iottalk_rebind.rebind()` now also turns a stopped project on (`Client.ensure_on`) and says so in its Discord text.
- Real data: Join 30 sent `RainProb_314833008: 20`; Join 31 sent `TempDiff_314833008: 5.6` (M2 24.59 - CWA 19.0, confirms argument order). Rain alert path tested offline only (cannot force >= 60 %). Live with keys: township weather, quake, TRA, THSR, bus (臺北 / 臺中 / 高雄).

## 2026-11-27 — IoTtalk live view, Simulation demo, button and dropdown polish

- Dashboard tab IoTtalk (`iottalk_live.py`, `cards/iottalk.js`, `/api/iottalk`): the real project wiring drawn from classgui (devices, bound names, every Join, live joins animated), the colour IoTtalk actually delivers to Bulb Color-O (Monitor of Join 2 / 32, not the Dashboard's target state), and live input -> output of Joins 2, 3, 7, 30, 31, 32, 33. The project password stays server side; polled only while the tab is open.
- Finding: on class.iottalk.tw, Simulation only drives IDFs whose device object is NOT bound (`get_simulator_mode` is_sim false for bound ones; `toggle_execution_mode` 500s for them). Typed values work only for single-value IDFs; 3-value colour uses Step random samples.
- New never-bound device object `SimPanel_314833008` (DM 323: DiscordColor-I + RainProb-I). Join 32 SimPanel colour -> Bulb Color-O (x1/x2/x3 like Join 2); Join 33 SimPanel rain -> WeatherReceiver with the Join 30 IDF function. `iottalk_rebind` skips it (SIM_ONLY).
- Simulation demo (button, `/api/iottalk/sim`, fixed steps): flag file `iottalk_sim.json` -> Simulation on -> restart -> unbound IDFs to Step -> 3 random colours (Join 32) -> rain 80 (Join 33 -> RainAlert -> Discord notice tagged 🧪 simulated) -> restore Continue -> Simulation off -> ensure project on -> flag off. DiscordBridge pauses its 1 s re-send while the flag exists so the real colour does not overwrite the simulated one; it resumes after. Real run: Join 32 sent 84,0,248 / 179,148,233 / 203,19,130; Join 33 sent `RainAlert_314833008: 80`; Join 2 back to 255,255,255 afterwards.
- Bug found by the new test: `iottalk_live.call()` re-logged in on any exception, so the test's simulated failure reached the real server once (push_random_data / toggles on object ids 2 and 3, which are not ours, while Simulation was off; our project checked afterwards: running, Simulation off, SimPanel Continue). Now re-login only on 401 / 403, and the test pins its fake client.
- UI: raised keys with soft shadow, hover lift and signal edge, pressed state; primary keys with glow; rounded inputs with focus ring; custom select arrow; booking links styled as keys with ↗. Pick-or-type lists (`<datalist>`): timer minutes, crypto, stock codes, folders, meme captions, currencies, text commands, stations (TRA list, switches to the 12 THSR stations), districts (from CWA per county, `/api/districts`).

## 2026-11-27 — AutoEngine: proactive rules decided in IoTtalk, multi-step flows

- New IoTtalk device AutoEngine: DF `Context-I_314833008` (803), `FlowResult-I_314833008` (804), `RuleFired-O_314833008` (805), `FlowCommand-O_314833008` (806), all string; DM `AutoEngine_314833008` (324); device `autoengine314833008`. Join 34 Context-I -> RuleFired-O with IDF function `autorules_314833008` (fn 1000); Join 35 TimerCommand-I -> FlowCommand-O; Join 36 FlowResult-I -> TimerNotify-O. The DM page saved only the IDFs (the ODF boxes are on another tab); the full DM was saved with the same classgui call before the object was added to the project.
- `automation.py`: every 15 s a context snapshot (M2, CWA rain / outdoor, time, weekday, SmartTimer mode, PCAgent CPU / RAM / idle / app, optional bus ETA) plus the enabled rules goes out on Context-I. The IoTtalk function (`RULE_FN`, the same source the tests exec) returns the true rule ids. Rules fire on the false -> true edge with a per-rule cooldown; a period that starts inside the cooldown fires when it ends. Confirmed that `import json` works inside class.iottalk.tw functions.
- Flows: fixed step lists in code (say, notify, do with ack wait + one retry, wait, until, event, light save / colour / restore, brightness ramp; any step can have conditions). Runs are stored in SQLite `auto_runs`; one run per flow; stop on request; a run left running by a dead process is marked interrupted, not resumed. Rules and the Dashboard can only pick a flow, never define device actions.
- Bot: events may carry `brightness` (0–1) alone or with a colour (flow fades). `/scene` gains the flow names plus `rules` and `stop` (Discord's 100-command limit). Dashboard: tab 自動化 (`cards/auto.js`, `/api/auto`, `/api/auto/rule` validated by `automation.clean_rule`), flows run through `/api/action` -> bot -> IoTtalk. Watchdog pings AutoEngine; overview lists it; IoTtalk tab shows Join 34 live.
- Real E2E: demo flow 11/11 steps (InfoHub weather, SmartTimer 12 s study, study_done event, Bulb cyan -> 30 % -> restored white; all light events came back through Join 36). Rule added on the Dashboard -> Join 34 verdict true -> flow ran -> Discord notices. `tests/test_automation.py`.

## 2026-11-27 — Dashboard in React + Tailwind CSS, 設定 tab

- `web/app`: Vite 7 + React 19 + Tailwind CSS 4 (exact versions in package.json). `npm run build` writes `web/dist`; dashboard.py serves `dist/index.html` at `/` (no-cache) and `/assets/*`; the previous plain-JS page stays at `/classic`. The build is one external module script, so the CSP (`script-src 'self'`) is unchanged.
- Same 10 tabs, same element ids (tools/record_demo.py selectors keep working). Page layout uses Tailwind utilities; the console's design system (keys, chips, gauges, motion) is kept as component-layer CSS so utilities can override it. Tailwind sorts breakpoints by value: the custom `desk` breakpoint is 75rem, not 1200px, or it sorts before `md` and loses.
- `settings.py`: INFO_HOME, AUTO_TRAIN, AUTO_BUS, QUIET_HOURS, FOCUS_TRACK, BREAK_TRACK in `settings.json` (git-ignored). Saved value > .env > default; each value validated; save is all-or-nothing; unknown keys refused (`/api/settings`, same Host / Origin / JSON guards as every POST). info, automation and scenes read them per use, so no restart is needed. Theme and motion preferences are per browser.
- `tests/test_settings.py`.

## 2026-11-27 — Advanced: Join 37, predictive rules, Discord buttons, project drift check, sentence -> rule

- Join 37: M2 Temperature + Humidity + CO2 -> join function comfort_314833008 (fn 1001) -> WeatherReceiver. Argument order checked against the live value (wrong order would give THI > 50 and score 0).
- AutoEngine context: comfort, CO2 trend (least squares over 30 min), 30-minute forecast, z-score over 6 h. Default rules seeded by version (`.auto_seeded` holds the version).
- Rule notices carry buttons; the bot accepts only `stop:<run>`, `snooze:<rule>:<s>`, `disable:<rule>` and sends the click through IoTtalk. `auto_rules.snooze_until`.
- `iottalk_snapshot.py` + `iottalk/project_baseline.json`: project as code; daily drift check after the 05:00 reset (watchdog), on demand from the Dashboard. Function source fetched with classgui `/get_function_info`.
- `automation.parse_rule`: rule-based sentence parser (times, weekdays, timer mode, metrics with comparison words, idle minutes); unknown clauses are refused, never guessed. Discord / Dashboard text -> `auto_rule` intent -> IoTtalk -> AutoEngine `rule_add`; Dashboard `/api/auto/parse` previews into the form. New `remind` flow speaks the rule's own text.

## 2026-11-28 — Flow editor, habit suggestions, live status as IoTtalk DF aliases

- Custom flows (`auto_flows`, key `c<id>`): built in the new Dashboard tab 流程設計 from the same step kinds as the built-in flows. `automation.clean_flow` validates server side: known step kinds only, values clamped, a `do` step must name a `DO_MENU` entry (11 fixed device actions), `event` must be in `EVENTS`, conditions use the rule validator. `automation.flows()` merges built-in and custom flows; every place that looked up `FLOWS` now uses it. Deleting a flow disables the rules that used it. `/api/auto/flow`; `/api/auto` adds `custom`, `menu`, `habits`. The `auto` intent now accepts digits in the flow key.
- `habits.py`: suggestions from the last 28 days (study sessions >= 5 min starting in the same 30-minute slot on >= 3 days, split weekday / weekend; M2 hours over a threshold on >= 3 days). Each comes with its evidence; adopt goes through `clean_rule`; dismissed keys in `kv`. `/api/auto/habit`.
- AutoEngine sets DF aliases (csmapi `/set_alias`, the same call DAN.set_alias makes) so the IoTtalk GUI shows live status on its blocks: context (CO2, timer mode), rules true / sent, running flows. Sent only on change, in a thread; re-sent after registration. `iottalk_rebind.feature()` strips the status (after "｜") wherever feature names are read from the GUI.
- `iottalk_snapshot`: bound platform devices are compared by model ("b9bb.Bulb" -> "Bulb"); before, every Bulb page reload showed as drift although the docstring said bound names were ignored. Baseline re-saved (Bulb names only).
- Real E2E: custom flow run from the Dashboard and from a rule decided by Join 34 (7/7 steps both times, Bulb restored), aliases read back from the server. `tests/test_habits.py`; test_automation and test_snapshot extended. 29/29 PASS.

## 2026-11-28 — Concerts, ticketing sites, richer timetables, gacha pool view

- InfoHub `concert [keyword] [county]`: Ministry of Culture arts open data (categories 17 / 5 / 1: concert, indie, music; venue, prices, official ticket page) merged with the KKTIX public Atom feed (keyword search; robots.txt allows it). Future shows only, de-duplicated, soonest first; without a keyword KKTIX entries must look like live music and not like merchandise / talks / comedy. tixcraft blocks automated access, so it is a link only. `book` lists six official ticketing sites.
- Timetables: TRA rows add duration (fastest marked), heading, mountain / coast line, stops, adult fare (TDX ODFare, matched by train type and direction), live delay (TrainLiveBoard), bike / wheelchair / dining / nursing flags; THSR rows add duration, stops, standard / business / non-reserved fares and live seat status (AvailableSeatStatusList, only trains leaving soon). Extras fail soft: the timetable still shows if a fare or live call fails.
- InfoHub replies may carry `table` ({title, cols, rows, links, urls, note}); the Dashboard shows it as a table, Discord keeps the text.
- TDX calls are serialised at >= 0.6 s apart with 2 / 5 / 10 s back-off on 429 (the free tier rate-limited the extra calls); responses cached (timetable 1 h, fares 1 day, live 1 min, seats 2 min); station lists cached on disk for 7 days (`tdx_stations_*.json`, git-ignored).
- Dashboard 娛樂: 卡池一覽 (every card by rarity, owned counts, real rates and pity). Tab bar no longer squeezes labels on narrow screens.
- Real E2E through IoTtalk for trains, THSR and concerts. test_info extended; 29/29 PASS.

## 2026-11-28 — Seat availability for the whole day, timetable for any date

- THSR seats from `v2/Rail/THSR/AvailableSeatStatus/Train/OD/{o}/to/{d}/TrainDate/{day}` (every train of the day, standard and business levels O / L / X); the per-station "leaving soon" list is only a fallback for today. THSR publishes levels, not seat counts.
- TRA has no seat data in TDX (seat endpoints return 404); the reply says so instead of guessing. No scraping of the booking sites (CAPTCHA, terms).
- `parse_trip` takes a date (今天 / 明天 / 後天, M/D, YYYY/MM/DD, YYYY-MM-DD; a past M/D means next year); another day starts at 00:00 and shows no live delays. The `info` intent accepts "/". Dashboard transit card: date field.

## 2026-11-29 — Star Rail / Wuthering Waves rules, official videos, pull planner

- Study gacha: `RULES` for Star Rail style (0.6%, soft pity from 74, hard 90) and Wuthering Waves style (0.8%, soft pity from 66 approximate, hard 80), each with its own pity, 50:50 and guarantee; weekly rate-up card. Cards stay original. Old saves migrate their top-level pity into `banners.hsr`. `/gacha` gains a `rules` option; the fun intent accepts `hsr:10` / `wuwa:1`.
- `featured_chance()` gives the exact chance of the rate-up 5★ within N pulls (dynamic programming over pity and guarantee); expected Star Rail rate-up pulls come out at 93.4, matching the published 0.6% / 90 / 50:50 rules with the community soft-pity curve.
- InfoHub `game`: latest videos from the official YouTube channels (public RSS, no key) plus official site links, or the pull planner when numbers are given. Dashboard 娛樂: 星鐵／鳴潮 card.
- `tests/test_commands.py` builds the real command tree and checks Discord's length limits so a too-long description cannot break the bot's command sync.

## 2026-11-29 — Card art, official character videos, Fun tab layout

- `funhub.card_art()` draws an original picture per card (rarity gradient, rays, glow, sparkles, colour emoji via Segoe UI Emoji, stars, name plate), cached under `gacha_art/`. Pull sheets and the Dashboard pool use it; missing cards are greyed, the rate-up card has a gold frame; a 5★ result plays a gold glow (skipped with reduced motion). Game characters and art are deliberately not used.
- `info.banner_videos()` picks official videos announcing characters / versions (title patterns per game, full trailer preferred over excerpts); shown in the planner and tagged in the video list.
- Dashboard `/fun_card?n=` serves only pool cards. Fun tab: fixed top row height and a scrolling tab so the lower cards no longer squeeze 30-32.

## 2026-11-30 — Final report in ACM format with real usage data

- `docs/paper/` holds the report as an ACM acmsmall paper (acmart + xeCJK, built with `latexmk -xelatex`).
- `tools/report_stats.py` builds per-day computer use (by category), distraction time, focus sessions, posture score and posture / presence events from the local SQLite and the bot's Discord log, plus two figures.
- Paper Appendix A: screenshots of the bot's real Discord #iottalk messages for every day 11/24-11/30 (27 figures). The local `discord_log` only keeps the last 500 messages, so older message IDs were listed read-only through the Discord REST API with the bot token (GET channel messages, 2677 messages that week). Each range was opened in a new browser tab and its message elements were copied into a top-level overlay before taking an element screenshot, because viewport screenshots time out when the Chrome window is in the background. Memory and disk messages that list file names were left out.

## 2026-12-01 — PoseMonitor: head direction and demo camera

- `pose.py`: head yaw / pitch from the nose and both ears (`head_pose`). Turned away for 8 s, or looking down 0.35 below the calibrated pitch for 8 s (phone), sends a reminder (`look_away`, `head_down`). A glance back under 2 s does not restart the hold; reminders share the 60 s cooldown and snooze. Ideas from open-source posture / classroom-attention repos on GitHub.
- Demo camera `/posture_start camera:demo` and Dashboard button "示範影片": plays `downloads/people/video/demo_clip.mp4` (CDC public-domain video, built by `tools/pose_demo_clip.py`) through the same IoTtalk path; messages are prefixed `[示範影片]`; the annotated run is recorded to `evidence/pose_tests/demo_annotated.mp4`. Overlay text now has a dark background; nose-ear lines are drawn.
- Real E2E (06:35): Dashboard → IoTtalk → PoseMonitor → IoTtalk → Discord: calibration, head-down, posture warning, away, back, end.
- AutoEngine context gets `pose`, `pose_score` and `distract_10m` (head-down / turned-away reminders in 10 min, counted only after they came back through IoTtalk). New flow `refocus` and default rule (seed 3) "studying and distract_10m >= 2"; flow event steps can wait for `head_down`, `look_away`, `away`, `back`. Real E2E (06:54, clean rerun) with a temporary rule: false before the demo, true at the first Join 34 verdict after the head-down event, refocus 10/10 ok. (The 06:43 run was triggered by an earlier head-down still inside the 10 min window.)
- `tools/pose_demo_video.py` renders `docs/SmartLife_Pose_Demo.mp4` (skeleton left, the run's Discord messages right). Paper: head-direction formulas, demo camera, figure, 3 table rows (21 pages).

## 2026-12-01 — IoTtalk manual features: variant Join, official Remote_control

- Join 38: M2 CO2 joined in variant mode; IDF function `airjump_314833008` (fn 1026) outputs AirJump when the change between samples is at least 15 ppm (real data: 99.9% of steps are at most 6 ppm). WeatherReceiver -> info.receive_derived stores `co2_jump` and posts one Discord notice per 3 h. Monitor verified Input 470.81 -> Type 0.00 -> Function None.
- Virtual remote: IoTtalk's official `Remote_control` model (Knob1 brightness, Knob2 volume, Switch1 light), new DA `remotecontrol314833008` (service `remote`, HTTP push). Join 39 multi-input with join function `remote_314833008` (fn 1025) -> WeatherReceiver -> `remote.py` (brightness as a Bot light event, volume via the Windows mixer, only changed values). Dashboard card 74 (React and /classic), `/api/remote`. Real E2E: brightness 0.6 and back to 1.0.
- `tools/iottalk_admin.py`: classgui calls for joins, functions (draft -> version with `save_a_temp_function`), device objects, binding (d_id is the third candidate field). Baseline updated (35 joins).
- Pose demo button added to the React Dashboard (it was only on /classic).

## 2026-12-01 — Pose snapshots in SQLite, pose demo recording

- `pose.snapshot()` also stores each photo in the new SQLite table `pose_photos` (id, created, source webcam/phone/demo/file, status, metrics, raw JPEG, skeleton JPEG). The Discord reply gets the photo number and still carries both images. Photos are only taken on an explicit command (`/posture_snapshot`, Dashboard "拍照").
- Dashboard: "拍照" button on the pose card (23), latest skeleton photo served from SQLite by `GET /api/pose/photo/<id>/<raw|pose>`, `pose_photo` in `/api/state`.
- Real E2E (23:51): Dashboard → IoTtalk → PoseMonitor (demo clip) → snapshot #1 POSTURE_WARNING → IoTtalk → Discord with both images; row in `pose_photos`; endpoint returns the JPEG.
- `tools/record_demo.py`: pose section (demo clip, snapshot, reminders, away/back) inside the full demo; `record_demo.py pose` records only that part to `docs/SmartLife_Pose_Record.mp4`.
- `record_demo.py pose webcam`: the real person (browser shown, captions are the cues; each step waits for its event to come back through IoTtalk). Recorded 00:00-00:02 (12-02): calibration, posture warning, head-down, snapshot #2 (webcam, Discord + SQLite), look-away, away, back, stop; all events arrived. Output `docs/SmartLife_Pose_Live.mp4` (2:08, not committed: shows the user). Song titles are now blurred during recordings (Desktop Controller line, overview Spotify tile, log lines); the Spotify area of this video was blurred afterwards with ffmpeg.
- Full demo re-recorded (12-02 00:45): `docs/SmartLife_Desktop_Demo.mp4` 14:55, 75 narration clips; the pose card photo is blurred in it (it would show the user). The demo-clip pose part is skipped when `SmartLife_Pose_Live.mp4` exists, and `docs/SmartLife_Full_Demo.mp4` (17:03) = Desktop demo + real-person pose part (local only, not committed).

## 2026-12-08 — Cross-group interface SmartLifeLink

- New public IoTtalk device for other groups (spec `docs/INTERFACE.md`): DM `SmartLifeLink_314833008` (dm_id 341), device `smartlifelink314833008`. IDF `FocusMode-I` (int 0 idle / 1 study / 2 break), `Comfort-I` (int 0-100), `LifeEvent-I` (string STUDY/BREAK/IDLE/AWAY/BACK/POSTURE); ODF `PeerMessage-O` (string -> Discord + Dashboard), `PeerValue-O` (float -> Dashboard + automation key `peer`, rule words 「別組數值」). DF ids 829-833. Simple types on purpose so other groups need no JSON parsing.
- `peerlink.py`: values from `automation.context()`; numbers resent every 10 s for late joiners, events only on change. Incoming text is untrusted: 120 chars, `@` defused, one Discord notice per text per 60 s; non-finite numbers dropped. No control commands accepted.
- Created through the DF Management calls (`tools/iottalk_admin.py link`): `df_type` must be `IDF`/`ODF` (input/output saved every DF as output; the DM was deleted and rebuilt), a new DM needs `dm_id "0"`.
- Self-test Join 40 FocusMode-I -> PeerValue-O and Join 41 LifeEvent-I -> PeerMessage-O. Real E2E (21:14-21:19): idle 0 arrived as PeerValue 0; break and stop arrived as BREAK and IDLE. Our own events coming back are marked loopback (Dashboard only). The first BREAK before the fix below posted one test notice to Discord.
- Fix during the test: three IDFs (main loop) and the ODFs (MQTT thread) rewrote the same JSON file; a read during `os.replace` returned `{}` and dropped keys. The DA now keeps the state in memory behind one lock and only writes the file; other processes only read it.
- `iottalk_rebind.OURS` gains `remotecontrol314833008` (it was missing, so Remote_control stayed unbound after the daily reset) and `smartlifelink314833008`. Supervisor service `link`. Dashboard IoTtalk tab card 75, `GET /api/peer`. Project baseline saved (37 joins, 21 device models). Test `tests/test_peerlink.py` (in CI).

## 2026-12-09 — IoTtalk project pruned to current features

- Removed from `SmartLife_314833008` (cancelled 2026-11-26, never bound): Joins 16 (TimerCommand-I -> VoiceAssistant VoiceControl-O), 17 (VoiceCommand-I -> TimerNotify-O), 18 (GPS Geolocation -> TripLogger Location-O), 21 (PhoneGPS PhoneLocation-I -> TripLogger Location-O) and the blocks GPS, PhoneGPS_314833008, TripLogger_314833008, VoiceAssistant_314833008 (in and out). The DMs and DFs still exist on the server; the code and folders stay as history. The previous project layout is the baseline in git before this commit.
- Project now: 33 Joins, 17 device models (`iottalk/project_baseline.json` saved). Verified after the change: all own devices bound, Dashboard "燈光變藍色" -> IoTtalk -> Bulb 5e76 turned blue, then back to white.
- Slides: IoTtalk GUI reshot (2x, split at a block gap), counts updated to 33 / 17 in both decks.

## 2026-12-09 — Hsinchu cyber weather station (HW10) and Join 42 window advice

- HW10's station (Selenium crawl of CWA Hsinchu 46757 every 10 min, device `HsinchuWS_314833008`, id `hsinchuws314833008`) moved into `hsinchuws314833008\` under the supervisor (service `hsinchu`); the HW10 window copy was stopped so the device runs once. Python 3.13 gains selenium, beautifulsoup4, lxml. `iottalk_rebind.OURS` gains the device.
- Project block `HsinchuWeather_314833008` with HC_Temperature / HC_Humidity / HC_Weather. Join 42: M2 CO2 + those three -> join function `windowadvice_314833008` (fn 1082) -> WeatherReceiver -> `info.receive_derived` ("window"): Discord advice once per change (3 h gap) when CO2 >= 1000 and outside 15-30 C, humidity < 85 %, no rain in the weather text.
- The argument order IoTtalk delivers is CO2, humidity, temperature, weather (not the order passed when configuring): found with a probe join function read on the Monitor (`470.8 | 89.0 | 21.9 | 陰`), the function was rewritten for that order. Unused on the server: `window_314833008` (first order), `probe_args_314833008`.
- Real E2E (19:57): station crawl -> IoTtalk Join 42 -> `Window_314833008: 0` at WeatherReceiver (CO2 470, Hsinchu 89 %). The "1" path is covered offline (`tests/test_window.py`, in CI); M2 CO2 has not reached 1000.
- Project: 34 Joins, 18 device models (baseline saved). Dashboard IoTtalk tab watches Join 42. Slides: station in the architecture, device and Join tables, GUI reshot.

## 2026-12-10 — Hsinchu station in the existing features (Joins 43-45)

- Joins 43-45: HC_Temperature / HC_Humidity / HC_Weather each -> WeatherReceiver message-o with IDF function 979 (the same "<DF name>: <value>" function as M2's Joins 5-7). WeatherReceiver routes `hc_*` to `info.receive_station` -> outdoor_state.json "hsinchu" (30 min freshness). `info._load` / `_save` shared with `receive_derived`.
- Used by: Discord `/weather` (field "新竹測站" + Join 42 window advice), Dashboard M2 card (two lines), automation context `hc_temp`, `hc_hum`, `window` with rule words 新竹溫度 / 新竹濕度.
- Real E2E (00:48): crawl -> IoTtalk Joins 43-45 -> WeatherReceiver 21.3 C, 88 %, 陰; `/api/state` derived.hsinchu filled; Join 42 output 0. `tests/test_window.py` extended (station values, stale data, context, rule parsing).
- Project: 37 Joins, 18 device models (baseline saved). Slides: 37 Joins, GUI reshot.

## 2026-12-11 — Demo video re-recorded

- `tools/record_demo.py`: the pose card snapshot (the user's face) is now hidden instead of blurred; Discord log lines with the C: cleanup list (personal file names) and daily app-usage summary are blurred; the opening card was drawn at 1/4 size for the first 8 s (fixed by opening about:blank first).
- New segments: Hsinchu station (Joins 43-45), window advice (Join 42), virtual remote (Join 39), SmartLifeLink (Joins 40-41).
- Run with `PYTHONIOENCODING=utf-8` when output goes to a file (narrate.py printed "CO₂" and crashed under cp950).
- `docs/SmartLife_Desktop_Demo.mp4` now 15:42. Previous videos kept in `evidence/video_backup_1202/` (not committed).

## 2026-12-11 — Switchable weather station (Joins 46-48)

- Any of CWA's 873 stations by name: Discord `/weather station:屏東` (option on the existing command, still 100 commands), Dashboard M2 card picker, `POST /api/station`. Path: TimerCommand-I -> Join 46 -> StationSelect-O on the station device; result StationResult-I -> Join 47 -> TimerNotify-O -> Discord; station name HC_Station -> Join 48 -> WeatherReceiver.
- Crawler: plain HTTP GET of `/V8/C/W/Observe/MOD/24hr/<ID>.html` (what the station page loads), no Selenium/Chrome. Station list from CWA STMap.json cached a week; `crawler.resolve` (exact name or ID, then partial, manned 467xx stations first).
- New DM `WeatherStation_314833008` (dm 356) and device `weatherstation314833008`: IoTtalk refuses to change `HsinchuWeather_314833008` while another project (HW10) uses it ("save_status 1"). Old block deleted, Joins 42-45 rebuilt on the new block (Join 42 argument order checked: CO2, humidity, temperature, weather).
- Real E2E: 屏東 (C2R17) 27.0 C 66 %, 高雄 (46744) 26.1 C 68 %, unknown name "火星" -> clear message; command ack 1, Discord notified 1.
- Labels no longer say 新竹 (bot field, Dashboard line, Discord window notice); rule words 測站溫度 / 測站濕度 / 戶外溫度 added, 新竹溫度 kept.
- Project: 40 Joins, 19 device models (baseline saved). Slides: counts and station rows updated (GUI screenshot not reshot yet).

## 2026-12-11 — All CWA stations grouped, station comparison, sudden-change alert (Joins 49-50)

- Data now from CWA open data O-A0001-001 + O-A0003-001 (876 stations, county and township included). The CWA website started answering 403 to automated reads; it is no longer fetched.
- The station DA keeps 24 h of every station (`history.db`) and writes `groups.json` (county -> township -> stations) for pickers.
- Dashboard card 16 "戶外氣象站": county -> township -> station selects, set main station, compare up to 3, table (now, today's low/high) and 24 h temperature chart. Discord `/weather`: `station` autocomplete (name, township or county), `compare` option, comparison field.
- Join 50: HC_Compare JSON (main + compared, hourly series) -> WeatherReceiver. Join 49: HC_Temperature in variant mode -> `tempjump_314833008` (|change| >= 2 C per fetch) -> Discord notice, skipped for 20 min after a station change.
- New DM `CWAStation_314833008` (357), device `cwastation314833008`: IoTtalk refuses to change a DM that was ever registered, even after the block is deleted and the device deregistered (`WeatherStation_314833008` 356 now unused).
- Real E2E: 屏東 main + 恆春 / 墾丁 / 高雄 compared through Joins 46 and 50; switching to 玉山 gave Join 49 -24.1 C, correctly ignored as a station change. tests/test_window.py extended (compare JSON, TEMPJUMP_FN, ignore after switch, notice otherwise).
- Project baseline: 42 Joins, 20 device models.

## 2026-12-11 — Proposal deck from the user's edited version; GUI reshot

- `docs/SmartLife_提案簡報.pptx` is now the user's own edited deck (`Downloads\SmartLife_提案簡報3.pptx`) with updates applied in place, not regenerated by make_slides.py: 42 Joins, 18 device models, 8 IoTtalk functions; input "M2＋氣象署 876 測站"; device row cwastation314833008 (Joins 42-50); compute rows Join 42 windowadvice and Join 49 tempjump (variant); demo plan environment line.
- IoTtalk GUI reshot (docs/shots/iottalk_gui_*.png). classgui does not draw the lines of Join 31 and later (also true in the 12/10 shot); the caption says so, full wiring is on the Dashboard IoTtalk tab.
- Two orphan output blocks of the old station DMs (HsinchuWeather, WeatherStation) removed from the project; baseline 42 Joins, 18 device models.

## 2026-12-11 — Gacha admin page (扭蛋後台)

- Dashboard 娛樂 card 35: set 5★ / 4★ / UP rates (pity rules unchanged; reset restores the published rules), queue the exact next results (up to 50), fix the UP 5★, add or take away pulls, add own cards from an uploaded picture (drawn into the same 3–5★ frame: gradient, rays, stars, name plate) and delete them.
- Every change is a FunHub command through IoTtalk (TimerCommand-I -> Join 22 -> FunRequest-O, reply via Join 23); only the picture upload is local: `POST /api/gacha/upload` takes base64 JSON (the Dashboard CSRF guard accepts JSON POSTs only), checks it is an image, downscales to 1024 px, saves `gacha_custom/<sha1>.png` (git-ignored).
- Admin actions are whitelisted for Dashboard intents and refused when they come from the AI text path (`/ask`).
- funhub: `pool()` merges own cards; `rate5`, `roll`, `featured` read the admin overrides; a queued result keeps the pity counters consistent (forced non-UP 5★ sets the guarantee).
- Real E2E: upload -> card added -> +10 pulls -> queue (own 5★, 除錯大師) -> 10-pull gave them first; user's real gacha state backed up before and restored after. `tests/test_gacha_admin.py` (CI).

## 2026-12-11 — AI assistant with voice questions and schedules

- `agent.py`: a question -> LLM with read-only tools (weather, outdoor station + M2, crypto, TW stock, TRA / HSR, PC status, todos) -> answer from that data, listing the tools used and the model. Local Ollama qwen2.5:7b by default, Gemini with `AGENT_PROVIDER=gemini`. Runs in InfoHub (`ask`, own thread), so a question goes TimerCommand-I -> Join 28 -> InfoHub -> Join 29 -> Discord / Dashboard.
- Voice: Dashboard card 65 records only while 🎤 is on; `POST /api/voice` (base64 JSON) -> ffmpeg 16 kHz -> `stt.py` (local faster-whisper, .venv-voice) -> text; temp audio deleted. Permissions-Policy now allows the microphone for the Dashboard itself only.
- Schedules by rules: 「每 N 小時／分鐘…」「每天早上 8 點…」「列出排程」「取消排程 N／全部」; table `agent_jobs`; the InfoHub scheduler thread only queues a new `ask` command when due (min 10 min, max 10 jobs).
- Discord `/info kind:ask`. Admin gacha actions are refused from the AI text path.
- Real E2E with synthetic speech (Windows zh-TW voice -> /api/voice): 3/3 questions answered through IoTtalk (station, BTC, PC); a schedule created by voice, made due, answered as "⏰ 排程 #1", then cancelled by text. `tests/test_agent.py` (CI), `tests/voice_ask_e2e.py` (manual, needs the running system).

## 2026-12-11 — InfoHub no longer goes deaf on a slow command; demo re-recorded with the new features

- Cause: the 抽卡規劃 ("game") answer took 1 min 53 s inside the IoTtalk ODF callback; MQTT stalled and InfoHub missed every command for about 5 min until the watchdog ping reconnected it (seen while recording the demo: weather, rate, news and an AI question all timed out).
- `info.receive_command` now runs every command in its own thread (the AI agent already did). The pulls-needed search uses `bisect` (chance only grows with the number of pulls) instead of a linear scan; same numbers.
- E2E: 抽卡規劃 then 天氣 two seconds later: the weather answer came back in 5.4 s while the plan was still being computed.
- `tools/record_demo.py`: dated output names (`SmartLife_Desktop_Demo_<YYYYMMDD>.mp4`, earlier videos kept); new parts for the outdoor stations (Joins 46-50), the gacha admin (own drawing uploaded into the 5-star frame, forced result, +10 pulls) and the AI assistant (typed question, voice question with Windows speech fed to the browser as a fake microphone, schedule created / made due / cancelled). Gacha data and the station choice are restored at the end.

## 2026-12-11 — Self-healing supervisor: alive-but-deaf DAs are restarted

- `start_all.py`: every 10 s, a command that TimerBridge has sent through IoTtalk for over 40 s and its device never claimed means that DA is alive but deaf (today's InfoHub MQTT stall). That DA is restarted and Discord gets "🩹 … 已自動重啟". Three or more deaf devices at once restart TimerBridge (the sender) instead, and only if IoTtalk itself answers. At most once per service per 5 min.
- `smart_timer.next_command`: commands a device already claimed (processed) are no longer re-sent while it works on them (InfoHub had received the same game command dozens of times).
- Real E2E: FunHub suspended (process alive, hears nothing), `/fun bag` sent from the Dashboard: restarted after 67 s, the same command answered after 82 s (first try with 60 s / 30 s: healed at 112 s but the command had expired at 120 s, so the limits were lowered). `tests/test_heal.py` (CI).

## 2026-12-11 — PowerMeter: PC watts and electricity cost through IoTtalk (Joins 51-54)

- New IoTtalk device `PowerMeter_314833008` (dm 358, `powermeter314833008`, `power.py`). Watts at the wall = (GPU measured by nvidia-smi + CPU estimated from use between 12 W idle and 180 W full for the i7-13700 + 45 W for the rest) / 0.9 PSU efficiency; one sample every 30 s in SQLite (35 days). The CPU and the rest are estimates (Windows has no CPU power reading without a kernel driver); the UI says which part is measured.
- Joins: 51 TimerCommand-I -> PowerRequest-O (status / price / limit), 52 PowerResult-I -> TimerNotify-O, 53 PCPower-I + PowerPrice-I -> join function `powercost_314833008` (cost per hour and load level computed in IoTtalk; the larger input is the watts, so the argument order does not matter), 54 PCPower-I in variant mode -> `powerjump_314833008` (|change| >= 150 W).
- Price: Taipower residential tiered rate (表燈非時間電價 from 2025-10-01, summer Jun-Sep), counting only this PC; can be fixed instead. Today / month kWh and cost, month projection from the rate since measuring began.
- Dashboard 電腦 tab card 24 (watts split GPU / CPU / rest, Join 53 / 54 results, 24 h chart, price and alert limit); Discord `/pc power:` (no new slash command); AI assistant tool `power`; Discord alert after 10 min above the limit (at most every 30 min).
- Real E2E: Dashboard status -> Join 51 -> PowerMeter -> Join 52 reply; Join 53 0.18 NTD/h at 104 W; all-core load for 70 s: Join 53 0.50 NTD/h at 282 W, Join 54 +178 W then -181 W. `py power.py` self-check (tiers, energy integration, both IoTtalk functions, alert timing) in CI.
- `tools/record_demo.py`: the video handed over is always the desktop part joined with the pre-recorded pose clip (`docs/SmartLife_Demo_<YYYYMMDD_HHMM>.mp4`, git-ignored); a PowerMeter part with a real load test was added.

## 2026-12-11 — SQLite WAL, per-program power, idle power saving, weekly power report

- "database is locked" (seen in about ten services' logs during the demo recording): `smartlife.db` (84 MB, about 20 processes) used the default rollback journal, so one process reading held every writer back past the 5 s timeout. It now uses WAL (readers never block the writer; set once by `smart_timer.wal()` from `init_db`) and a 15 s busy timeout. The daily backup already uses the SQLite backup API, which is safe with WAL.
- Per-program power: every 30 s the watts above idle are charged to programs: the CPU part by each program's share of all cores, the GPU part (watts above 25 W idle) by Windows' own per-process GPU engine counters (typeperf, the same numbers as Task Manager). Table `power_apps` (day, app, Wh); top programs on card 24, in the report and in the AI tool.
- Idle power saving: AutoEngine context has `watts` (PowerMeter), so rules judged by IoTtalk Join 34 can use it. New default rule "離開 30 分鐘還在高耗電" (away >= 30 min and >= 150 W; idle desktop is about 100 W) runs flow `power_save`: Discord note with the power report, then screen off (wakes on mouse). Sentence rules understand 耗電／瓦數／用電 and 省電. Custom flows can use 關螢幕 and 用電報告.
- Weekly report: Monday 09:00 PowerMeter queues a `week` command to itself, so it goes TimerCommand-I -> Join 51 -> PowerMeter -> Join 52 -> Discord: last Monday-Sunday kWh per day, cost, change from the week before, top programs. Also on demand: card 24 「上週週報」, `/pc power:上週週報`.
- Real E2E: journal_mode wal after restart (20 services); a temporary rule watts >= 50 W: the context sent to IoTtalk had watts 98, Join 34 returned the rule, the flow ran, rule removed; weekly report through Joins 51 / 52. Tests: test_smart_timer (WAL), test_automation (new seed rule), `py power.py` (per-program split, energy per program, weekly report and its Monday schedule).

## 2026-12-12 — AI chat page, more agent tools, station / PowerMeter rebinding fix

- AI 助理 tab: a chat page like ChatGPT / Claude (layout taken from the user's animal_disease_assistant frontend): conversations on the left (new, rename, delete), example cards, a composer (Enter to send, Shift+Enter for a new line, local voice input), answers typed out on arrival, and under every answer the tools it used, the model, AI seconds and the IoTtalk round trip. While a reply is on its way, the page shows where the command is (queued, TimerCommand-I -> Join 28, InfoHub working, InfoResult-I -> Join 29). Conversations are stored in SQLite (`agent_chats`, `agent_msgs`); `GET/POST /api/chats`, `GET/POST /api/chats/<id>`. The 資訊 tab card 65 opens a new chat.
- Multi-turn: each chat message is still one InfoHub `ask` command; it carries the last 6 turns (400 characters each). Chat replies are flagged `quiet`, so they stay on the Dashboard and are not posted to Discord. A 7B local model answered follow-ups such as "那歐元呢？" from memory with made-up numbers, so a follow-up that called no tool but contains digits is asked again as one standalone question. After that change the answer used the rate tool and gave the same rate the tool returned.
- Agent tools: besides weather, station + M2, crypto, stock, train, PC, power and todos, the agent can now call InfoHub's quake, exchange rate, news, bus, concerts and the gacha planner (14 read-only tools).
- Fix: since the 05:00 IoTtalk reset on 12-12, the outdoor station (`cwastation314833008`) and PowerMeter were unbound for about 18 hours. They were missing from `iottalk_rebind.OURS`, so the outdoor station's values never reached WeatherReceiver and the AI said the station had no data. Both devices are now on the list and were rebound; fresh station data arrived 9 s after the next push. `tests/test_rebind.py` now fails if any `*/SA.py` device is missing from the list.
- Events with no Discord channel are now skipped quietly, instead of being logged as errors.
- Real E2E: chat "日圓現在匯率多少？" used the rate tool (IoTtalk round trip 3.6 s), and the follow-up "那歐元呢？" was answered from the rate tool. "我電腦現在狀況如何？" then "那電費呢？" used the PC tool and then the power tool. Tests: test_agent (history clean-up, tool list), test_rebind, test_info, test_smart_timer, test_dashboard(_security), test_heal.

## 2026-12-13 — AI chat is the first tab; shorter gacha part in the demo; final deck

- Dashboard: 「AI 助理」 is now the first tab, and opening the page without a `#/tab` link always shows it (the last-used tab is no longer restored from localStorage). Links such as `#/pc` still open their tab.
- `tools/record_demo.py`: the dashboard part starts on the AI chat (the page as it opens), then 總覽. The gacha part is one caption: reward ticket, one pull, the card pool. The gacha admin walkthrough (upload, forced result, extra tickets) is no longer recorded.
- `tools/make_slides.py`: final deck `docs/SmartLife_期末簡報_20261213.pptx` (21 slides). New slides for the AI assistant and for power / self-healing. Updated counts (46 Joins, 10 IoTtalk functions, 36 test files), devices, the compute table (Joins 49, 53, 54) and results. New screenshots in `docs/shots/`.
- IoTtalk GUI lines: classgui's connection page has only 30 Join slots (`.map-block`) and draws each Join in the slot with its index, so Joins 31-54 (index 30 and up) exist on the server and carry data but have no line on the page. Checked through the API: all 46 Joins are there; the only feature without a Join is SmartLifeLink `Comfort-I` (for other groups to pull). `record_demo.py` adds slots in its own browser page and calls the GUI's `reload_all_data()`, so the video and the project screenshot show all 46 lines; the IoTtalk part now also scrolls to the lower half. Slide GUI crops redone from the new screenshot. Nothing on the IoTtalk server was changed.
- Final deck: three screenshot slides after 「功能模組」 (life; PC / fun / market / info; automation and IoTtalk tools), 24 slides in total. Screenshots copied from the 19:24 demo run into `docs/shots/feat_*.png`; the settings card (home and commute stations) and the PC usage list (program names) were left out.
- Final deck now 27 slides: two Discord slides (commands and automation; info and reminders) from `docs/paper/figs/dc_*.png`, and a "本人實測" pose slide (frames from `docs/SmartLife_Pose_Live.mp4`, kept in git-ignored `evidence/desktop_shots/pose_live_*.png`). Because the deck now has the user's face, `docs/SmartLife_期末簡報_20261213.pptx` is no longer tracked (file kept on disk, listed in .gitignore).
