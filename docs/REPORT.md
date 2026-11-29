# SmartLife Desktop：基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統

- 課程：物聯網應用設計與實作（國立陽明交通大學）
- 學號：314833008
- IoTtalk Project：SmartLife_314833008（https://class.iottalk.tw）
- 完成日期：2026-11-29

> 本報告只列出實際完成與實測的功能，每項測試都標記為 PASS、FAIL、NOT_RUN 或 BLOCKED。「離線測試」指以程式模擬 IoTtalk 轉送，不等於真實端到端測試，兩者在文中分開標示。

---

## 1. 摘要

本專題以 IoTtalk 為中介，把一台 Windows 電腦、Discord Bot、Web Dashboard、M2 微氣象站與 IoTtalk Bulb 串成一套智慧電腦管理與自動化系統，不另外購買硬體。所有控制命令與裝置事件都經過 IoTtalk Join 轉送；部分運算（降雨提醒、室內外溫差、舒適度、自動化規則判斷）直接在 IoTtalk 的 IDF／Join 函式中執行。

主要功能：

- SmartTimer：讀書、休息、番茄鐘、暫停／繼續、待辦、提醒、喝水、鬧鐘、睡前模式。
- MusicPlayer 與系統音量；Spotify 只用官方歌單連結與 Windows 媒體控制。
- PC Monitor 與 Desktop Controller：CPU、RAM、磁碟、網路、程序監控，專注／休息模式、通知、允許清單開程式、清理（破壞性操作需明確授權）。
- FunHub（娛樂、學習扭蛋：星穹式／鳴潮式保底規則、原創卡面插圖）、MarketWatch（幣安與股市公開行情）、InfoHub（天氣、地震、匯率、新聞、臺鐵／高鐵班次與票價、高鐵剩餘座位、公車、演唱會、星鐵／鳴潮官方影片與抽卡規劃）。
- AutoEngine：規則由 IoTtalk Join 34 判斷，成立時執行多步驟自動化流程；可用一句中文建立規則、在流程編輯器自己組流程，系統也會從使用紀錄提出習慣建議；即時狀態寫在 IoTtalk 畫面的 DF 名稱上。
- Web Dashboard（React＋Tailwind CSS）為主控台，Discord 為第二操作介面。

專案共有 19 個裝置物件、33 條 Join，離線測試 30 個檔案全部 PASS，真實端到端測試 40 項 PASS（2026-11-26），自動化引擎與 11-28、11-29 新增功能另有經 IoTtalk 的真實驗證。

## 2. 專題動機

參考 NTTU 2024 年的 Hikari 專題（https://github.com/kk98033/NTTU-IoT-Project-2024），該專題以 ESP32、Arduino、Node-RED 實作語音助理、燈光、GPS、久坐提醒與鬧鐘。

本專題保留「生活助理」的構想，但改變做法：

- 不另購感測器，改用課程提供的 IoTtalk Cyber Device、既有 M2 與電腦本身。
- 2026-11-26 起範圍調整為以 Windows 電腦為核心：電腦是每天使用最久的裝置，讀書、休息、分心、資源使用都發生在這裡。
- 每個功能都必須讓資料實際流經 IoTtalk，而不是只做一個普通的 Discord Bot。
- 手機 GPS、語音助理、STT／TTS 在範圍調整後取消（程式保留，預設不啟動）。

## 3. 需求分析

| 需求 | 對應功能 |
|---|---|
| 讀書節奏管理 | /study、/break、/pomodoro、/pause、/resume；離開電腦自動暫停 |
| 生活提醒 | /remind、/water、/alarm（台灣時區）、待辦、行事曆、每日／每週總結 |
| 環境資訊 | M2 溫濕度與 CO₂（超過 30 秒未更新即標示過期，註明為遠端量測）；舒適度 |
| 電腦狀態 | CPU、RAM、磁碟、網路、程序、Defender 狀態（只讀） |
| 減少分心 | 分心網站／程式統計與每日上限、專注模式、連續使用休息提醒 |
| 電腦操作 | 音量、Spotify 背景控制、通知、允許清單開程式、清理、下載整理 |
| 安全 | 破壞性操作預設只預覽；只有 Discord 指令加 `confirm:True` 才執行；Dashboard 只能操作測試資料夾 `pc_test/` |
| 生活資訊 | 天氣、地震、匯率、新聞、臺鐵／高鐵／公車時刻、官方訂票連結（不代訂） |
| 主動提醒 | 情境規則（CO₂ 預測、下雨、時間、讀書中…）自動執行流程 |
| 整體檢視 | Web Dashboard、桌面寵物 |

## 4. 相關應用及技術

- IoTtalk：IDF/ODF、IDF 函式、多輸入 Join 函式、Simulation、Monitor；Python DA（DAI.py、DAN.py、SA.py）；classgui HTTP API（自動重新綁定、即時檢視、專案快照）。
- Discord：discord.py 2.7.1 Slash Commands、按鈕（View）、tasks.loop 非阻塞通知。
- SQLite：命令佇列、事件佇列、排程、待辦、M2 歷史、自動化規則與執行紀錄，全部使用參數化 SQL。
- Windows：psutil、Windows 媒體工作階段（GlobalSystemMediaTransportControls）、WinRT 通知。
- 本機音樂：pygame mixer。
- Dashboard：Flask 3.1.3 後端；React 19、Vite 7、Tailwind CSS 4 前端；CSP `script-src 'self'`，只綁定本機。
- 公開資料：中央氣象署開放資料、Open-Meteo、匯率（臺灣銀行、ExchangeRate-API）、新聞 RSS、TDX（臺鐵／高鐵／公車）、幣安公開行情、臺灣證交所與 Yahoo Finance 股價。
- 選配：MediaPipe Pose Landmarker（獨立 `.venv-pose`）。
- Demo 旁白：Qwen3-TTS 在本機 GPU 離線產生（只用於錄影，不是系統功能）。

## 5. 系統架構

```mermaid
architecture
```

設計重點：

1. 單一控制器：燈泡狀態只由 bot 寫入。Discord、Dashboard、自動化流程共用同一個 `assistant.execute`，避免多條 Join 互搶同一個 ODF。
2. 命令與事件分離：
   - 命令寫入 `timer_commands`，TimerBridge IDF `TimerCommand-I` 推送尚未確認的命令，再由各條 Join 送到各裝置 ODF。
   - 各裝置用 `claim_command()` 驗證命令（是否存在、過期、被竄改、已處理），只接受指定給自己的 target。
   - 執行結果由各裝置 IDF 送回 TimerBridge ODF `TimerNotify-O`。只有真的經過 IoTtalk 的事件（received=1）才會通知 Discord。
3. 去重與過期：命令 120 秒過期、事件 300 秒過期；重複送達只處理一次。
4. IoTtalk 端運算：Join 30、31、33、34、37 的判斷寫在 IoTtalk 的 IDF／Join 函式中，本機只負責送資料與執行結果。
5. 維運：class.iottalk.tw 每天 05:00 重置，watchdog 會自動重新綁定並開啟專案；05:20 再把專案設定與 Git 中的基準比對，有差異才通知。

## 6. IoTtalk DF、DM、Join

![IoTtalk 專案 SmartLife_314833008（上半部）：左側 IDF、右側 ODF，中間為 Join](docs/shots/iottalk_project.png)

### 6.1 Device Model 與 Device Name

| Device Model | Device Name | DF |
|---|---|---|
| DiscordBridge_314833008 | discordbridge314833008 | DiscordColor-I、DiscordBrightness-I |
| Bulb（平台） | 每次開頁產生（目前 b9bb.Bulb） | Color-O、Luminance-O |
| M2_314833008 | m2hw7314833008 | CO2、Humidity、Temperature_314833008 |
| WeatherReceiver_314833008_v2 | weatherreceiver314833008_v2 | message-o-314833008-v2 |
| TimerBridge_314833008 | timerbridge314833008 | TimerCommand-I、TimerNotify-O |
| SmartTimer_314833008 | smarttimer314833008 | TimerEvent-I、TimerControl-O |
| MusicPlayer_314833008 | musicplayer314833008 | MusicStatus-I、MusicControl-O |
| PCAgent_314833008 | pcagent314833008 | PCStatus-I、PCControl-O |
| FunHub_314833008 | funhub314833008 | FunResult-I、FunRequest-O |
| MarketWatch_314833008 | marketwatch314833008 | MarketEvent-I、MarketRequest-O |
| SceneController_314833008 | scenecontroller314833008 | SceneResult-I、SceneCommand-O |
| InfoHub_314833008 | infohub314833008 | InfoResult-I、InfoRequest-O、RainProb-I、OutdoorTemp-I |
| AutoEngine_314833008 | autoengine314833008 | Context-I、FlowResult-I、RuleFired-O、FlowCommand-O |
| SimPanel_314833008 | 永不綁定（只給 Simulation 用） | DiscordColor-I、RainProb-I |
| PoseMonitor_314833008（選配） | posemonitor314833008 | Posture-I、PoseControl-O |

另有已取消功能留下的 VoiceAssistant、GPS、PhoneGPS、TripLogger 物件（Join 16–18、21），保留為歷史，預設不啟動。自建 DF 除 RainProb-I（int）、OutdoorTemp-I（float）外，一律為 string、1 個參數，內容是 JSON 或文字。

### 6.2 Join

| Join | IDF → ODF | Function |
|---|---|---|
| 2／3 | DiscordColor-I → Color-O；DiscordBrightness-I → Luminance-O | x1→y1；Join 3 ODF 固定 100（見 11.1） |
| 5／6／7 | M2 CO2／Humidity／Temperature → message-o | IDF 函式加 DF 名稱前綴 |
| 10／11 | TimerEvent-I → TimerNotify-O；TimerCommand-I → TimerControl-O | x1 |
| 12／13 | TimerCommand-I → MusicControl-O；MusicStatus-I → TimerNotify-O | x1 |
| 14／15 | PoseMonitor 命令與事件 | x1 |
| 19／20 | TimerCommand-I → PCControl-O；PCStatus-I → TimerNotify-O | x1 |
| 22／23 | FunHub 命令與結果 | x1 |
| 24／25 | MarketWatch 命令與事件 | x1 |
| 26／27 | SceneController 命令與結果 | x1 |
| 28／29 | InfoHub 命令與結果 | x1 |
| 30 | RainProb-I → message-o | IDF 函式 `rainalert_314833008`：≥60% 輸出 RainAlert |
| 31 | M2 Temperature＋OutdoorTemp-I → message-o | Join 函式 `tempdiff_314833008`：室內外溫差 |
| 32／33 | SimPanel → Bulb Color-O／message-o | Simulation 示範用 |
| 34 | Context-I → RuleFired-O | IDF 函式 `autorules_314833008`：判斷所有自動化規則 |
| 35／36 | TimerCommand-I → FlowCommand-O；FlowResult-I → TimerNotify-O | x1 |
| 37 | M2 Temperature＋Humidity＋CO2 → message-o | Join 函式 `comfort_314833008`：舒適度（THI＋CO₂ 扣分） |

## 7. 各模組設計

| 模組 | 檔案 | 重點 |
|---|---|---|
| 主程式 | bot.py | 註冊各模組，共 100 個 Slash Commands（Discord 上限），新功能併入既有指令 |
| 計時與提醒 | smart_timer.py | 命令／事件佇列、排程、番茄鐘、暫停；用 due 時間戳記持久化，重啟後接續；Discord 按鈕處理 |
| 音樂 | music.py | 本機播放；先回「已送出命令」，播放器實際執行後才回「播放器已執行」 |
| 電腦 | pc.py、pctools.py、desktop.py | 監控、分心統計、清理（預覽／授權）、開程式白名單、關閉前本機截圖 |
| 娛樂與行情 | funhub.py、market.py | 塔羅、星座官方連結、幸運色→Bulb、梗圖、扭蛋（兩種保底規則、50:50、原創插圖）、每日問答；幣安與股市查價、走勢圖、警示 |
| 情境 | scene.py、scenes.py | 讀書／休息／離開等情境，預覽與實際執行分開 |
| 生活資訊 | info.py | 天氣、地震、匯率、新聞、臺鐵／高鐵（票價、誤點、座位、任一天）、公車、演唱會、遊戲官方影片與抽卡規劃；降雨機率與室外溫度送到 IoTtalk 運算 |
| 自動化 | automation.py、habits.py | 情境快照每 15 秒送 Context-I；Join 34 回傳成立的規則；上升邊緣觸發、冷卻、暫停；流程只能用固定的安全步驟；自訂流程；習慣建議 |
| 分析 | automation.py | CO₂ 最小平方法趨勢、30 分鐘預測、6 小時 z-score 異常程度 |
| 意圖解析 | assistant.py | 規則式白名單意圖；一句中文轉規則；LLM 只作選配 `/ask` |
| 設定 | settings.py | 住家地區、安靜時段、專注／休息音樂等；驗證後整批儲存 |
| 維運 | watchdog.py、iottalk_rebind.py、iottalk_snapshot.py | 服務重啟、IoTtalk 自動重新綁定、每日專案設定比對、資料庫備份 |
| Dashboard | dashboard.py、web/app | React＋Tailwind；11 個分頁；白名單 API；只綁定本機 |

### 7.1 AutoEngine（進階自動化）

- 可用條件：CO₂、溫濕度、降雨、室外溫度、時間、星期、讀書模式、CPU、記憶體、閒置時間、前景程式、公車到站、舒適度、CO₂ 趨勢／30 分鐘預測／異常程度。
- 規則全部條件成立才觸發，最多 5 個條件；只在「由不成立變成立」時觸發一次，並有冷卻時間與暫停。
- 流程共 9 種（示範、提醒、離開、早晨、深度工作、通風、下雨、CPU 過熱、ping）。每一步經 IoTtalk 送出並等待裝置回應，失敗重試一次；可設定燈光暫存與還原、漸變、等待事件、條件跳過。
- 一句中文建立規則：例如「如果濕度超過 95 就提醒我開除濕機」，解析後填入表單，使用者確認才儲存；看不懂的子句直接拒絕，不猜。
- Discord 通知附按鈕：停止這次流程、暫停此規則 1 小時、停用此規則。按鈕只接受白名單格式，並經 IoTtalk 送到 AutoEngine。

![AutoEngine 示範流程：11 步每一步經 IoTtalk 送出並等待裝置回應](docs/shots/auto_flow.png)

### 7.2 流程編輯器、習慣建議、IoTtalk 狀態名稱（2026-11-28）

- 流程編輯器：在 Dashboard「流程設計」分頁自己組流程（最多 20 步）：Discord 訊息、Windows 通知、Bulb 顏色與亮度漸變、等待、等到條件成立、等待裝置事件、裝置動作。裝置動作只能從固定清單（11 項，例如開始讀書 25 分鐘、播放音樂、查天氣）挑選，不能輸入任意指令。存好的流程可以手動執行，也可以給規則使用。
- 習慣建議：從近 28 天的讀書紀錄與 M2 資料找出固定時段（例如「平日 20:00 常開始讀書」、「11 點左右室溫常超過 28 °C」），提出規則建議；使用者按「採用」才建立，「忽略」後不再出現。
- IoTtalk 狀態名稱：AutoEngine 用 csmapi `set_alias` 把即時狀態寫在自己 DF 的名稱上（例如「Context-I｜CO₂ 650・讀書中」、「RuleFired-O｜2/5 條成立」），在 IoTtalk 專案畫面就看得到。

![流程設計分頁：流程編輯器、我的流程、習慣建議](docs/shots/flows.png)

### 7.3 InfoHub 擴充：車票、座位、演唱會（2026-11-28）

- 臺鐵：行車時間（標出最快）、車種、往哪裡、山線／海線、停靠站數、全票票價、今天行駛中列車的即時誤點、可攜車／無障礙／餐車／哺集乳室。
- 高鐵：行車時間、停靠站數、標準／商務／自由座票價，以及當天每一班的標準艙、商務艙剩餘座位等級（有位／少量／售完）。高鐵官方只公開等級，不公開剩幾張；臺鐵在 TDX 沒有座位資料，回覆會直接說明。
- 可以查任一天：「臺北 左營 明天 08:00」、「12/05」、「2026-12-05」。
- 演唱會：文化部藝文活動開放資料加上 KKTIX 公開 Atom feed，依時間排序、去重、可篩縣市，點名稱到官方售票頁；另列拓元、KKTIX、年代、寬宏、ibon、OPENTIX 官方網站。系統不代購、不搶票。
- InfoHub 的回覆可帶 `table` 欄位，經 IoTtalk 傳到 Dashboard 顯示成表格；Discord 收到文字版。TDX 免費額度有每秒次數限制，呼叫間隔至少 0.6 秒、遇到 429 退避重試，並快取結果。

![高鐵臺北→左營隔天 08:00 後 8 班：票價與每班剩餘座位等級](docs/shots/info_hsr_seats.png)

![演唱會查詢：文化部開放資料＋KKTIX，附官方售票網站](docs/shots/info_concert.png)

### 7.4 學習扭蛋與星鐵／鳴潮（2026-11-29）

- 完成一次讀書計時得 1 張抽卡券（SmartTimer 事件 → IoTtalk → FunHub）。
- 兩種抽卡規則：星穹式（5★ 0.6%、第 74 抽起機率遞增、90 抽保底）與鳴潮式（5★ 0.8%、第 66 抽起遞增、80 抽保底），各自計算保底，並有 50:50、大保底與每週輪替的 UP 卡。基礎機率與保底依兩款遊戲官方公布的數字；機率開始遞增的抽數是社群統計值，畫面上有註明。
- 18 張卡都是原創內容：程式繪製稀有度漸層、光芒、光暈與彩色 emoji，不使用遊戲角色或美術。卡池一覽顯示已收集的卡與張數，未收集的變灰；出 5★ 時結果圖有金光效果。
- 星鐵／鳴潮資訊（InfoHub `game`）：讀官方 YouTube 頻道公開 RSS 的最新影片，標出角色／版本影片；抽卡規劃輸入目前保底、星瓊或星聲、專票數，以動態規劃精確計算拿到限定角色的機率，以及 50%／75%／90%／100% 各需要幾抽、還差多少。

![十連結果圖格式：18 張原創卡面（5★ 金、4★ 紫、3★ 藍）](docs/shots/gacha_all_cards.png)

![星鐵／鳴潮：鳴潮抽卡規劃（保底 20 抽、3200 星聲、2 張浮金波紋）與官方角色影片連結](docs/shots/fun_games.png)

![卡池一覽：本週 UP、兩種規則的機率與目前保底](docs/shots/fun_pool.png)

## 8. 操作介面

### 8.1 Discord Bot（100 個 Slash Commands）

- 燈光與環境：/light /brightness /on /off /status /weather
- 計時與提醒：/study /break /timer /stop /pause /resume /pomodoro /remind /water /alarm /sleep /todo_*
- 音樂：/music_* /playlist /spotify
- 電腦：/pc /pc_usage /pc_net /pc_disk /pc_clean /pc_close /pc_volume /pc_media /pc_lock /pc_screen_off /pc_guard …
- 娛樂、行情、資訊：/fun 系列、/market 系列、/info（kind 選項）
- 情境與自動化：/scene（含自動化流程、規則清單、停止）
- 系統：/health /iottalk_status /daily_summary /weekly_summary /calendar /backup_status /ask

### 8.2 Web Dashboard

分頁：總覽、生活、電腦、娛樂、行情、資訊、IoTtalk、自動化、流程設計、紀錄、設定。

![Dashboard 總覽：裝置經 IoTtalk 回報時間與 Discord 訊息（Spotify 播放內容已模糊處理）](docs/shots/overview.png)

- IoTtalk 分頁：由 classgui 資料畫出的實際接線圖、Bulb 實際收到的顏色（Monitor）、Join 即時數值、Simulation 示範、專案設定比對。
- 自動化分頁：規則清單（IoTtalk 判斷結果）、一句話建規則、目前情境快照、流程執行步驟。
- 流程設計分頁：流程編輯器、我的流程、習慣建議。
- 娛樂分頁：FunHub、學習扭蛋、星鐵／鳴潮、卡池一覽。
- 設定分頁：下拉選單設定、淺色／深色主題。

## 9. 操作情境

1. 讀書模式：下 /study 或在 Dashboard 按鈕，系統開始計時、燈變藍、播放專注音樂、開啟專注模式；離開電腦自動暫停，回座繼續。
2. 休息：計時到期後 SmartTimer 經 IoTtalk 發出事件，燈改綠色、改播休息曲、Windows 通知。
3. 空氣不好之前先通風：M2 的 CO₂ 趨勢預測 30 分鐘後超過 1000 ppm，Join 34 判斷規則成立，自動執行「通風」流程並在 Discord 附按鈕。
4. 出門前下雨：InfoHub 送出降雨機率，Join 30 判斷 ≥60% 時提醒帶傘；也可設成早上 7–9 點的規則。
5. 睡前：/sleep 關燈、停止計時與音樂、列出待辦、保留明日鬧鐘。
6. 環境資訊：M2 經 IoTtalk 到 WeatherReceiver；Join 37 算出舒適度；資料過期時明確標示，並註明為遠端量測。

## 10. 實作與測試結果

### 10.1 離線單元測試（tests\，2026-11-29）

30 個測試檔全部 PASS（`test_pose` 在 `.venv-pose` 執行；終端機需 UTF-8 輸出，`PYTHONIOENCODING=utf-8`）。

| 範圍 | 測試 | 結果 |
|---|---|---|
| 計時與提醒 | test_smart_timer、test_calendar、test_summary | PASS |
| 音樂 | test_music | PASS |
| 電腦 | test_pc、test_pctools、test_autostart | PASS |
| 娛樂、行情、資訊 | test_funhub、test_market、test_info | PASS |
| 自動化擴充 | test_habits | PASS |
| Discord 指令限制 | test_commands（100 個指令的名稱、說明、選項長度） | PASS |
| 情境與自動化 | test_scene、test_automation、test_assistant | PASS |
| Dashboard | test_dashboard、test_dashboard_security、test_settings | PASS |
| IoTtalk 維運 | test_rebind、test_iottalk_live、test_snapshot、test_watchdog、test_health | PASS |
| 其他 | test_dbbackup、test_discord_log、test_logs、test_pet、test_split_host、test_gps、test_pose | PASS |

### 10.2 真實端到端測試（Discord／Dashboard＋IoTtalk＋實際裝置）

2026-11-26 15:31 全功能端到端測試（`tools/full_e2e.py`）：40 項全部 PASS，每項都有 `received=1`（經過 IoTtalk）證據，詳見 `docs/SmartLife_Desktop_功能測試報告.docx`。

| 模組 | 項目數 | 結果 | 例子 |
|---|---|---|---|
| Bulb | 2 | PASS | 燈變藍、還原白色，約 1 秒 |
| M2 | 1 | PASS | 最新讀值 0 秒前 |
| SmartTimer | 3 | PASS | 休息 1 分鐘、停止計時 |
| MusicPlayer | 1 | PASS | 播放器回報狀態 |
| PC Monitor | 7 | PASS | 電腦狀態、今日使用、網路、磁碟、體檢、Defender |
| Desktop | 8 | PASS | Spotify 狀態、音量、清理預覽、Windows 通知 |
| FunHub | 7 | PASS | 塔羅、梗圖、扭蛋、每日問答 |
| MarketWatch | 6 | PASS | BTC、台積電、走勢圖 |
| SceneController | 4 | PASS | 讀書預覽、休息實際執行 |
| 其他 | 1 | PASS | 生活分類統計 |

2026-11-27 進階功能真實驗證：

| 項目 | 結果 | 證據 |
|---|---|---|
| AutoEngine 往返（Context-I → Join 34 → RuleFired-O） | PASS | Dashboard 顯示「IoTtalk 判斷 N 秒前」、成立規則數 |
| Dashboard 新增規則，由 Join 34 觸發流程 | PASS | 執行紀錄與 Discord 通知 |
| 示範流程 11 步 | PASS | 11/11 步完成，燈光事件經 Join 36 回報；Bulb 變色後還原 |
| Discord 按鈕「停用此規則」 | PASS | 經 Join 35 停用，Dashboard 規則變灰 |
| Join 37 舒適度 | PASS | 輸出 100，確認參數順序（溫度、濕度、CO₂） |
| 一句中文建規則（Dashboard 與 Discord 文字指令） | PASS | 規則經 IoTtalk 新增 |
| 專案設定比對 | PASS | 33 條 Join 與基準相同 |
| Simulation 示範（SimPanel → Join 32／33） | PASS | Bulb 收到 3 個隨機顏色；降雨 80% 觸發帶傘提醒 |
| 讀書自動進入專注模式（`PC_FOCUS_AUTO`） | NOT_RUN | 離線測試 PASS，真實情境未測 |
| 每日 05:00 重置後 Bulb 自動重新綁定 | BLOCKED | 平台 Bulb 網頁需要手動重新整理並綁定 |

2026-11-28、11-29 新增功能真實驗證（Dashboard → IoTtalk → 裝置 → IoTtalk → Dashboard）：

| 項目 | 結果 | 證據 |
|---|---|---|
| 自訂流程手動執行，與由 Join 34 規則觸發 | PASS | 7/7 步完成；測試規則已刪除 |
| DF 狀態名稱（alias） | PASS | 由伺服器讀回，流程執行中與待命會切換 |
| 臺鐵臺北→新竹 | PASS | 8 班，含票價、車種、停靠、設施 |
| 高鐵臺北→左營今天與隔天座位 | PASS | 各 8 班，每班都有標準／商務座位等級 |
| 演唱會查詢 | PASS | 10 筆，含官方售票頁 |
| 星鐵官方影片、鳴潮抽卡規劃 | PASS | 表格與官方角色影片連結經 InfoHub 回傳 |
| 讀書計時得券後鳴潮式單抽 | PASS | 得 1 張券；鳴潮式保底由 80 變 79 |
| Bot 重啟後同步 100 個指令 | PASS | Discord 回傳 100 個指令 |
| 專案設定比對 | PASS | 33 條 Join 與基準相同 |

本報告不提供端到端延遲統計或準確率數據，因為沒有做過系統性量測；表中秒數為單次觀察值。

### 10.3 Demo 錄影

`docs/SmartLife_Desktop_Demo.mp4`：14 分 56 秒、1920×900、75 段中文旁白（2026-11-29 重錄，含流程設計、習慣建議、高鐵座位、演唱會、扭蛋規則與卡池、星鐵／鳴潮）。旁白以 Qwen3-TTS 在本機產生（內建聲音，沒有模仿真人）。錄影只操作測試資料夾 `pc_test/` 與測試視窗，錄完後確認燈泡、待辦、規則都已還原。

## 11. 技術問題及修正方法

1. 亮度縮放：IoTtalk 會依 Min/Max 縮放 Luminance-O，同樣送 0.5 觀察到 0.0、99.0、0.298。Join 3 改用固定回傳 100 的 ODF 函式，DiscordBridge 改送 color×brightness。
2. WeatherReceiver 收不到資料：DeviceTalk 產生的 ODF wrapper 沒有實作。改在 SA.py 直接寫 `message_o_314833008_v2()` 解析並原子寫入 JSON。
3. 每日 05:00 平台重置：綁定遺失、專案被停止（classgui 回 "Exec" 代表停止）。寫了 `iottalk_rebind.py` 自動重新綁定並開啟專案，再加上每日設定比對，Join 函式或參數順序被改時通知。
4. DM 頁面只存 IDF：AutoEngine 的 DM 在網頁上只存到 IDF。改用 classgui `/save_device_model` 帶 dm_id 存完整 DM 後再加入專案。
5. 多輸入 Join 參數順序：Join 37 的三個輸入順序由 join_index 決定，和畫面上的連線順序不同。以 `save_connection_configuration` 明確指定，並用輸出 100 的已知值驗證。
6. 規則在冷卻期間被標成成立，冷卻結束後永遠不再觸發。改為只有真的觸發或已在成立中才保持成立狀態。
7. 流程等待事件時，比步驟更早到達的事件會被漏掉。改用上一個命令步驟開始的時間作為起點。
8. Tailwind 斷點排序：自訂 1200px 斷點和 48rem 混用時排序錯誤，改用 `75rem`。
9. 一句話建規則按「理解」時讀到 React 舊的 state：改讀輸入框的實際值。
10. 多裝置共用一條命令佇列：命令與事件加上 target 和 source，`claim_command()` 只接受指定給自己的命令，並拒絕過期、竄改與重複的命令。
11. TDX 免費額度限流（HTTP 429）：票價、誤點、座位一次多查幾個 API 就被擋。改成全域鎖、呼叫至少間隔 0.6 秒、2／5／10 秒退避重試，並快取時刻表、票價與車站清單。
12. 高鐵座位原本只有「即將出發」的班次有資料：改用 TDX 起訖站全天座位 API，當天每一班都有座位等級。
13. Discord 指令說明超過 100 字會讓 Bot 啟動時整批同步失敗：`/info` 的說明已經 99 字。新增 `test_commands.py`，用真實指令樹檢查所有長度限制。
14. 每日設定比對把 Bulb 的每日新名稱（例如 b9bb.Bulb）當成變更：比對前去掉前綴；AutoEngine 的 DF 名稱多了狀態後，讀取時用 `feature()` 去掉「｜狀態」。

## 12. 系統限制

- Bulb 網頁每次重新整理都會產生新名稱，需要手動重新綁定。
- 多個裝置共用單一 FIFO 命令佇列：某個裝置沒在執行時，送給它的命令最多延誤後面的命令 120 秒。
- M2 是遠端氣象站，資料不能代表使用者房間的空氣品質，也不作健康安全判斷；舒適度與 CO₂ 預測是參考值。
- Discord 斜線指令已到 100 個上限，新功能只能併入既有指令。
- 一句話建規則採規則式解析，說法超出規則就拒絕。
- Spotify 只提供官方連結與 Windows 媒體控制，不使用 Web API、不轉播音訊。
- 破壞性電腦操作只能經 Discord `confirm:True` 執行，Dashboard 只能預覽或操作 `pc_test/`。
- 行情資料僅供參考，不交易、不構成投資建議。
- 高鐵只公開剩餘座位等級，不公開剩幾張；臺鐵沒有公開座位資料。確切張數只在官方訂票系統（需驗證碼），系統不爬取。
- 抽卡規劃中機率開始遞增的抽數是社群統計值；學習扭蛋卡片為原創，與遊戲無關。

## 13. 結論與未來展望

本專題在不另購硬體的條件下，以 IoTtalk 串起 19 個裝置物件、33 條 Join，把 Discord 與 Web Dashboard 兩種輸入和燈泡、電腦、音樂、生活資訊等輸出整合成同一套系統。統一的命令／事件協定處理去重、過期與確認；規則判斷、舒適度、降雨與溫差等運算直接在 IoTtalk 函式中執行；每日自動重新綁定與設定比對讓系統在平台重置後仍能維持運作。

未來可以：

- 讓 Bulb 使用固定 ID，避免每天手動重新綁定。
- 為每個裝置分別建立命令佇列。
- 系統性量測端到端延遲與自動化規則的誤觸發率。
- 跨 IoTtalk 伺服器交換資料（例如與其他組的專案互通）。

## 14. 參考文獻

1. IoTtalk Python DA：https://github.com/IoTtalk/Dummy_Device_IoTtalk_v1_py
2. IoTtalk 操作手冊：https://iottalk.vip/static/iottalk/01/indexNew.html
3. discord.py Application Commands：https://discordpy.readthedocs.io/en/stable/interactions/api.html
4. discord.ext.tasks：https://discordpy.readthedocs.io/en/latest/ext/tasks/
5. Python sqlite3：https://docs.python.org/3/library/sqlite3.html
6. psutil：https://psutil.readthedocs.io/
7. React：https://react.dev/；Tailwind CSS：https://tailwindcss.com/；Vite：https://vite.dev/
8. 中央氣象署開放資料平臺：https://opendata.cwa.gov.tw/；文化部藝文活動開放資料：https://cloud.culture.tw/；KKTIX：https://kktix.com/
9. TDX 運輸資料流通服務：https://tdx.transportdata.tw/；Open-Meteo：https://open-meteo.com/
10. Binance 公開行情 API：https://developers.binance.com/docs/binance-spot-api-docs
11. Spotify Developer Policy：https://developer.spotify.com/policy
12. MediaPipe Pose Landmarker：https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python
13. Qwen3-TTS：https://github.com/QwenLM/Qwen3-TTS
14. 參考專題 Hikari：https://github.com/kk98033/NTTU-IoT-Project-2024
15. 音樂來源：Internet Archive（見 music/LICENSES.md）
16. 崩壞：星穹鐵道官網 https://hsr.hoyoverse.com/ 、鳴潮官網 https://wutheringwaves.kurogames.com/ ；YouTube 頻道 RSS：https://www.youtube.com/feeds/videos.xml
