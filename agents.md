# AGENTS.md — SmartLife IoT Assistant

最後更新：2026-11-26（範圍調整為 SmartLife Desktop，見第 0 節）

## 0. 2026-11-26 範圍調整：SmartLife Desktop（優先於下方舊規劃）

正式名稱改為 **SmartLife Desktop：基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統**。本節與下方舊內容衝突時，以本節為準；舊內容保留作為歷史紀錄。

### 0.1 強制需求

1. 所有使用與操作情境以 Windows 電腦為核心。
2. **已取消**（不再開發，程式與資料夾保留為歷史，預設不啟動）：手機 GPS、手機定位網頁、行程紀錄、Geofence、STT、TTS、麥克風、語音助理、喚醒詞、多角色語音。重新啟用需設定 `SMARTLIFE_GPS=1`／`SMARTLIFE_VOICE=1`，僅供回顧。
   - 例外（2026-12-11 使用者要求）：控制台「AI 助理」的**語音提問**。只在按下按鈕時錄音，本機 faster-whisper 轉文字（`stt.py`，不用雲端 STT），音檔立刻刪除；沒有喚醒詞、沒有常駐麥克風、沒有 TTS。
3. 不使用任何 TTS／STT 雲端 API。LLM 只作為選配的文字指令解析（`/ask`），不得成為主要功能依賴；規則解析優先。
4. 保留 IoTtalk、Discord Bot、Bulb、M2、DiscordBridge、WeatherReceiver 與所有已成功的 Join，不得重建或破壞。
5. SmartTimer、待辦、提醒、鬧鐘維持優先。
6. MusicPlayer：Windows 本機音樂播放與音量管理；Spotify 使用官方歌單連結，背景播放控制只透過 Windows 媒體工作階段（GlobalSystemMediaTransportControls，與系統音量面板相同的 OS 介面），不使用 Spotify Web API、不模擬按鍵、不轉錄或轉播音訊。
7. PC Monitor：psutil 監控 CPU、RAM、磁碟、網路、程序。
8. Desktop Controller：專注模式、休息模式、Windows 通知、音量管理、允許清單內的程式啟動。**關閉程式、刪除、清空、關機等破壞性操作必須明確授權**：預設只預覽；真正執行只能由 Discord 斜線指令加 `confirm:True`，Dashboard／LLM 只能預覽或操作測試沙盒 `pc_test/`。關閉視窗前先在本機 `closed_snapshots/` 存截圖（不上傳）。
9. Webcam 姿態監測保留為選配電腦功能；禁止錄音，禁止未經授權上傳影像。
10. Web Dashboard 是電腦端主要管理中心，Discord 是第二操作介面。
11. 所有新功能都要有實際 IoTtalk IDF、ODF、Join 與端到端驗收，不可只用本機函式模擬接線。
12. 使用 Browser MCP 完成 IoTtalk GUI 操作與驗證；每次操作都要確認結果。
13. 保留 Python 3.13 環境；新增套件先確認相容性。不得重複執行同一 UUID 的 DA。
14. 測試時只操作自己建立或複製的模擬檔案、測試視窗、測試音訊；不動使用者的原始檔案與視窗。
15. 不用使用者的帳號密碼註冊第三方服務，除非該功能確實需要且無免金鑰替代。

### 0.2 開發順序

1. SmartTimer（計時、待辦、提醒、鬧鐘）
2. MusicPlayer（本機播放、系統音量、Spotify 背景控制）
3. PC Monitor（CPU、RAM、磁碟、網路、程序）
4. Desktop Automation（專注／休息模式、通知、允許清單啟動、清理）
5. Dashboard（電腦端主控台）
6. FunHub（娛樂與遊戲化：塔羅、星座官方連結、梗圖、學習扭蛋；新 IoTtalk 裝置）
7. 選配：Webcam 姿態

### 0.3 IoTtalk 資料流（電腦端）

- 命令：Discord／Dashboard → SmartLife Engine → TimerBridge IDF `TimerCommand-I` → Join → 各裝置 ODF（`PCControl-O`、`MusicControl-O`…）。
- 事件：裝置 IDF（`PCStatus-I`…）→ Join → TimerBridge ODF `TimerNotify-O` → Discord／Dashboard／Windows 通知。
- FunHub（2026-11-26 建立）：DF `FunRequest-O_314833008`（ODF string，df_id 794）、`FunResult-I_314833008`（IDF string，df_id 793），DM `FunHub_314833008`（dm_id 319），Device `funhub314833008`；Join 22 TimerCommand-I → FunRequest-O、Join 23 FunResult-I → TimerNotify-O（sample、x1）。
- MarketWatch（2026-11-26 建立）：DF `MarketEvent-I_314833008`（IDF string，df_id 795）、`MarketRequest-O_314833008`（ODF string，df_id 796），DM `MarketWatch_314833008`（dm_id 320），Device `marketwatch314833008`；Join 24 TimerCommand-I → MarketRequest-O、Join 25 MarketEvent-I → TimerNotify-O。幣安公開行情（免帳號、免金鑰、不交易），僅供參考。
- SceneController（2026-11-26 建立）：DF `SceneResult-I_314833008`（IDF string，df_id 797）、`SceneCommand-O_314833008`（ODF string，df_id 798），DM `SceneController_314833008`（dm_id 321），Device `scenecontroller314833008`；Join 26 TimerCommand-I → SceneCommand-O、Join 27 SceneResult-I → TimerNotify-O。
- InfoHub（2026-11-27 建立）：DF `InfoResult-I_314833008`（IDF string，df_id 799）、`InfoRequest-O_314833008`（ODF string，df_id 800），DM `InfoHub_314833008`（dm_id 322），Device `infohub314833008`；Join 28 TimerCommand-I → InfoRequest-O、Join 29 InfoResult-I → TimerNotify-O。天氣、地震、匯率、新聞、臺鐵／高鐵／公車時刻、官方訂票連結（不代訂）。
- IoTtalk 端運算（2026-11-27）：InfoHub 另有 IDF `RainProb-I_314833008`（int，df_id 801）、`OutdoorTemp-I_314833008`（float，df_id 802）。Join 30 RainProb-I → message-o-314833008-v2，IDF 函式 `rainalert_314833008`（≥60% 輸出 RainAlert）；Join 31 Temperature_314833008（M2）＋ OutdoorTemp-I → message-o-314833008-v2，Join 函式 `tempdiff_314833008`（M2 − 氣象署）。Join 5/6/7 不動。
- SimPanel_314833008（dm_id 323，永遠不綁定，只給 IoTtalk Simulation 用）：DiscordColor-I → Join 32 → Bulb Color-O；RainProb-I → Join 33 → message-o-314833008-v2（IDF 函式同 Join 30）。class.iottalk.tw 的 Simulation 只驅動未綁定方塊。
- AutoEngine（2026-11-27 建立）：DF `Context-I_314833008`（803）、`FlowResult-I_314833008`（804）、`RuleFired-O_314833008`（805）、`FlowCommand-O_314833008`（806），皆 string；DM `AutoEngine_314833008`（dm_id 324）；Device `autoengine314833008`。Join 34 Context-I → RuleFired-O（IDF 函式 `autorules_314833008`，規則在 IoTtalk 判斷）；Join 35 TimerCommand-I → FlowCommand-O；Join 36 FlowResult-I → TimerNotify-O。流程只能用 `automation.py` 內固定的安全步驟。Dashboard「流程設計」可組自訂流程（`auto_flows`，key `c<id>`），裝置動作只能選 `DO_MENU`。AutoEngine 會把即時狀態寫進自己 DF 的 alias（IoTtalk 畫面方塊名稱「DF｜狀態」），讀 GUI 方塊名稱時用 `iottalk_rebind.feature()` 去掉狀態。
- Join 37（2026-11-27）：M2 Temperature＋Humidity＋CO2 → message-o-314833008-v2，Join 函式 `comfort_314833008`（fn 1001，參數順序 溫度、濕度、CO2）。
- Join 38（2026-12-01）：M2 CO2_314833008 以 **variant** 模式（IoTtalk 送「與上一筆的差」）→ IDF 函式 `airjump_314833008`（fn 1026，|變化| ≥ 15 ppm 才輸出 AirJump）→ message-o-314833008-v2；Join 5／37 不動。
- 虛擬遙控器（2026-12-01）：IoTtalk 官方 DM `Remote_control`（device object 6347，只選 Knob1／Knob2／Switch1），Device `remotecontrol314833008`（UUID 76659d68-…，DA 用 HTTP push）。Join 39：三個 IDF 進同一個 Join，join 函式 `remote_314833008`（fn 1025，參數順序 Knob1、Knob2、Switch1）→ message-o-314833008-v2 → WeatherReceiver 交給 `remote.py`（亮度走 Bot 燈光事件，音量用 Windows 混音器）。Dashboard「IoTtalk」分頁卡片 74。
- 跨組介接 SmartLifeLink（2026-12-08 建立，規格 `docs/INTERFACE.md`）：DF `FocusMode-I_314833008`（int 0–2，df_id 829）、`Comfort-I_314833008`（int 0–100，830）、`LifeEvent-I_314833008`（string，831）、`PeerMessage-O_314833008`（string，832）、`PeerValue-O_314833008`（float，833）；DM `SmartLifeLink_314833008`（dm_id 341）；Device `smartlifelink314833008`（`peerlink.py`）。自我測試 Join 40 FocusMode-I → PeerValue-O、Join 41 LifeEvent-I → PeerMessage-O（自己的事件回送只上 Dashboard，不貼 Discord）。別組只能送文字和數字，不能控制電腦。用 API 建 DF 時 `df_type` 要送 `IDF`／`ODF`，新 DM 的 `dm_id` 要送 `"0"`。
- 新竹 Cyber 氣象站（2026-12-09，來自 HW10）：DM `HsinchuWeather_314833008`，Device `HsinchuWS_314833008`（device_id `hsinchuws314833008`，與 HW10 專案同一個裝置，只能跑 `hsinchuws314833008\` 這一份），Selenium 每 10 分鐘爬氣象署新竹測站 46757。專案只放 HC_Temperature、HC_Humidity、HC_Weather 三個 IDF。Join 42：M2 CO2 ＋ 三個 HC IDF → join 函式 `windowadvice_314833008`（fn 1082）→ message-o-314833008-v2 → `info.receive_derived`（Discord 開窗建議）。Join 43–45：HC_Temperature／HC_Humidity／HC_Weather 各自 → message-o（IDF 函式 979，與 M2 Join 5–7 相同）→ `info.receive_station`，用在 `/weather`、控制台 M2 卡片、自動化條件 `hc_temp`／`hc_hum`／`window`。IoTtalk 實際給的參數順序是 CO2、濕度、溫度、天氣（用探測函式在 Monitor 驗證過，和建立時傳的順序不同）。
- 戶外氣象站（2026-12-11，取代上一條的新竹固定站）：DM `CWAStation_314833008`（dm_id 357），Device `cwastation314833008`，程式在 `hsinchuws314833008\`。**IoTtalk 不准修改曾被註冊／使用過的 DM**（`save_device_model` 回 save_status 1），所以 `HsinchuWeather_314833008`（HW10）和 `WeatherStation_314833008`（356）都已停用；以後要加 DF 只能另建 DM、換 device_id、重建方塊與 Join（`tools/iottalk_admin.py station`）。資料來源改為氣象署開放資料 O-A0001-001＋O-A0003-001（`CWA_API_KEY`，一次取得全部 876 站；氣象署網站會擋自動讀取，不可再爬網頁、也不可偽造瀏覽器標頭）。裝置自己存 24 小時歷史（`history.db`）並寫 `groups.json`（縣市 → 鄉鎮 → 測站）。Join 42–45 同前（參數順序 CO2、濕度、溫度、天氣）；Join 46 TimerCommand-I → StationSelect-O（action select／compare）；Join 47 StationResult-I → TimerNotify-O；Join 48 HC_Station → message-o（fn 979）；Join 49 HC_Temperature **variant** → IDF 函式 `tempjump_314833008`（fn 1104，|Δ| ≥ 2°C），剛切換測站 20 分鐘內不通知；Join 50 HC_Compare（主站＋最多 3 個比較站的 JSON，含 24 小時每小時序列）→ message-o（fn 979）。介面：Discord `/weather station:`（自動完成）`compare:`、控制台生活分頁卡片 16、`GET /api/stations`、`POST /api/station`。
- AI 助理（2026-12-11）：`agent.py`，問題經 TimerCommand-I → Join 28 → InfoHub（info action `ask`）→ Join 29 回答；LLM 選工具查真實資料（天氣、戶外測站＋M2、幣價、台股、臺鐵／高鐵、電腦狀況、待辦），**工具全部唯讀**，不能控制任何東西。預設本機 Ollama `qwen2.5:7b-instruct-fp16`，`AGENT_PROVIDER=gemini` 改雲端。排程用規則解析（「每 3 小時…」「每天早上 8 點…」「列出／取消排程」），`agent_jobs` 表，InfoHub DA 的排程執行緒到期只送出新的 ask 命令，所以每次都走 IoTtalk。介面：控制台資訊分頁卡片 65（文字＋🎤）、Discord `/info kind:ask`。AI 文字路徑（/ask）不得觸發扭蛋後台 admin_* 指令。
- 自我修復（2026-12-11）：`start_all.py` 每 10 秒檢查，命令經 IoTtalk 送出超過 40 秒仍沒被裝置收下＝該 DA「活著但聽不到」，自動重啟它並通知 Discord；3 個以上同時聽不到改重啟 TimerBridge（IoTtalk 本身不通時不動）；同一服務 5 分鐘最多 1 次。InfoHub 每個命令都在自己的執行緒處理，ODF callback 不可放慢速工作。
- PowerMeter（2026-12-11）：DM `PowerMeter_314833008`（dm_id 358），Device `powermeter314833008`（`power.py`）。DF `PCPower-I_314833008`（float W，886）、`PowerPrice-I_314833008`（float 元／度，887）、`PowerResult-I_314833008`（888）、`PowerRequest-O_314833008`（889）。瓦數＝（顯卡 nvidia-smi 實測＋CPU 依使用率估算＋其他固定估算）÷ 電源效率，每 30 秒一筆存 `power` 表。Join 51 TimerCommand-I → PowerRequest-O（status／price／limit）；Join 52 PowerResult-I → TimerNotify-O；Join 53 PCPower-I ＋ PowerPrice-I → join 函式 `powercost_314833008`（fn 1105，較大的是瓦數、較小的是電價，與參數順序無關）→ message-o；Join 54 PCPower-I **variant** → IDF 函式 `powerjump_314833008`（fn 1106，|Δ| ≥ 150 W）→ message-o。電價預設台電住宅累進（表燈非時間電價，2025-10-01 起，只算這台電腦的級距），可固定。介面：控制台電腦分頁卡片 24、Discord `/pc power:`、AI 助理工具 `power`。超過門檻連續 10 分鐘才通知 Discord（30 分鐘最多一次）。
- SQLite（2026-12-11）：`smartlife.db` 為 WAL 模式（`smart_timer.wal()`），連線等待 15 秒。還原備份前要先 `py start_all.py stop`，並刪掉同資料夾的 `smartlife.db-wal`／`-shm` 再複製。
- 用電延伸（2026-12-11）：各程式耗電（CPU 依使用比例、顯卡依 Windows GPU 計數器分攤，`power_apps` 表）；AutoEngine 情境 `watts`，預設規則「離開 30 分鐘還在高耗電」→ 流程 `power_save`（用電報告＋關螢幕）；每週一 9:00 週報（PowerMeter 自己送 `week` 命令，走 Join 51／52）。
- AI 聊天（2026-12-12）：控制台「AI 助理」分頁（`web/app/src/tabs/Chat.jsx`），對話存 `agent_chats`／`agent_msgs`。每則訊息仍是一個 InfoHub `ask` 命令（帶最近 6 輪，走 Join 28／29），聊天回覆標 `quiet` 不貼 Discord；AI 工具共 14 個，全部唯讀（`agent.TOOLS`，InfoHub 查詢用 `INFO_TOOLS` 直接呼叫 `info.execute`）。
- 新增 DA 時，Device Name 一定要加進 `iottalk_rebind.OURS`，否則每天 05:00 重置後不會被綁回（`tests/test_rebind.py` 會檢查）。
- 用程式改 IoTtalk 專案：`tools/iottalk_admin.py`（classgui 同一組 API；新函式要 `save_a_temp_function` 才不是草稿；綁定用 candidates 的第 3 欄 d_id）。
- IoTtalk 專案基準：`iottalk/project_baseline.json`（`py iottalk_snapshot.py --save` 更新；改動 Join／函式後要更新基準，否則每日比對會回報差異）。
- classgui `/get_project_status` 回 "Exec" 代表專案「停止」；每日 05:00 重置後要確認專案已開啟（iottalk_rebind 會自動處理）。
- Discord 斜線指令已到 100 個（上限）：新增功能必須合併到既有指令（例如 `/info` 的 kind 選項）。
- PC Monitor 與 Desktop Controller 目前共用 PCAgent 裝置（DM `PCAgent_314833008`，Join 19、20），不另建重複裝置（規則：版本管理用 Git，不靠新增裝置）。

## 1. 專案基本資訊

- 專案名稱：SmartLife Desktop（原 SmartLife IoT Assistant）
- 中文名稱：基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統
- 課程：物聯網應用設計與實作
- 學校：國立陽明交通大學
- 學號：314833008
- 專案根目錄：`D:\iot\SmartLife`
- IoTtalk Server：`https://class.iottalk.tw`
- IoTtalk Project：`SmartLife_314833008`
- Discord Bot：`laoda`
- Discord 專題頻道：`#iottalk`
- 開發環境：Windows、VS Code、PowerShell、Python 3.13（依目前環境截圖）
- 專案類型：應用導向的物聯網課程期末專題，而非純 AI 研究專題。

參考專案：

https://github.com/kk98033/NTTU-IoT-Project-2024

原始專案為 Hikari 智慧語音助理，包含燈光、音樂、GPS、天氣、姿態判斷、鬧鐘、提醒及生活情境控制。

本專案保留上述應用構想，但重新以 IoTtalk Cyber Device、Python、Discord Bot、現有 M2 氣象站、手機及電腦周邊實作，不直接照搬舊架構或 Arduino、Node-RED 程式。

## 2. 強制開發規則

1. 不新增 ESP32、Arduino、實體 GPS 模組、陀螺儀及其他需另外購買的感測器。
2. 使用既有 M2、IoTtalk Cyber Device、電腦 Webcam、麥克風、喇叭及手機。
3. Discord Bot 為主要遠端操作介面，不再以 LINE Bot 作為期末專題核心。
4. IoTtalk 必須實際參與跨裝置資料傳輸、事件處理及控制。
5. 不可將專題做成與 IoTtalk 無關的普通 Discord Bot。
6. 後續禁止以 V3、V4、V5 等版本命名新 Device Model、Device Feature、DA 或主要程式。
7. 現有名稱包含 `_v2` 是為了解決先前名稱衝突，必須保留，不得擅自改回。
8. 版本管理應使用 Git commit、CHANGELOG 或備份，而非不斷建立新 IoTtalk 裝置。
9. 不可破壞目前已實測成功的燈光與 M2 功能。
10. 修改程式前先檢查實際檔案及相依關係，不可根據名稱猜測函式內容。
11. 新功能應模組化；不要讓所有程式碼無限制堆積在 Bot 主程式。
12. 使用繁體中文編寫操作說明、Discord 回覆、進度紀錄及報告。
13. 優先直接實作、測試及提供完整程式，不要每完成一個簡單操作就要求使用者再次確認。
14. 需要使用者操作 IoTtalk GUI 時，一次提供完整的 DF、DM、Join、SA、DA、執行與驗收步驟。
15. 不可宣稱尚未實測的功能已完成。
16. 不可將 Token、API Key、MQTT 憑證、GPS 私人位置或其他敏感資料輸出到報告、GitHub 或公開日誌。

## 3. 新 Session 開始時必做事項

每次新的 Coding Agent Session：

- [ ] 閱讀本 AGENTS.md。
- [ ] 閱讀 PROGRESS.md（若不存在，依本文件建立）。
- [ ] 檢查專案資料夾及實際執行入口。
- [ ] 檢查 Git 狀態及尚未提交的修改；若未使用 Git，不得假設已建立 Repository。
- [ ] 確認最近完成的功能與待處理項目。
- [ ] 檢查最近一次測試結果及已知錯誤。
- [ ] 從第一項未完成工作繼續，而非重新初始化專案。
- [ ] 保留使用者既有修改與目前正常運作的裝置。

不得因為 Session 切換而清除舊專案、重建 Discord Bot、重設 IoTtalk UUID 或要求使用者再次提供已知設定。

## 4. 整體系統架構

### 輸入端

- Discord Slash Commands
- M2 Micro-Weather Station
- Webcam Pose Monitor
- 手機 GPS
- Voice Command / STT
- Timer / Scheduler

### 中介層

- IoTtalk IDF / ODF
- Join Function
- Python SmartLife Engine
- 共用 JSON 狀態與 SQLite
- 情境自動化規則

### 輸出端

- IoTtalk Bulb
- Discord Bot 通知
- 本機 Music Player
- TTS Speaker
- Web Dashboard
- GPS 地圖與歷史紀錄

命令控制方向：

Discord / Voice → Python IDF → IoTtalk → ODF → Cyber Device

感測及事件方向：

M2 / Pose / GPS / Timer → IoTtalk → Receiver / Engine → Discord、Dashboard 或其他輸出裝置

注意：目前燈光與氣象資料使用本機 JSON 作為跨 Python Process 的狀態橋接；後續可以逐步改善，但不得為重構而破壞既有功能。

## 5. 目前實際 IoTtalk 裝置名稱

以下為已知平台名稱。禁止擅自重新命名。

| 模組 | Device Model | Device Name |
|---|---|---|
| DiscordBridge | DiscordBridge_314833008 | discordbridge314833008 |
| Bulb | Bulb | b235.Bulb（目前實例） |
| M2 | M2_314833008 | m2hw7314833008 |
| WeatherReceiver | WeatherReceiver_314833008_v2 | weatherreceiver314833008_v2 |

Bulb 的 Device Name 可能在重新開啟網頁時變動，需要重新綁定。

既有 Device Feature：

| DF | 方向 | 型態 |
|---|---|---|
| DiscordColor-I_314833008 | IDF | RGB，3 個參數 |
| DiscordBrightness-I_314833008 | IDF | float，0–1 |
| Color-O | ODF | RGB，3 個參數 |
| Luminance-O | ODF | 亮度 |
| CO2_314833008 | IDF | numeric |
| Humidity_314833008 | IDF | numeric |
| Temperature_314833008 | IDF | numeric |
| message-o-314833008-v2 | ODF | string，1 個參數 |

已完成的 Join：

| Join | IDF | ODF |
|---|---|---|
| Join 2 | DiscordColor-I | Color-O |
| Join 3 | DiscordBrightness-I | Luminance-O |
| Join 5 | CO2_314833008 | message-o-314833008-v2 |
| Join 6 | Humidity_314833008 | message-o-314833008-v2 |
| Join 7 | Temperature_314833008 | message-o-314833008-v2 |

RGB 對應：x1 → y1、x2 → y2、x3 → y3。

亮度對應：x1 → y1。

M2 三條 Join 使用 sample，ODF Function 為 x1。IDF Function：

```python
def run(*args):
    if not args or args[0] is None:
        return None

    return "{}: {}".format(idf_df_name_, args[0])
```

勿重建或修改以上已成功連線。

## 6. 現有本機檔案結構

依目前截圖：

```text
D:\iot\SmartLife\
├── bot.py
├── bot_v2.py
├── .env
├── .gitignore
├── bulb_state.json
├── weather_state.json
├── discordbridge314833008\
│   ├── DAI.py
│   ├── SA.py
│   ├── DAN.py
│   ├── csmapi.py
│   └── libraries\
├── m2hw7314833008\
│   ├── DAI.py
│   ├── SA.py
│   ├── sensors.py
│   └── libraries\
└── weatherreceiver314833008_v2\
    ├── DAI.py
    ├── SA.py
    └── libraries\
```

以上部分目錄細節仍須由 Coding Agent 讀取實際檔案確認。

目前主要 Bot 入口應為 `bot_v2.py`，必須核對實際包含 `/weather` 的版本。

後續可將確認正常的主程式整合到 `bot.py`，保留 `bot_v2.py` 作為備份；完成回歸測試後，再將 `bot.py` 確定為唯一正式入口。

不要建立 bot_v3.py、bot_v4.py 等新版本。

未來建議新增：

```text
smartlife\
    config.py
    state.py
    database.py
    scheduler.py
    events.py
    automation.py
    music.py
    pose.py
    gps.py
    speech.py
    assistant.py

devices\
    smart_timer\
    music_player\
    pose_monitor\
    phone_gps\
    voice_assistant\
    smart_speaker\

web\
    templates\
    static\

tests\
docs\
evidence\

AGENTS.md
PROGRESS.md
CLAUDE.md
README.md
CHANGELOG.md
requirements.txt
.env.example
```

上述是規劃結構，不代表檔案已建立。現有三個 DA 資料夾維持原位。

## 7. 目前啟動方式

需分別啟動四個 Process。

Terminal 1：

```powershell
cd D:\iot\SmartLife
py bot_v2.py
```

Terminal 2：

```powershell
cd D:\iot\SmartLife\discordbridge314833008
py DAI.py
```

Terminal 3：

```powershell
cd D:\iot\SmartLife\m2hw7314833008
py DAI.py
```

Terminal 4：

```powershell
cd D:\iot\SmartLife\weatherreceiver314833008_v2
py DAI.py
```

開啟 Bulb：

https://class.iottalk.tw/da/Bulb/

進入 IoTtalk Project：

https://class.iottalk.tw/

確認四個裝置綁定成功，Simulation 關閉。

不重複執行同一個 Discord Bot 或同一 UUID 的 DA。

## 8. 已完成的功能與測試證據

### Phase 1：Discord 遠端燈光控制

- [x] Discord Bot 建立、授權及上線。
- [x] `/ping`。
- [x] `/light red`。
- [x] `/light blue`。
- [x] `/brightness 50`。
- [x] `/on`。
- [x] `/off`。
- [x] `/status`。
- [x] Discord → JSON → IoTtalk → Bulb 實際控制。

2026-11-21 截圖確認紅色、藍色、開關及 50% 亮度變化。

`/status` 是目標狀態，不代表 Bulb 已回傳確認結果。

### Phase 2：M2 氣象查詢

- [x] M2 MQTT 感測資料接收。
- [x] M2 DA 註冊及綁定。
- [x] 三種感測器 IDF。
- [x] Join Function 來源名稱格式化。
- [x] WeatherReceiver ODF 接收。
- [x] weather_state.json。
- [x] Discord `/weather`。
- [ ] 停止 M2 超過 30 秒的資料過期測試。
- [ ] 重新啟動完整系統的回歸測試。

最新實測時間：2026-11-21 約 03:09。

Discord 實測：

- 溫度：19.52 °C
- 濕度：55.05%
- CO₂：394.91 ppm
- 資料接收狀態：3/3 項近期有效資料

WeatherReceiver Terminal 亦成功顯示：

```text
[RAW ODF] ['CO2_314833008: 396.174835']
[Weather] co2 396.174835
[Weather] humidity 55.02471999999999
[Weather] temperature 19.515144
```

不同時間點讀值不同屬正常情況。

注意：M2 資料的實際部署位置尚未確認，不得將遠端 M2 數值誤稱為使用者所在室內的空氣品質。

## 9. 已知程式介面及歷史故障

### 9.1 Bulb 狀態契約

bulb_state.json：

```json
{
    "color": [0, 0, 255],
    "brightness": 0.5
}
```

以上是資料格式示例。

- RGB：各 0–255。
- brightness：0–1。
- Discord `/brightness` 接收 0–100，再除以 100。
- 使用暫存檔與 os.replace 原子更新。
- 保留目前燈光狀態，不要每次 Bot 啟動都重設。
- 多模組寫入時建立單一 state writer 或明確鎖定機制。

DiscordBridge IDF 回傳三維資料必須依現有 DAI.py 的格式要求使用 tuple：

```python
return int(r), int(g), int(b)
```

不能任意回傳 list，因為特定版本 DAI.py 會將 list 再包成一層陣列。

### 9.2 M2 Wrapper Function 問題

先前因新 Project 的 DF 名稱與 HW7 不同，已調整 M2 SA.py：

```python
device_model = "M2_314833008"

IDF_list = [
    "CO2_314833008",
    "Humidity_314833008",
    "Temperature_314833008"
]

ODF_list = []
```

正確 Wrapper：

```python
def CO2_314833008():
    return safuncs.co2_i_314833008()

def Humidity_314833008():
    return safuncs.Humidity_I_314833008()

def Temperature_314833008():
    return safuncs.Temperature_I_314833008()
```

以上內部函式名稱已透過 PowerShell Select-String 確認。

不可全域取代 safuncs 內部的名稱，否則會發生 AttributeError。

### 9.3 WeatherReceiver 接收故障

先前 M2 與 Join Monitor 都正常，但 WeatherReceiver 沒有收到資料或有效處理資料。

已成功的修正方法：

直接在 WeatherReceiver 的 SA.py 實作：

```python
def message_o_314833008_v2(data):
    ...
```

不再依賴原本 DeviceTalk 生成的 safuncs ODF Wrapper。

函式應：

1. 印出 RAW ODF。
2. 取得 data[0] 或字串。
3. 使用冒號切開 DF 名稱與數值。
4. 使用 lower() 正規化名稱。
5. 對應 co2、humidity、temperature。
6. 驗證 float 及 math.isfinite。
7. 更新 weather_state.json。
8. 印出 Weather 接收紀錄。

weather_state.json 格式：

```json
{
    "temperature": {
        "value": 19.52,
        "timestamp": 0
    },
    "humidity": {
        "value": 55.05,
        "timestamp": 0
    },
    "co2": {
        "value": 394.91,
        "timestamp": 0
    }
}
```

timestamp 的 0 只是結構示例，實際使用 time.time()。

現有 timestamp 代表接收時間，不代表 M2 原始感測時間。

Discord `/weather` 超過 30 秒沒有接收更新，應標示資料已過期，不可繼續顯示為即時值。

### 9.4 常見訊息

- ODF_list is not exist：純 IDF 裝置通常正常。
- Device state: RESUME：裝置恢復執行，但不代表資料必然送達。
- requirements.txt 不存在：先檢查實際名稱，部分生成器可能有檔名拼寫問題。
- Privileged message content intent is missing：目前 Slash Commands 不依賴 Message Content Intent。
- IoTtalk 裝置黑色名稱：檢查 DA 註冊及綁定。
- IoTtalk 裝置藍色名稱：已綁定，但仍須檢查實際資料流。

### 9.5 除錯順序

感測或控制失敗時：

1. 確認 Process 正在執行。
2. 確認 DM、DF、SA 函式名稱、UUID。
3. 確認 Project 綁定及 Simulation。
4. 右鍵 Join 查看 IDF Monitor。
5. 查看 ODF Function 及可用的輸出階段。
6. 檢查 DAI MQTT callback。
7. 檢查 SA ODF callback。
8. 檢查 JSON / SQLite。
9. 檢查 Discord 或 Dashboard。

不要在未定位故障前反覆修改已正常的 M2、Join 或 MQTT 設定。

## 10. Phase 3 — 學習、計時器與生活提醒

這是目前下一個主要工作。

### 10.1 Discord Commands

| 指令 | 參數／行為 |
|---|---|
| /study | minutes，預設 25 |
| /break | minutes，預設 5 |
| /timer | 查詢計時狀態 |
| /stop | 停止計時 |
| /remind | minutes、message |
| /water | 喝水提醒間隔及啟停 |
| /alarm | HH:MM，Asia/Taipei |
| /todo_add | title，可選期限 |
| /todo_list | 顯示待辦 |
| /todo_done | task_id |
| /todo_delete | task_id |
| /sleep | 睡前情境 |

保留既有七個 Discord 指令。

### 10.2 SmartTimer Device

預計名稱：

- DM：SmartTimer_314833008
- Device Name：smarttimer314833008
- ODF：TimerControl-O_314833008
- IDF：TimerEvent-I_314833008

資料型態建議單一 JSON string。

TimerControl 傳送 action、duration、request_id。

TimerEvent 傳送 event_id、event、timestamp、remaining_seconds。

需新增對應命令來源 IDF 與事件接收 ODF，名稱由 Agent 查核衝突後確定，不任意改動原 DiscordBridge。

### 10.3 計時器實作

先完成 Python 模組離線測試，再接入 IoTtalk。

使用 datetime、time.monotonic 及 SQLite 管理排程。

使用 discord.ext.tasks.loop 或 asyncio 實作非阻塞事件處理。

禁止在 Discord async callback 中使用長時間 time.sleep。

狀態：

- IDLE
- STUDY
- BREAK
- PAUSED

跨 Process / 重啟後，以持久化的 due_at 與 session 狀態恢復，不可只保存剩餘秒數。

同一時間只允許一個專注計時器；若要替換現有計時，必須有明確行為。

情境：

- STUDY：藍色 Bulb。
- BREAK：綠色 Bulb。
- TIMER_FINISHED：透過 IoTtalk 產生事件並通知 Discord。
- SLEEP：關燈，保留待辦與明日鬧鐘。

不要讓多條 Join 同時無規則地搶寫相同 Bulb ODF；應由統一控制器管理目標狀態。

### 10.4 SQLite

建議資料庫：smartlife.db。

資料表：

- todos：id、owner_id、title、status、created_at、due_at、completed_at。
- reminders：id、owner_id、channel_id、message、due_at、repeat_seconds、status。
- study_sessions：id、owner_id、mode、start_at、end_at、status。
- events：event_id、source、type、payload、created_at、result。

所有 SQL 使用參數化查詢。

排程需有事件去重，記錄通知發送結果及重試次數，避免每秒重複發送 Discord 訊息。

### 10.5 驗收

- [ ] 專注模式能自動改變 Bulb。
- [ ] 計時到期透過 IoTtalk 事件通知 Discord。
- [ ] 休息模式切換燈光。
- [ ] 待辦可新增、查詢、完成及刪除。
- [ ] 喝水提醒能啟停。
- [ ] 鬧鐘正確使用台灣時區。
- [ ] 重啟後資料仍在。
- [ ] Discord 斷線重連不重複啟動 Scheduler。
- [ ] 舊版燈光與氣象功能全部仍正常。

Demo 使用 10–30 秒計時，不必實際等待 25 分鐘。

## 11. Phase 4 — 音樂播放器與 Spotify

### 11.1 本機播放

必做功能：

- 播放、暫停、繼續、停止。
- 上一首、下一首。
- 音量 0–100。
- 播放清單。
- 顯示目前播放狀態。
- 專注及休息模式可控制合法取得的本機音樂。

Windows 可先評估 pygame mixer 或其他可用播放器函式庫，必須先確認目前 Python 版本支援。

預計 Device Model：MusicPlayer_314833008。

- MusicControl-O：JSON 指令。
- MusicStatus-I：JSON 狀態。

控制方向：

Discord → IoTtalk → MusicPlayer → 本機喇叭。

Discord 指令：

- /music_play
- /music_pause
- /music_resume
- /music_stop
- /music_next
- /music_previous
- /music_volume
- /music_status

控制回覆需區分「已送出命令」及「播放器已執行」，不得僅依 Discord 指令成功就聲稱播放成功。

### 11.2 Spotify

先完成可穩定展示的官方 Spotify 歌單連結：

- /spotify
- /playlist
- Dashboard 歌單連結或開啟官方播放器。

Spotify 進階控制具有帳號及政策限制。

官方 Web API 的播放控制需要 Spotify Premium、有效 OAuth 權杖、適當 scopes 及可用的 Spotify Connect 裝置。

開發者政策禁止以語音助理提供 Spotify 語音控制功能。

不得把 Spotify 音訊下載、轉碼後重新串流至 Discord，也不可將 Spotify 當作鬧鐘聲源。

因此：

1. 語音助理只控制本機音樂。
2. Spotify 基本整合使用官方連結及官方 App。
3. 進階非語音控制需先查核是否符合完整應用的政策與帳號條件；不符合則不實作。
4. 不得以間接 API 呼叫或模擬鍵盤方式規避平台政策。
5. 不讓 Spotify 成為主要 Demo 的必要依賴。

OAuth refresh token 僅能儲存在本機安全位置，不可加入版本控制。

### 11.3 驗收

- [ ] 本機音樂播放與暫停。
- [ ] IoTtalk 控制資料流。
- [ ] 音量、下一首、停止。
- [ ] 音樂狀態回報。
- [ ] Spotify 官方歌單連結可開啟。
- [ ] Spotify API 選配功能取得適當權限（若實作）。
- [ ] 無未授權的串流轉播。

## 12. Phase 5 — Webcam 姿態辨識

### 技術

- OpenCV。
- MediaPipe Pose Landmarker。
- 電腦 Webcam。
- 本機推論。

不需要傳送原始影像到 IoTtalk 或 Discord。

先安裝前檢查 MediaPipe、OpenCV 是否支援現有 Python 3.13；若不相容，建立獨立 Python 3.11 或 3.12 虛擬環境。

不得降級或破壞現有 DA 的正常 Python 環境。

### 功能與判定

- 在場／離席辨識。
- 坐姿估計。
- 上半身傾斜。
- 頭肩相對位置偏移。
- 持續坐姿時間。
- 久坐提醒。
- 專注模式離席暫停、回座恢復（選配）。

初始化時校準正常姿態。

使用 MediaPipe 關鍵點的 visibility、肩膀及髖部相對位置等特徵。

單一 Webcam 不一定能精確判斷坐下與站立，尤其下半身不在畫面時。低信心應輸出 UNKNOWN，不提供醫療診斷。

建議狀態：

- PRESENT
- AWAY
- SITTING_ESTIMATED
- MOVING
- POSTURE_WARNING
- UNKNOWN

### IoTtalk Device

DM：PoseMonitor_314833008。

IDF：Posture-I_314833008，JSON string。

資料包含 status、confidence（若有可靠定義）、timestamp、duration、source。

只有狀態變化或適當心跳週期才送出資料，不要逐影格灌入 IoTtalk。

### Discord 功能

- /posture
- /posture_start
- /posture_stop
- /sedentary

久坐提醒可使用 30 秒 Demo 門檻，正常使用改回合理的分鐘級間隔。

### 驗收

- [ ] Webcam 正常讀取。
- [ ] 人體姿態關鍵點顯示。
- [ ] 離席及回座。
- [ ] 疑似姿態異常提示。
- [ ] IoTtalk 接收事件。
- [ ] Discord 提醒。
- [ ] 低信心及無影像處理。
- [ ] 停止功能後釋放攝影機。
- [ ] 不儲存或上傳原始影像。

## 13. Phase 6 — GPS 與行程紀錄（2026-11-26 已取消，以下僅保留歷史）

### 技術方案優先順序

方案 A：先檢查上課平台既有 GPS、Smartphone Cyber Device 是否提供手機定位 IDF。

若既有 Cyber Device 可直接使用，優先採用，不重新開發相同功能。

方案 B：自行建立手機定位網頁。

使用 navigator.geolocation.watchPosition()。

要求：

- 手機透過 HTTPS 開啟。
- 使用者明確授權定位。
- 提供開始及停止追蹤按鈕。
- 不保證手機鎖屏後持續追蹤。
- 無權限、定位失敗或精度不足時清楚顯示狀態。
- 不透過公開 Discord 頻道暴露精確位置。

### IoTtalk Device

DM：PhoneGPS_314833008。

IDF：Location-I_314833008。

優先查核標準 GPS Device Feature 格式；若自行定義，使用單一 JSON string：

```json
{
    "latitude": 0,
    "longitude": 0,
    "accuracy_m": 10,
    "timestamp": 0
}
```

座標僅為結構示例，不是使用者位置。

### 功能

- 即時位置。
- 行程開始／結束紀錄。
- 歷史路線。
- 移動距離。
- 地圖顯示。
- Geofence 進入／離開事件。
- 位置天氣預報（選配）。

地圖先評估 Leaflet + 合規地圖圖磚，不強制 Google Maps API。

移動距離使用 Haversine，過濾不合理的定位跳動，搭配精度判定與停留時間。

M2 數值與手機所在地天氣預報必須明確區分。

Discord：

- /location
- /trip_start
- /trip_stop
- /trip_status
- /trip_history

若無定位授權，不能取得或推測精確位置。

### 驗收

- [ ] 手機定位取得授權。
- [ ] 位置經 IoTtalk 傳輸。
- [ ] 地圖顯示。
- [ ] SQLite 行程紀錄。
- [ ] Geofence 事件觸發。
- [ ] 拒絕權限時正常提示。
- [ ] Demo 模擬座標與真實座標明確區分。
- [ ] 可停止追蹤及刪除紀錄。

## 14. Phase 7 — 多角色 AI 語音助理（2026-11-26 已取消，以下僅保留歷史）

### 架構

麥克風 → STT → 指令解析 → IoTtalk IDF → 對應裝置或服務 → 回應文字 → TTS → 喇叭。

### STT

優先：

- Push-to-talk。
- faster-whisper 或其他經測試可用的本地 STT。
- 必要時使用官方語音辨識 API。

第一版不強制喚醒詞。

確認命令流穩定後，才加入 openWakeWord。

避免沿用舊專案已寫死的 OpenAI Assistant ID 或舊 API 設定。

### 指令理解

第一步使用規則與明確 Intent。

例如：

- 「開燈」→ light_on。
- 「燈光變藍」→ set_color。
- 「開始讀書」→ start_study。
- 「現在溫度多少」→ get_weather。
- 「播放音樂」→ local_music_play。
- 「新增待辦」→ add_todo。

第二步才加入本地 LLM 或目前仍受支援的 API Tool Calling。

LLM 只輸出允許的 structured command，不執行任意 Python、Shell 或系統指令。

所有動作都必須驗證名稱、數值範圍與使用者權限。

### TTS

第一版：先使用容易安裝且支援中文的 TTS。

進階：

- Qwen3-TTS VoiceDesign。
- GPT-SoVITS。
- 可用且有適當授權的聲音模型。

使用者希望嘗試兩類聲音：

1. Kobe Mode：熱血教練、激勵型男聲。
2. Jensen Mode：科技發表、成熟沉穩型男聲。

可先使用原創聲線與類似表達氛圍；若需要可辨識的真人聲音，必須確認適當授權及工具使用限制，並標示 AI 合成。

不要將聲音客製化當作整個系統的必要前置條件。

TTS 模型可能需要獨立 Python 環境或 GPU Server，先測試相依套件及資源，勿假設使用者目前一定能取得 RTX 4090。

Spotify 不得接受語音控制。

### 新增裝置

- VoiceAssistant：VoiceCommand-I。
- SmartSpeaker：Speech-O。
- 視需求增加 AssistantEngine。

使用 JSON 指令或文字格式，保持名稱固定。

### 驗收

- [ ] 麥克風錄音。
- [ ] 語音轉文字。
- [ ] 燈光語音控制。
- [ ] 氣象數據語音播報。
- [ ] 待辦語音查詢。
- [ ] 本機音樂語音控制。
- [ ] 多角色 TTS 切換。
- [ ] STT 失敗或 LLM 不可用時，Discord 仍正常運作。

## 15. Phase 8 — 情境自動化與 Dashboard

### 情境一：讀書模式

Discord / 語音 → IoTtalk → Timer 開始、Bulb 藍色、本機播放專注音樂、啟用姿態監測。

### 情境二：休息模式

Timer 到期 → IoTtalk → Discord 通知、Bulb 綠色、停止或切換本機音樂、TTS 提醒。

### 情境三：久坐提醒

PoseMonitor → IoTtalk → Engine → Discord 或 TTS 提醒。

### 情境四：出門與回家

GPS Geofence → IoTtalk → Engine → 更新行程狀態及通知。

可在 GPS 有效且同意追蹤的前提下啟動相應情境，不使用來源不明的座標。

### 情境五：睡前模式

Discord / 語音 → IoTtalk → Bulb 關閉、本機音樂停止、停止專注計時、查詢待辦、設定鬧鐘。

### 情境六：環境資訊

M2 → IoTtalk → WeatherReceiver → Discord / Dashboard。

數據異常提醒必須區分真實量測與 Demo 門檻，不可將遠端 M2 判定為使用者室內的健康安全狀態。

### Dashboard

建議 FastAPI 或 Flask，依既有相依套件決定。

先完成：

- 裝置在線及資料近期狀態。
- Bulb 控制。
- M2 即時數據。
- 專注計時器。
- 待辦及提醒。
- 本機播放器。
- 姿態狀態。
- GPS 地圖。
- 語音角色設定。
- 系統事件紀錄。
- 隱私相關功能開關。

可先使用定期 HTTP 輪詢，再視需求加入 SSE 或 WebSocket。

網頁應透過共用 service/controller 觸發 IoTtalk，不另建一套互相衝突的控制邏輯。

## 16. 新增 IoTtalk Device 的標準作業流程

所有新 Device 均使用相同流程：

1. 查核需要的資料型態、單位、參數數量。
2. 檢查是否已有可重用 DF。
3. 必要時建立新的 DF，名稱不帶版本號。
4. 建立 DM。
5. 加入 SmartLife_314833008 Project。
6. 建立 Join。
7. 確認 sample、參數映射及必要轉換。
8. 進入 DA Generator。
9. 設定 Device Name、SA。
10. DA Server 設定 https://class.iottalk.tw。
11. 保留該裝置唯一 UUID。
12. Download SA Code。
13. 解壓縮及檢查 SA、DAI、DAN、libraries。
14. 安裝必要相依套件。
15. py_compile。
16. 離線功能測試。
17. 啟動 DAI.py。
18. 綁定實際裝置。
19. Join Monitor 驗證。
20. Discord / Dashboard / 實際輸出驗證。
21. 更新 PROGRESS.md。

若 Agent 無法操作使用者的 IoTtalk 網頁，必須提供清楚且完整的 GUI 設定表，不可宣稱已建立裝置。

## 17. 共用事件格式

未來新模組建議採用：

```json
{
    "schema_version": 1,
    "event_id": "unique-id",
    "source": "SmartTimer",
    "type": "TIMER_FINISHED",
    "timestamp": 0,
    "payload": {}
}
```

事件需具備：

- 唯一 event_id。
- 明確 source 與 type。
- 時間戳記。
- 可驗證 payload。
- 合理大小限制。
- 去重機制。
- 過期命令拒絕。
- 避免 IDF / ODF 互相回饋造成無限循環。

JSON 狀態適合最新資料；不可只用單一 JSON 狀態檔保存一連串不可遺失的命令。必要時使用 SQLite queue 或持久化事件紀錄。

既有 bulb_state.json、weather_state.json 保持相容，不要求一開始就全面轉換格式。

## 18. 安全與穩定性

- .env 不提交 Git。
- 原本 .env 不覆寫。
- .env.example 只提供空白設定名稱。
- Token 不寫在程式、報告、截圖或日誌。
- 曾有截圖顯示疑似 Token 形式的檔名，若確實為憑證，應撤銷並重新設定。
- 限定 Discord Guild、Channel 及允許操作的使用者。
- GPS、攝影機、麥克風需明確啟停。
- 不把原始影像及語音預設上傳。
- SQLite 使用參數化 SQL。
- 網路 API 設定 timeout。
- 不允許未驗證的外部使用者操控 DA。
- 不重複執行相同 UUID。
- 不在 Discord callback 執行阻塞式 AI 推論。
- 發生故障時保留既有功能，不讓單一選配模組拖垮全部系統。
- Python 及函式庫版本依實際相容性測試固定。
- 不盲目升級 IoTtalk 官方 DA 相依套件。
- 禁止使用會破壞既有成果的批次名稱取代。

## 19. 測試計畫

### Unit Test

- RGB、亮度及 JSON 格式。
- Weather 資料解析與過期判斷。
- Timer 狀態轉換。
- 待辦 CRUD。
- 排程到期與事件去重。
- 音樂播放狀態。
- 姿態規則。
- GPS 距離及 Geofence。
- Intent 及動作參數驗證。

測試不得預設使用真實 Token 或對公開 Discord 頻道發送訊息。

### Integration Test

- Discord → IoTtalk → Bulb。
- M2 → IoTtalk → Discord。
- Timer → IoTtalk → Discord。
- Discord → IoTtalk → MusicPlayer。
- Webcam → IoTtalk → Reminder。
- GPS → IoTtalk → Map。
- Voice → IoTtalk → Device → TTS。

### Regression Test

任何新功能加入後，至少重新驗證：

- /ping。
- /light red。
- /brightness 50。
- /off、/on。
- /status。
- /weather。

### Robustness Test

- Weather 資料過期。
- MQTT 斷線。
- Discord 重連。
- Python Process 重啟。
- GPS 拒絕授權。
- Webcam 不存在。
- API timeout。
- TTS 模型不可用。
- Spotify 無有效裝置或權限。
- 重複收到同一事件。

測試結果應標明：

- PASS。
- FAIL。
- NOT_RUN。
- BLOCKED。

離線模擬測試不等於真實端到端測試。

## 20. Phase 9 — 期末繳交與 Demo

### 報告

完整報告應包含：

1. 摘要。
2. 專題動機。
3. 需求分析。
4. 相關應用及技術。
5. 系統架構。
6. IoTtalk DF、DM、Join。
7. 各模組設計。
8. Discord Bot。
9. 操作情境。
10. 實作與測試結果。
11. 技術問題及修正方法。
12. 系統限制。
13. 結論與未來展望。
14. 參考文獻。

只呈現實際完成的功能和測試結果，不捏造準確率、延遲或其他數據。

### 簡報

建議 10–14 頁，包含架構圖、資料流、功能展示、測試與結論。

### 錄影

錄影操作流程獨立製作，不放入正式作業報告。

預計展示：

- IoTtalk 完整 Project。
- Discord 燈光控制。
- M2 氣象查詢。
- 專注模式。
- Timer 到期通知。
- 本機音樂。
- 姿態辨識。
- GPS 地圖。
- 語音角色。
- 跨裝置生活情境。

實際錄影只展示已通過驗收的功能。

## 21. Session 交接規範

建立並持續維護 PROGRESS.md。

每完成一個可測試功能、重大修正或準備切換 Session 前，立即更新：

```text
# PROGRESS.md

最後更新：

目前階段：

## 已完成

## 本次修改檔案

## 已測試功能

## 測試指令及真實結果

## 未完成

## 已知錯誤

## IoTtalk 新增裝置及 Join

## 下一個具體工作

## 重新啟動指令

## 未提交或待確認修改
```

Agent 不得等到整個專案完成才寫紀錄。

重要技術決策及錯誤修正應寫入 CHANGELOG.md。

不要在進度文件存放秘密憑證。

新 Session 可以依據 PROGRESS.md 直接繼續，無須取得上一個 Session 的完整聊天紀錄。

## 22. 目前下一個具體工作（舊；現況見第 0.2 節與 PROGRESS.md）

優先執行：

1. 掃描目前 SmartLife 專案。
2. 確認 bot_v2.py 與 bot.py 的差異。
3. 保存已完成的程式狀態。
4. 驗證 weather_state.json 的資料過期邏輯。
5. 建立 PROGRESS.md。
6. 建立 scheduler、database、state 模組。
7. 完成 /study、/break、/timer、/stop。
8. 完成 /todo_add、/todo_list、/todo_done。
9. 完成 /remind、/water、/alarm。
10. 設計 SmartTimer Cyber Device 與 IoTtalk 事件回路。
11. 執行完整回歸測試。
12. 完成後進入本機音樂與 Spotify 整合。

不要現在重建 M2、DiscordBridge、WeatherReceiver 或 Bulb。

## 23. 技術參考資料

IoTtalk Python DA：

https://github.com/IoTtalk/Dummy_Device_IoTtalk_v1_py

IoTtalk 操作手冊：

https://iottalk.vip/static/iottalk/01/indexNew.html

Discord Application Commands：

https://discordpy.readthedocs.io/en/stable/interactions/api.html

Discord Scheduler：

https://discordpy.readthedocs.io/en/latest/ext/tasks/

Python SQLite：

https://docs.python.org/3/library/sqlite3.html

MediaPipe Pose Landmarker：

https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python

GPS Geolocation：

https://developer.mozilla.org/en-US/docs/Web/API/Geolocation/watchPosition

Spotify Web API：

https://developer.spotify.com/documentation/web-api

Spotify Developer Policy：

https://developer.spotify.com/policy

Spotify Quota Modes：

https://developer.spotify.com/documentation/web-api/concepts/quota-modes

語音：

https://github.com/RVC-Boss/GPT-SoVITS

https://github.com/QwenLM/Qwen3-TTS

原 Hikari 專案：

https://github.com/kk98033/NTTU-IoT-Project-2024

AGENTS.md 規格：

https://agents.md/

所有可能隨時間變更的 API、套件版本及授權限制，應在實作前重新查核官方文件。

## 24. 專案最終完成條件

2026-11-26 起改為：Discord／Dashboard 經 IoTtalk 控制電腦與 Bulb；M2 即時環境；SmartTimer、待辦、提醒、鬧鐘持續運作；本機音樂與系統音量、Spotify 官方連結與背景播放控制；PC Monitor；Desktop Controller（含授權機制）；Dashboard 主控台；FunHub；選配 Webcam；完整測試紀錄與期末文件。以下為舊條件，GPS 與語音兩項已取消。

### 舊條件

- Discord 可遠端控制 IoTtalk。
- M2 可提供即時環境數據。
- 專注計時及生活提醒能持續運作。
- 本機音樂可透過 IoTtalk 控制。
- Spotify 至少能連結官方播放器。
- Webcam 能產生姿態與久坐事件。
- 手機 GPS 可在授權下記錄位置與行程。
- 語音助理能操作核心功能。
- 多裝置生活情境能完整連動。
- 各模組具備錯誤處理及測試紀錄。
- 完整原始碼、操作手冊、期末報告、簡報及錄影流程均已整理。

核心功能優先於華麗介面、複雜 LLM 或研究型功能。

END OF AGENTS.md
