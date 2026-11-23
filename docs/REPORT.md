# 基於 IoTtalk 的多模態智慧生活、學習與環境管理系統（SmartLife IoT Assistant）

- 課程：物聯網應用設計與實作（國立陽明交通大學）
- 學號：314833008
- IoTtalk Project：SmartLife_314833008（https://class.iottalk.tw）
- 完成日期：2026-11-24

> 本報告只列出實際完成與實測的功能。每項測試都標記為 PASS、FAIL、NOT_RUN 或 BLOCKED。「離線測試」指以程式模擬 IoTtalk 轉送，不等於真實端到端測試；兩者在文中分開標示。

---

## 1. 摘要

本專題以 IoTtalk 為中介，整合 Discord Bot、M2 微氣象站、電腦 Webcam、麥克風、喇叭與手機 GPS，做成一套多模態智慧生活助理，不另外購買硬體。主要功能：

- Discord 與語音控制 IoTtalk 燈泡。
- 查詢 M2 氣象資料，並判斷資料是否過期。
- 專注計時、提醒、喝水、鬧鐘與待辦。
- 本機音樂播放器。
- Webcam 姿態辨識與久坐提醒。
- 手機 GPS 行程紀錄、地理圍欄、Google Maps 連結。
- 中文語音助理（本機 STT 與 TTS）。
- 情境自動化（讀書模式、休息、睡前）與本機 Web Dashboard。

所有控制命令與裝置事件都經過 IoTtalk 的 Join 轉送，共使用 11 種 Device Model、14 條 Join。

## 2. 專題動機

參考 NTTU 2024 年的 Hikari 專題（https://github.com/kk98033/NTTU-IoT-Project-2024）。該專題以 ESP32、Arduino、Node-RED 實作語音助理、燈光、GPS、久坐提醒與鬧鐘。

本專題保留「生活助理」的構想，但改變做法：
- 不另購感測器，改用課程提供的 IoTtalk Cyber Device、既有 M2，以及電腦與手機的內建周邊。
- 遠端操作改用 Discord。
- 每個功能都必須讓資料實際流經 IoTtalk，而不是只做一個普通的 Discord Bot。

## 3. 需求分析

| 需求 | 對應功能 |
|---|---|
| 遠端與語音控制照明 | /light、/brightness、/on、/off，語音「燈光變藍」 |
| 掌握環境資訊並避免誤判 | /weather，超過 30 秒未更新即標示過期，並註明 M2 是遠端量測、不是使用者房間 |
| 讀書節奏管理 | /study、/break、/timer、/stop、/study_mode |
| 生活提醒 | /remind、/water、/alarm（台灣時區）、待辦 CRUD |
| 專注音樂 | MusicPlayer（播放、暫停、上下首、音量），Spotify 只提供官方連結 |
| 健康 | Webcam 離席、回座、姿勢、久坐提醒 |
| 出門與回家 | 手機 GPS 行程、距離、地理圍欄 |
| 免動手操作 | 中文語音助理（F8 或 /voice_listen） |
| 整體檢視 | Web Dashboard |
| 隱私 | 影像與語音只在本機處理；定位只以 ephemeral 回覆；攝影機與 GPS 需明確啟停 |

## 4. 相關應用及技術

- IoTtalk：IDF/ODF、Join Function、Python DA（DAI.py、DAN.py、SA.py，MQTT 模式）。
- Discord：discord.py 2.7.1 的 Slash Commands；用 tasks.loop 做非阻塞事件通知。
- SQLite：命令佇列、事件佇列、排程、待辦、行程。全部使用參數化 SQL。
- 本機音樂：pygame 2.6.1 mixer。
- 姿態辨識：MediaPipe Pose Landmarker lite 1.2.3、OpenCV 5.1，在本機 CPU 推論。
- 語音：faster-whisper small（STT，本機 CPU int8）；Windows OneCore 中文系統語音 Yating、Zhiwei（TTS，透過 WinRT 離線合成）。
- 地圖：Leaflet 1.9.4、OpenStreetMap 圖磚、Google Maps URLs（不需要 API key）。
- Dashboard：Flask 3.1.3。

## 5. 系統架構

```mermaid
flowchart LR
  subgraph Inputs
    D[Discord Slash Commands]
    V[麥克風 / F8 語音]
    W[Web Dashboard]
    M2[M2 氣象站 MQTT]
    CAM[Webcam]
    PH[手機 GPS 頁面]
  end
  subgraph Bot["bot.py（唯一控制器）"]
    A[assistant 意圖解析]
    S[scenes 情境規則]
    Q[(smartlife.db\n命令／事件佇列)]
  end
  subgraph IoTtalk["IoTtalk SmartLife_314833008"]
    J((Joins))
  end
  D --> Bot
  W -->|ui_requests| Bot
  V --> VA[VoiceAssistant DA] -->|VoiceCommand-I| J
  Bot --> Q -->|TimerCommand-I| TB[TimerBridge DA] --> J
  J -->|TimerControl-O| ST[SmartTimer DA]
  J -->|MusicControl-O| MP[MusicPlayer DA → 喇叭]
  J -->|PoseControl-O| PM[PoseMonitor DA ← Webcam]
  J -->|VoiceControl-O| VA2[VoiceAssistant DA → TTS 喇叭]
  ST & MP & PM -->|*-I 事件| J -->|TimerNotify-O| TB --> Q --> Bot --> D
  Bot -->|bulb_state.json| DB[DiscordBridge DA] -->|Color-I / Brightness-I| J -->|Color-O / Luminance-O| BULB[IoTtalk Bulb]
  M2 --> M2DA[M2 DA] -->|CO2/Humidity/Temperature| J -->|message-o| WR[WeatherReceiver DA] --> Bot
  PH -->|Geolocation| J -->|Location-O| TL[TripLogger DA] --> Q
```

設計重點：

1. 單一控制器：燈泡狀態只由 bot 寫入。Discord、語音、Dashboard 共用同一個 `assistant.execute`，避免多條 Join 互搶同一個 ODF。
2. 命令與事件分離：
   - 命令寫入 `timer_commands`。TimerBridge IDF 會持續推送尚未確認的命令。
   - 各裝置 ODF 用 `claim_command()` 驗證命令（是否存在、是否過期、是否被竄改、是否已處理），只接受指定給自己的 target。
   - 執行結果寫入 `timer_events`，由各裝置的 IDF 送回 TimerBridge ODF。只有 received=1（真的經過 IoTtalk）的事件才會通知 Discord。
3. 去重與過期：
   - 命令 120 秒過期、事件 300 秒過期。
   - 同一個命令或事件即使被重複送達，也只處理一次。
   - 超過 120 秒的過期事件不會觸發燈光或情境。
4. 第二個 Python 環境：MediaPipe 放在 `.venv-pose`，語音放在 `.venv-voice`，不破壞原本 DA 的執行環境。

## 6. IoTtalk DF、DM、Join

### 6.1 Device Model 與 Device Name

| Device Model | Device Name | DF |
|---|---|---|
| DiscordBridge_314833008 | discordbridge314833008 | DiscordColor-I、DiscordBrightness-I |
| Bulb（平台） | 每次開頁產生（例如 1cfa.Bulb） | Color-O、Luminance-O |
| M2_314833008 | m2hw7314833008 | CO2、Humidity、Temperature_314833008 |
| WeatherReceiver_314833008_v2 | weatherreceiver314833008_v2 | message-o-314833008-v2 |
| TimerBridge_314833008 | timerbridge314833008 | TimerCommand-I、TimerNotify-O |
| SmartTimer_314833008 | smarttimer314833008 | TimerEvent-I、TimerControl-O |
| MusicPlayer_314833008 | musicplayer314833008 | MusicStatus-I、MusicControl-O |
| PoseMonitor_314833008 | posemonitor314833008 | Posture-I、PoseControl-O |
| GPS（平台） | 手機開頁產生（例如 cf6b.GPS） | Geolocation |
| TripLogger_314833008 | triplogger314833008 | Location-O |
| VoiceAssistant_314833008 | voiceassistant314833008 | VoiceCommand-I、VoiceControl-O |

除平台內建 DF 外，自建 DF 一律為 string、1 個參數，內容是 JSON 或文字。

### 6.2 Join

| Join | IDF → ODF | Function |
|---|---|---|
| 2 | DiscordColor-I → Color-O | x1→y1（RGB） |
| 3 | DiscordBrightness-I → Luminance-O | ODF：lum_full_314833008（return 100），見 11.4 |
| 5／6／7 | CO2／Humidity／Temperature → message-o-314833008-v2 | IDF 函式加上 DF 名稱前綴；sample |
| 10 | TimerEvent-I → TimerNotify-O | x1 |
| 11 | TimerCommand-I → TimerControl-O | x1 |
| 12 | TimerCommand-I → MusicControl-O | x1 |
| 13 | MusicStatus-I → TimerNotify-O | x1 |
| 14 | TimerCommand-I → PoseControl-O | x1 |
| 15 | Posture-I → TimerNotify-O | x1 |
| 16 | TimerCommand-I → VoiceControl-O | x1 |
| 17 | VoiceCommand-I → TimerNotify-O | x1 |
| 18 | Geolocation → Location-O | ODF：latlng_314833008（輸出 "lat,lng" 字串） |

## 7. 各模組設計

| 模組 | 檔案 | 重點 |
|---|---|---|
| 主程式 | bot.py | 原本的 7 個指令，並註冊各模組，共 47 個 Slash Commands |
| 計時與提醒 | smart_timer.py | 命令／事件佇列、排程（focus/water/alarm/reminder）、待辦 CRUD；用 due 時間戳記持久化，重啟後可接續 |
| 音樂 | music.py | 曲目目錄 `music\`、依檔名播放、曲終自動下一首；Discord 先回「已送出命令」，播放器實際執行後才回「播放器已執行」 |
| 姿態 | pose.py | MediaPipe 關鍵點判斷 AWAY、UNKNOWN（visibility<0.5）、POSTURE_WARNING（肩傾斜>0.18，或頭高低於校準值的 70%）、PRESENT；去抖動（離席 5 秒）；姿勢提醒冷卻 60 秒；久坐門檻可設定；/posture_snapshot 拍原圖與骨架圖 |
| GPS | gps.py | 過濾 0,0 與超出範圍的座標、超過 50 m/s 的跳點、小於 5 m 的抖動；Haversine 距離；地理圍欄 1.2 倍遲滯；Leaflet 地圖、Google Maps 連結 |
| 語音 | speech.py、voice.py、assistant.py | STT 與 TTS 都在本機；規則式白名單意圖，不執行任意程式；Spotify 語音請求一律拒絕 |
| 情境 | scenes.py | 依事件的 kind 觸發（study_done、break_done、sleep、sedentary、posture_warning、fence_enter） |
| Dashboard | dashboard.py、web/dashboard.html | 只綁定 127.0.0.1；白名單意圖寫入 ui_requests，由 bot 執行 |

## 8. Discord Bot 指令（47 個）

- 系統與燈光：/ping /light /brightness /on /off /status
- 環境：/weather
- 計時與提醒：/study /break /timer /stop /remind /water /alarm /sleep /study_mode
- 待辦：/todo_add /todo_list /todo_done /todo_delete
- 音樂：/music_play /music_pause /music_resume /music_stop /music_next /music_previous /music_volume /music_status /playlist /spotify
- 姿態：/posture_start /posture_stop /posture /posture_snapshot /sedentary
- GPS：/location /trip_start /trip_stop /trip_status /trip_history /geofence_set /geofence_clear /trip_delete
- 語音：/voice_listen /voice_text /voice_say /voice_persona

## 9. 操作情境

1. 讀書模式：下 /study_mode 或說「開始讀書二十五分鐘」，系統會開始計時、燈變藍、播放專注音樂、啟動姿態監測，並以語音告知。
2. 休息：專注計時到期後，SmartTimer 發出事件，系統把燈改成綠色、改播休息曲，並以語音提醒。
3. 久坐：PoseMonitor 判斷連續在座超過門檻，在 Discord 通知並以 TTS 提醒。
4. 回家：手機 GPS 進入地理圍欄，在 Discord 通知並以 TTS 說「歡迎回家」。
5. 睡前：下 /sleep 或說「晚安」，系統會關燈、停止計時與喝水提醒、停止音樂、停止姿態監測並釋放攝影機、列出待辦，並以語音說晚安。
6. 環境資訊：M2 資料經 IoTtalk 送到 WeatherReceiver，可在 Discord、語音或 Dashboard 查詢。資料過期時明確標示，也一律註明這是遠端量測。

## 10. 實作與測試結果

### 10.1 離線單元測試（tests\）

| 測試 | 內容 | 結果 |
|---|---|---|
| test_smart_timer | 命令去重、竄改拒絕、到期事件、喝水重複、睡前、事件過期、台灣時區鬧鐘、待辦 CRUD 與擁有者隔離 | PASS |
| test_music | 實際用 pygame 播放、暫停、繼續、音量、上下首、停止、錯誤編號；計時命令不會被音樂裝置誤收 | PASS |
| test_pose | 規則、狀態機（校準、離席、回座、姿勢、久坐只提醒一次）、MediaPipe 處理影片檔、快照、攝影機開啟失敗 | PASS |
| test_gps | 解析、過濾、Haversine、行程、地理圍欄進出、Google Maps 路線、刪除 | PASS |
| test_assistant | 23 種中文說法的意圖與參數、中文數字、M2 過期 | PASS |
| test_dashboard | 白名單、數值範圍、400 拒絕、state API、讀書模式命令順序、情境反應、過期事件 | PASS |

### 10.2 真實端到端測試（Discord + IoTtalk + 實際裝置，2026-11-23～24）

| 項目 | 結果 | 證據 |
|---|---|---|
| /light red、/brightness 50、/off、/on | PASS | Bulb 網頁依序為紅、暗紅、rgb(0,0,0)、rgb(252,0,0) |
| /status、/ping | PASS | Discord 回覆 |
| /weather | PASS | 3/3 有效，例如 25.94 °C、61.71 %、459 ppm；M2 斷流期間正確顯示「資料已過期」 |
| /study 15 秒 | PASS | 開始與到期通知都送達；bulb_state 由藍變綠 |
| /break /timer /stop /remind /water /alarm /sleep、待辦 4 項指令 | PASS | Discord 訊息；鬧鐘在 23:31:00 觸發 |
| 音樂 8 個指令、自動下一首、/playlist、/spotify | PASS | MusicPlayer 紀錄 |
| 姿態：校準、姿勢提醒、久坐提醒（30 秒）、離席、回座、停止並釋放攝影機 | PASS | 使用者在鏡頭前實測，Discord 有紀錄 |
| /posture_snapshot | PASS | 使用者觸發，Discord 附上原圖與骨架圖 |
| 手機 GPS → IoTtalk → TripLogger | PASS | TripLogger 每秒收到資料，最後定位 0.2 秒前 |
| 語音：/voice_text 播放蕭邦、查溫度、Spotify 拒絕 | PASS | Discord 與 MusicPlayer 紀錄 |
| 語音：TTS 播報 | PASS | speak 命令全部 acknowledged |
| 語音：/voice_listen（無人說話） | PASS | 整條路徑走完，回覆「沒有聽到聲音」 |
| 情境：/study_mode → 到期 → 綠燈＋休息曲＋TTS | PASS | bot log 有 [Scene] study_done |
| 情境：/sleep → 關燈、音樂停止、攝影機釋放、TTS 晚安 | PASS | Bulb 網頁 rgb(0,0,0)、[Scene] sleep、攝影機可被其他程式重新開啟 |
| Dashboard 按鈕（停止姿態、停止音樂） | PASS | Discord 出現「🖥️ Dashboard：…」並收到裝置回報 |
| 真人說話的語音辨識率、F8 熱鍵、角色切換 | NOT_RUN | |
| 行程距離實走、地理圍欄進出、回家 TTS | NOT_RUN | 程式已通過離線測試 |
| Discord 斷線重連後通知 loop 不重複 | NOT_RUN | 程式以 is_running() 防護 |

除了 10.3 的合成資料評估之外，本報告不提供真人辨識準確率或端到端延遲數據，因為沒有做過這類量測。

### 10.3 合成資料評估（非真人）

| 評估 | 方法 | 結果 |
|---|---|---|
| 語音意圖（Windows 3 種系統聲線 × 21 句，各分乾淨與 SNR 10 dB 噪音） | TTS → faster-whisper → 意圖解析 | 改善前 71–86%；加入詞彙提示與同音字校正後 95–100%（校正表針對同一組句子，可能過擬合） |
| Qwen3-TTS 清晰度（3 角色 × 6 句） | Qwen 語音 → STT → 意圖 | 意圖 18/18 正確；數字參數有誤（例：「二十五」辨識成「一十五」）；每句合成 1.4–6.5 秒（RTX 4090） |
| 姿態（公有領域正面照片組成的影片） | 真實 MediaPipe 管線 | 校準、久坐、離席、回座、姿勢提醒全部觸發；背後拍攝或側面照片判定為 AWAY 或 UNKNOWN |
| 手機 GPS（PhoneGPS 固定 ID） | API → PhoneGPS → IoTtalk → TripLogger | 約 1 秒送達 |
| 容器 | docker build + 容器內測試 | 4 個核心測試 PASS；image 206 MB |


## 11. 技術問題及修正方法

1. M2 Wrapper 名稱不一致：新 Project 的 DF 名稱與 HW7 不同。只修改 SA.py 的 wrapper，對應到 safuncs 實際存在的函式名稱，不全域取代。
2. WeatherReceiver 收不到資料：DeviceTalk 產生的 safuncs ODF wrapper 沒有實作。改在 SA.py 直接寫 `message_o_314833008_v2()`，負責解析、驗證並原子寫入 JSON。
3. DA Generator 下載被拆成「只有 IDF」與「只有 ODF」兩份，UUID 也不同。把兩份合併成同一個 DA，各裝置只保留一個 UUID。
4. 燈泡與 M2 停擺：裝置連續執行兩天後，Project 中 DiscordBridge、M2、Bulb 變成未綁定。重新綁定後恢復。另外，平台 Bulb 與 GPS 網頁每次重新整理都會產生新名稱，需要重新綁定。
5. 亮度縮放：IoTtalk 會依 Min/Max 對 Luminance-O 做縮放，同樣送出 0.5，三次觀察到 0.0、99.0、0.298；Color-O 則原值直通。Bulb 網頁的公式是 `rgb*lum/100`。修正方式：
   - Join 3 改用 `lum_full_314833008`，固定回傳 100。
   - DiscordBridge 改為送出 color×brightness。
   - bulb_state.json 的格式不變。
6. GPS 數值：為避免同樣的縮放問題，Join 18 用 ODF 函式把座標轉成 "lat,lng" 字串，再送到 string ODF。
7. 多裝置共用一條命令佇列：命令與事件加上 target 和 source 欄位，`claim_command()` 只接受指定給自己的命令，同時拒絕過期、竄改與重複的命令。
8. 音樂來源與授權：Wikimedia Commons 對校園 IP 回應 429（請求過多被擋），改用 Internet Archive 的公有領域錄音（Public Domain Mark 1.0 或 CC0），授權記錄在 `music\LICENSES.md`。不從 YouTube 下載。
9. 姿態側面誤判：側面坐姿時兩肩在畫面上幾乎重疊，傾斜比值被算成 143 而誤判為姿勢異常。修正：肩寬小於畫面寬度的 6% 時判定為 UNKNOWN。
10. GUI 操作失誤：只有單一 DF 的 DM 在 Model 選單每點一次就會加入一個物件，因此多出 2 個 TripLogger 物件。刪除前確認它們未綁定、也沒有 Join，再刪除。

## 12. 系統限制

- Bulb 網頁每次重新整理都需要重新綁定。手機 GPS 已改用固定 ID 的 PhoneGPS 裝置，不必重新綁定；手機需要透過 Tailscale HTTPS 連線。
- 計時、音樂、姿態、語音共用單一 FIFO 命令佇列：某個裝置沒有執行時，送給它的命令最多會延誤後面的命令 120 秒。
- M2 是遠端氣象站，資料不能代表使用者房間的空氣品質，也不能作為健康安全判斷。
- 平台 GPS 頁面沒有提供精度與時間戳；手機鎖定螢幕後不保證能持續定位。
- 單一 Webcam 的姿態判斷是估計值；信心不足時輸出 UNKNOWN，不作醫療判斷。
- Spotify 只提供官方歌單連結。依 Spotify Developer Policy 不做語音控制，也不轉播音訊。
- 語音意圖採規則式，說法超出規則就無法理解；STT 在噪音環境下的辨識率尚未評估。
- 專案目前不是 Git repository，備份放在 `backup\`。

## 13. 結論與未來展望

本專題在不另購硬體的條件下，以 IoTtalk 串起 11 種 Device Model、14 條 Join，把 Discord、語音、網頁三種輸入與燈泡、音樂、攝影機、手機定位、喇叭等輸出整合成同一套生活助理，並以統一的命令／事件協定處理去重、過期與確認。

未來可以：
- 加入喚醒詞（openWakeWord）與 LLM 結構化工具呼叫，但仍只允許白名單動作。
- 讓 Bulb 與 GPS 使用固定 ID，避免重新綁定。
- 為每個裝置分別建立命令佇列。
- 系統性量測 STT 辨識率與端到端延遲。
- 姿態監測偵測到離席時自動暫停專注計時。

## 14. 參考文獻

1. IoTtalk Python DA：https://github.com/IoTtalk/Dummy_Device_IoTtalk_v1_py
2. IoTtalk 操作手冊：https://iottalk.vip/static/iottalk/01/indexNew.html
3. discord.py Application Commands：https://discordpy.readthedocs.io/en/stable/interactions/api.html
4. discord.ext.tasks：https://discordpy.readthedocs.io/en/latest/ext/tasks/
5. Python sqlite3：https://docs.python.org/3/library/sqlite3.html
6. MediaPipe Pose Landmarker：https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python
7. MDN Geolocation watchPosition：https://developer.mozilla.org/en-US/docs/Web/API/Geolocation/watchPosition
8. faster-whisper：https://github.com/SYSTRAN/faster-whisper
9. Spotify Developer Policy：https://developer.spotify.com/policy
10. Google Maps URLs：https://developers.google.com/maps/documentation/urls/get-started
11. Leaflet：https://leafletjs.com/；OpenStreetMap：https://www.openstreetmap.org/copyright
12. 參考專題 Hikari：https://github.com/kk98033/NTTU-IoT-Project-2024
13. 音樂來源：Internet Archive（見 music/LICENSES.md）
