# PROGRESS.md

最後更新：2026-12-09

- 2026-12-09 晚：HW10 新竹 Cyber 氣象站接進專案（`hsinchuws314833008\`，supervisor 服務 `hsinchu`），Join 42 開窗建議（M2 CO₂＋新竹濕度、溫度、天氣），真實 E2E 輸出 0 正確；輸出 1 的情況只有離線測試。34 條 Join、18 個裝置模型。HW10 專案的氣象站視窗已關，同一裝置只跑 SmartLife 這份。

- 2026-12-09 IoTtalk 專案拿掉已取消的功能：Join 16、17、18、21 與 GPS、PhoneGPS、TripLogger、VoiceAssistant 方塊。現在 33 條 Join、17 個裝置模型，基準已更新；Bulb 實測仍正常。提案簡報 12 頁（`tools/make_slides.py proposal`）。

- 2026-12-09 簡報：`tools/make_slides.py` 改成 Open Design「knowledge-arch-blueprint」風格，`docs/SmartLife_期末簡報.pptx` 19 頁（含 IoTtalk GUI 截圖、DF／Join 表、參考文獻、跨組介接、Demo 計畫）。分工與貢獻 % 留給組員填。05:00 重置後 Remote_control、SmartLifeLink、Bulb 都沒綁：bot 是在 12-08 改白名單之前啟動的，已重啟 bot 並手動綁回，Bulb 是 `5e76.Bulb`。

- 2026-12-08 跨組介接（評分 10%）：新裝置 SmartLifeLink（`smartlifelink314833008`），公開 3 個 IDF（FocusMode、Comfort、LifeEvent）和 2 個 ODF（PeerMessage、PeerValue），規格給別組看 `docs/INTERFACE.md`。自我測試 Join 40／41 真實 E2E PASS（待命 0、BREAK、IDLE 都經 IoTtalk 回來）。Dashboard「IoTtalk」分頁卡片 75。**還沒做：找到實際要接的別組，一起實測（也順便確認同一個裝置能否綁在兩個專案）。**

- 2026-12-08 啟動檢查：所有服務在跑，專案是開啟狀態。Remote_control 方塊沒綁，用完全相同的名稱綁回 `remotecontrol314833008`。Bulb 重新整理網頁後是 `d788.Bulb`，用 `iottalk_rebind.py --bulb d788.Bulb` 綁定。實測 Dashboard 文字指令「燈光變綠色」讓 Bulb 網頁變綠。

目前階段：SmartLife Desktop（2026-11-26 範圍調整，見 AGENTS.md 第 0 節）

## 起床先看這裡（2026-11-26 06:29 整理）

目前狀態（06:29 `/health`）：全部正常，15/15 服務執行中，IoTtalk 正常，M2 即時，所有裝置都已綁定。

需要你動手（依重要性）：
1. **C 槽 92%，剩約 71 GB，凌晨還在變少**：04:18 有其他程式下載 Qwen2.5-7B 到 Hugging Face 快取（不是 SmartLife）。最快的空間：清空資源回收筒（49 GB）、`pip cache purge`（39 GB）。詳情 `/pc_disk`。
2. **IoTtalk 伺服器每天 05:00 重置**（11/25、11/26 都發生）：已做自動重新綁定，明天 05:00 後看 Discord 有沒有「🔗 已自動重新綁定…」。**Bulb 仍要手動**：重新整理 Bulb 網頁，到 IoTtalk GUI 點一下 Bulb 方塊。目前是 b9bb.Bulb（2026-11-27 05:12）。
3. 行事曆（選用）：Google 日曆「iCal 格式的私密網址」貼到 `.env` 的 `CALENDAR_ICS=`，然後 `py start_all.py stop`、`py start_all.py`。
4. 開機自動啟動（選用）：`py tools\autostart.py install`（移除：`remove`）。
5. 我半夜的測試：Discord #iottalk 多了約 91 則測試訊息；另外 23:00 後 Dashboard 測試讓喇叭念了 16 次回覆（已修好，23–7 點安靜）。

可以順手驗收（需要你本人，約 1–2 分鐘一項）：
- `/pc_screen_off`（動滑鼠就亮）、`/pc_lock`
- 讀書時看 YouTube 1 分鐘 → 分心提醒；離開座位 5 分鐘 → 計時自動暫停，回來自動繼續
- 連續用電腦 50 分鐘 → 休息提醒
- 晚上 22:00 → 每日總結自動送出（週日加週總結）
- `/health`、`/daily_summary`、`/pomodoro` 隨時可試

今晚新增的指令一覽：`/pc` `/pc_usage` `/pc_cleanup` `/pc_close` `/pc_disk` `/pc_lock` `/pc_screen_off` `/pc_guard` `/daily_summary` `/weekly_summary` `/calendar` `/backup_status` `/health` `/iottalk_status` `/pause` `/resume` `/pomodoro`

## SmartLife Desktop 階段表（2026-11-26 起）

- [x] 範圍調整：AGENTS.md 第 0 節、README.md；GPS／語音／TTS 服務停用（程式保留，`SMARTLIFE_GPS=1`／`SMARTLIFE_VOICE=1` 可回顧）。
- [x] 1. SmartTimer：計時、暫停、番茄鐘、待辦、提醒、喝水、鬧鐘、睡前（2026-11-23 起真實 E2E PASS）。
- [x] 2. MusicPlayer：本機播放（11-23 PASS）、系統音量 `/pc_volume`、Spotify 背景控制 `/pc_media`（12:08）。
- [x] 3. PC Monitor：CPU／RAM／磁碟／程序（11-25）、網路速度與連線最多的程式 `/pc_net`（12:08）。
- [x] 4. Desktop Automation：通知、允許清單開程式、清理、下載整理、`/pc_ls` `/pc_cd`；讀書開始自動專注模式／結束還原（`PC_FOCUS_AUTO`，預設關，離線測試 PASS，真實情境 NOT_RUN）。
- [x] 5. Dashboard（12:41）：桌面控制卡、FunHub 卡（含最新圖片、抽卡券、每日問答）、網路速度；GPS 地圖卡移除。
- [x] 6. FunHub（12:26）：新 IoTtalk 裝置＋塔羅、星座官方連結、幸運色→Bulb、梗圖、學習扭蛋、貓咪。下一步：每日問答（Open Trivia DB）、Dashboard 卡片。
- [ ] 7. 選配：Webcam 姿態（已可用，只需維持）。
- [x] 加做（14:04）：MarketWatch 幣安行情（組員先前作業的查詢、紀錄、警示，改由 IoTtalk 傳遞，前端是 Discord＋Dashboard）。

## 2026-12-01 07:45 IoTtalk 手冊功能：variant 模式 Join 38、官方 Remote_control 虛擬遙控器 Join 39（最新）

- Join 38：M2 CO₂ 用 variant 模式接到 WeatherReceiver，IDF 函式 `airjump_314833008` 在 |變化| ≥ 15 ppm 時輸出 AirJump → Discord 提醒（3 小時最多一次）、Dashboard 存 `co2_jump`。門檻來自實際資料（相鄰兩筆變化 99.9% ≤ 6 ppm）。
  - IoTtalk Monitor 實測：Input 470.81 → Type（variant）0.00 → Function None。PASS。
  - 真的 ≥ 15 ppm 的提醒：NOT_RUN（M2 讀值一直停在 470.81）；接收端有離線測試。
- 虛擬遙控器：IoTtalk 官方 `Remote_control` 裝置模型（Knob1 亮度、Knob2 音量、Switch1 開關燈），新 DA `remotecontrol314833008`（start_all 服務 `remote`）。三個 IDF 進同一個 Join 39，join 函式 `remote_314833008` 合成指令 → WeatherReceiver → `remote.py`：亮度走 Bot 燈光事件（Bot 仍是唯一寫 bulb_state 的程式）、音量用 Windows 混音器；只套用有變的值。
  - Dashboard「IoTtalk」分頁「74 虛擬遙控器」（React 與 /classic 都有），`/api/remote`。
  - 真實 E2E PASS（07:40）：亮度 60% → Join 39 → bulb_state 0.6 → 還原 1.0；音量維持 100（送的就是原本音量）。參數順序用這次的值驗證。
- `tools/iottalk_admin.py`：用 classgui API 建 Join、函式、裝置方塊、綁定（GUI 要專案密碼，程式在本機讀 pass.txt，不經瀏覽器）。
- 中間遇到的問題：新函式預設是草稿（要 `save_a_temp_function`）；綁定時用錯欄位，方塊其實沒綁上；當時 MQTT 送不到，改用 HTTP push。
- 專案基準已更新：35 條 Join、20 個裝置模型。測試 31/31 PASS（新增 test_remote）。
- Supervisor 重啟過一次（為了加入 `remote` 服務），現在是最小化的命令列視窗。
- Bulb 重新綁定（08:13）：重新整理 Bulb 網頁 → `7e4a.Bulb`，用 `iottalk_rebind.bind_bulb('7e4a.Bulb')` 只綁這個名字（候選裡還有別人的 4fe8、1c50）。實測遙控器亮度 40%：Join 2 送 Bulb 102,102,102，Bulb 網頁變暗；還原 100% 後 255,255,255。（亮度是顏色乘亮度走 Join 2；Join 3 固定 100 是 11/23 的設計。）
- 姿態拍照存 SQLite（23:51）：`pose_photos` 資料表存原圖＋骨架圖 JPEG；Discord 照常附兩張圖，訊息帶照片編號。Dashboard 姿態卡片新增「拍照」按鈕與最新照片。實測：示範影片 → 拍照 #1 POSTURE_WARNING → IoTtalk → Discord（2 張附件）＋ SQLite 一列。錄影：`.venv-docs\Scripts\python.exe tools\record_demo.py pose`（只錄姿態段）。

## 2026-12-01 07:05 姿態：視線離開螢幕、低頭看手機；開源人物示範影片

- 新偵測：頭轉向一側 8 秒（視線提醒）、比校準時低頭 8 秒（低頭提醒，疑似看手機）；用鼻子與兩耳估計頭部左右／上下角度。
- 示範影片鏡頭：`/posture_start camera:demo` 或 Dashboard「示範影片」按鈕，用 CDC 公有領域影片（非使用者本人）代替 webcam，走同一條 IoTtalk 路徑；Discord 訊息前面標 `[示範影片]`；骨架標註影片存 `evidence\pose_tests\demo_annotated.mp4`。影片來源與授權 `downloads\people\LICENSES.md`，重建 `py tools\pose_demo_clip.py`。
- 真實 E2E PASS（06:35）：校準 → 低頭提醒 → 姿勢提醒 → 離席 → 回座 → 播放完畢，6 則都經 IoTtalk 送到 Discord。
- 視線提醒只有單元測試（開源影片裡沒有夠長的轉頭片段）。
- AutoEngine 規則加姿態：Context-I 多了 `pose`（狀態）、`pose_score`、`distract_10m`（10 分鐘內低頭／轉頭提醒數，只算經 IoTtalk 收到的）；IoTtalk Join 34 判斷。新流程「拉回專注」（Discord、Windows 通知、Bulb 紅閃兩次後還原）；預設規則「讀書中常低頭或轉頭」（讀書中且 10 分鐘內 ≥ 2 次）；流程「等待事件」可選低頭／轉頭／離席／回座。
- 真實 E2E PASS（06:54，乾淨重測）：臨時規則 distract_10m ≥ 1，示範前 IoTtalk 判定不成立；06:54:22 低頭事件經 IoTtalk 收到後，下一次 Join 34 判定成立 → 拉回專注 10/10 步。測試規則已刪除。（06:43 第一次測試是被前一輪的低頭事件觸發，不算數。）
- 錄影：`docs\SmartLife_Pose_Demo.mp4`（43 秒；左邊骨架標註，右邊同一次執行的 Discord 訊息，依實際送出時間），`tools\pose_demo_video.py` 產生。論文 4.2 節加頭部方向公式與示範影片、圖 pose_demo、表 2 加 3 列；PDF 21 頁。
- 測試：test_pose、test_commands（仍 100 個指令）、test_assistant、test_dashboard、test_dashboard_security PASS。

## 2026-11-30 00:45 期末報告 ACM 論文格式＋實際使用紀錄

- `docs/paper/main.tex`（acmart acmsmall，ACM Trans. Internet of Things 版型、xeCJK 中文）→ `docs/paper/main.pdf`，10 頁、11 張圖。建置：`cd docs/paper; latexmk -xelatex main.tex`。
- 新增 6.2 實際使用紀錄：`tools/report_stats.py` 從 pc_usage、pc_distract、PoseMonitor 事件與 discord_log 產生 `docs/paper/stats.json` 與 `figs/usage.png`、`figs/pose.png`。11/23–11/29：電腦 26.0 小時、分心 152 分、姿勢提醒 49、離席 29、回座 22、離螢幕太近 19、護眼 6；附 Bot 實際送出的姿態提醒、每日與週總結原文。
- 專注時間多為 1 分鐘示範計時，報告中已註明。
- 附錄 A：12 張 Discord #iottalk 實際訊息截圖（11/29；讀書模式、姿態提醒、電腦使用、體檢、每日／週總結、自動化流程、Simulation、高鐵、演唱會、扭蛋）。用 Browser MCP 開新分頁、只讀不打字，隱藏伺服器／頻道／成員列表後截圖，`tools/crop_discord.py` 裁切；避開 Spotify 歌名。PDF 14 頁。
- 附錄 A 擴充到 11/24–11/30 每天（再加 15 張，共 27 張；PDF 19 頁）：用 Bot 的 Discord API 唯讀列出該週 2677 則訊息找位置，瀏覽器分頁只截圖不打字；記憶體／磁碟清單（含檔名）略去。

## 2026-11-29 20:20 卡片原創插圖、官方角色影片連結、娛樂分頁版面

- 18 張卡都有原創插圖（Pillow 畫：稀有度漸層、光芒、光暈、彩色 emoji、星級、名稱），快取在 `gacha_art/`；抽卡結果圖、卡池一覽都用插圖，沒抽到的變灰，UP 金框；出 5★ 時結果圖有金光動畫（減少動態效果時不播）。不使用遊戲角色或美術（使用者要求過，已說明原因並改用原創插圖）。
- 星鐵／鳴潮：官方 YouTube 動態加「類型」欄標出角色／版本影片；抽卡規劃附最新官方角色／版本影片連結（完整 PV 優先於片段）。
- 修正：娛樂分頁 30–32 被下方卡片擠扁；上排固定高度、分頁可捲動。
- Dashboard `/fun_card?n=` 只回卡池內的卡片插圖（test_dashboard_security）。
- 真實驗證：經 IoTtalk 抽卡規劃回傳官方角色影片連結；單抽結果圖顯示插圖。測試 30/30 PASS。

## 2026-11-29 19:35 星鐵／鳴潮：抽卡規則、官方影片、抽卡規劃

- 學習扭蛋可選「星穹式」（5★ 0.6%、第 74 抽起遞增、90 抽保底）或「鳴潮式」（5★ 0.8%、第 66 抽起遞增、80 抽保底），兩種各自計保底；加 50:50 與大保底，每週一輪替 UP 卡。卡片仍是原創（不用遊戲角色或美術）。Discord `/gacha rules:鳴潮式`、Dashboard「娛樂」選規則。
- InfoHub `game`：`/info kind:game query:鳴潮` 看官方 YouTube 頻道最新影片（公開 RSS，免金鑰）＋官網／官方新聞連結；`query:星鐵 70 12000 5 大保底` 算限定角色抽卡規劃（可抽幾抽、拿到 UP 機率、50/75/90/100% 各要幾抽、還差多少星瓊／星聲），精確機率（動態規劃，非模擬）。Dashboard「娛樂」新增「星鐵／鳴潮」卡片。
- 卡池一覽：標出本週 UP、兩種規則的機率與目前保底。
- 修正風險：新增 `tests/test_commands.py`，檢查 100 個斜線指令的名稱、說明、選項是否符合 Discord 長度限制（超過時 Bot 同步指令會失敗）；`/info` 參數說明改短。
- 真實驗證：經 IoTtalk 查星鐵官方影片、鳴潮抽卡規劃；讀書計時得券後經 IoTtalk 鳴潮式單抽成功；Bot 重啟後 Discord 同步 100 個指令成功。
- 測試：30/30 PASS。
- Demo 影片重錄（20:07，14:55，75 段旁白）：`docs/SmartLife_Desktop_Demo.mp4`，新增卡池／星鐵鳴潮／高鐵座位與別天／演唱會／流程設計與習慣建議段落。錄影前 Bulb 未綁定時，結束不再嘗試還原成 None。

## 2026-11-28 06:45 車票剩餘座位、查指定日期

- 高鐵：改用 TDX「起訖站全天座位」API（AvailableSeatStatus/Train/OD），每一班都有標準／商務剩餘座位等級（有位／少量／售完，官方約 10 分鐘更新）；原本只有「近幾小時出發」的班次有。高鐵官方只公開等級，不公開剩幾張。
- 臺鐵：TDX 沒有座位資料（實測端點 404），回覆與表格會註明「臺鐵不公開剩餘座位」。確切張數只有官方訂票系統有（要驗證碼），不做爬取。
- 可查別天：`臺北 左營 明天 08:00`、`12/05`、`2026-12-05`；Dashboard 交通卡片加日期欄。別天不顯示臺鐵即時誤點。
- 真實驗證：經 IoTtalk 查臺北→左營今天 09:00 後、明天 08:00 後各 8 班，每班都有座位等級。
- 測試：29/29 PASS（test_info 加日期解析、別天座位）。

## 2026-11-28 06:25 演唱會資訊、售票網站、車次詳細資訊、卡池一覽

- 卡池：Dashboard「娛樂」分頁新增「卡池一覽」：18 張卡依 5★／4★／3★ 排列，已抽到的有外框和張數，沒抽到的變淡；附實際機率（5★ 0.6%、第 74 抽起每抽 +6%、第 90 抽保底；4★ 5.1%、每 10 抽保底）。卡池內容在 `funhub.py` 的 POOL（可用 `gacha_pool.json` 自訂）。
- 演唱會（InfoHub `concert`，Discord `/info kind:concert query:五月天 臺北市`、Dashboard「資訊」分頁）：文化部藝文活動開放資料（演唱會、獨立音樂、音樂類：時間、場地、票價、官方售票頁）＋ KKTIX 公開 Atom feed（關鍵字搜尋）。依時間排序、去重、可篩縣市；排除過去場次、周邊商品、講座、喜劇。只給官方售票連結，不代購、不搶票。拓元會擋程式存取，所以只放連結。
- 售票網站：拓元、KKTIX、年代、寬宏、ibon、OPENTIX（`/info kind:book`，Dashboard 按鈕）。
- 車次詳細資訊（TDX）：
  - 臺鐵：行車時間（標出最快）、車種、往哪裡、山線／海線、經過幾站、全票票價、行駛中列車的即時誤點、可攜車／無障礙／餐車／哺集乳室。
  - 高鐵：行車時間、經過幾站、標準／商務／自由座全票、即將出發班次的即時剩餘座位（標準／商務）。
  - Dashboard 查詢結果改成表格（InfoHub 回覆帶 `table` 欄位，經 IoTtalk 傳到 Dashboard），Discord 收到文字版。
  - TDX 免費額度：呼叫改成一次一個、間隔 0.6 秒，429 時等 2／5／10 秒重試；時刻表快取 1 小時、票價 1 天、誤點 1 分鐘、座位 2 分鐘；車站清單存在本機 7 天。
- 真實驗證：Dashboard → bot → IoTtalk → InfoHub → IoTtalk → Dashboard：臺北→新竹 18:00 後 8 班（票價、山海線、設施）、臺北→左營高鐵 8 班（票價、座位）、演唱會 10 筆。
- 測試：離線 29/29 PASS（test_info 擴充：票價、誤點、座位、演唱會合併／篩選／失敗處理）。

## 2026-11-28 06:10 進階化第二輪：流程編輯器、習慣學習、IoTtalk 方塊即時狀態

- 參考：Node-RED（拖拉式流程）、Home Assistant（script 與自動化建議）、IoTtalk DAN／csmapi 的 `set_alias`（用 agent-reach 查 GitHub IoTtalk 專案與手冊）。
- 流程編輯器（Dashboard 新分頁「流程設計」）：自己組多步驟流程（Discord 訊息、Windows 通知、Bulb 顏色／記住／還原、亮度漸變、等待、等到條件、等待裝置事件、裝置動作），每步可加條件、可上下移。裝置動作只能從固定清單選（`automation.DO_MENU`），伺服器端驗證並夾住所有數值。存好的流程（key `c<id>`）可被規則選用、可手動執行；刪除流程時用到它的規則會自動停用。
- 習慣學習（`habits.py`）：從近 28 天紀錄找「同一時段 ≥ 3 天」的模式並建議規則——讀書（≥ 5 分鐘）常開始的時段 → 提前 10 分鐘提醒；M2 CO₂／溫度／濕度常超標的小時 → 提前半小時處理。附證據（幾天、哪個時段），可「採用」（變成規則，由 Join 34 判斷）或「忽略」。目前真實資料不夠（讀書紀錄多是 Demo），卡片會照實說明。
- IoTtalk 方塊即時狀態：AutoEngine 用 IoTtalk 的 DF alias 把狀態寫在專案畫面的方塊名稱上，例如「Context-I_314833008｜CO₂ 409・待命」「RuleFired-O_314833008｜0/5 條成立」「FlowCommand-O_314833008｜執行中：…」。只在變化時送出、在背景執行緒送；讀方塊名稱的程式（重新綁定、專案快照）會去掉「｜」後面的狀態。
- 修正：專案快照原本會把 Bulb 每天換的名稱（b9bb.Bulb）當成差異；現在比對時改成「Bulb」。基準已重新存（只有 Bulb 名稱改變），比對結果 33 條 Join 與基準相同。
- 真實驗證（2026-11-28 05:55–06:05）：Dashboard 存自訂流程 → /api/action → bot → IoTtalk Join 35 → AutoEngine 跑 7/7 步（InfoHub 天氣經 IoTtalk 回報、Bulb 變色後還原白色）；規則選用自訂流程 → Join 34 判斷成立 → 自動執行 7/7 步（測試規則已刪）；alias 在 IoTtalk 上看到「執行中：自訂流程測試」→「待命」。
- 注意：05:00 平台重置後 Bulb 目前沒有綁定（專案快照看到 Bulb 方塊未綁定），請重新整理 Bulb 網頁後在 IoTtalk GUI 點一下 Bulb 方塊。
- 測試：離線 29/29 PASS（新增 test_habits；test_automation、test_snapshot 擴充）。

## 2026-11-27 16:50 進階化：IoTtalk 3 輸入 Join、預測式規則、Discord 按鈕、專案快照比對、一句話建規則

- 參考：IoTtalk 手冊（Join 連線點寫 Python 函式）、GitHub 上的 IoTtalk 專案（IoTtalk_Bridge、IoTBot、iottalk-py），用 agent-reach 讀取。
- Join 37（新）：M2 溫度＋濕度＋CO₂ → Join 函式 `comfort_314833008`（fn 1001，氣象署溫濕指數＋CO₂ 扣分）→ WeatherReceiver。實測輸出 100（溫濕指數 25.3、CO₂ 424）；參數順序用數值驗證過。
- 預測式規則：AutoEngine 情境加入舒適度、CO₂ 趨勢（ppm／10 分）、30 分鐘後預測（最小平方法）、6 小時 z-score；新預設規則「CO₂ 預測 30 分後超標」（啟用）、「室內不舒適」（停用）。預設規則依版本加入，刪掉的不會再出現。
- Discord 按鈕：規則觸發的通知附「停止這次流程／暫停此規則 1 小時／停用此規則」。實測：在 #iottalk 按「停用此規則」→ bot → IoTtalk Join 35 → AutoEngine 停用並回覆。Dashboard 也有「暫停 1 小時」。
- IoTtalk 專案快照：`iottalk_snapshot.py` 把所有裝置方塊、Join、輸入順序、函式原始碼（雜湊）存成 `iottalk/project_baseline.json`（進 Git，不含密碼）；watchdog 每天 05:20 比對，有差異才發 Discord；Dashboard IoTtalk 分頁可「立即比對」（約 1 分鐘）。目前 33 條 Join 與基準相同。
- 一句話建規則：例「如果早上7點到9點會下雨就提醒我帶傘」。規則式解析（不用 LLM），看不懂的部分會說出來、不亂猜。Discord／Dashboard 文字指令 → bot → IoTtalk → AutoEngine 新增；Dashboard 自動化分頁「理解」會先填進表單讓你確認。實測通過（測試規則已刪）。
- 測試：離線 28/28 PASS（新增 test_snapshot，test_automation 擴充）。

## 2026-11-27 16:20 Dashboard 改用 React + Tailwind CSS，新增「設定」分頁

- 前端改寫：`web/app`（Vite 7、React 19、Tailwind CSS 4），`npm run build` 輸出到 `web/dist`，Flask 的 `/` 直接提供；舊版保留在 `/classic`。10 個分頁、所有按鈕與元件 id 不變（錄影腳本照用）。CSP 仍是 `script-src 'self'`（編譯後只有一個外部 module，沒有內嵌 script、沒有 eval）。
- 新分頁「設定」：住家地區（縣市＋鄉鎮下拉）、回家車次、常搭公車、安靜時段、專注／休息音樂；存在本機 `settings.json`（不進 Git），後端逐項驗證，所有服務下次讀取就生效、不用重啟。主題（跟隨系統／淺色／深色）與動態效果開關存在瀏覽器。
- 程式讀設定的地方改成 `settings.get()`：info（住家地區，換地點會刷新 10 分鐘快取）、automation（車次、公車）、scenes（安靜時段、專注／休息音樂）。
- 改前端後：`cd webpp`、`npm run build`（不用重啟 Dashboard，重新整理頁面即可）。
- 測試：離線 27/27 PASS（新增 test_settings）；10 個分頁實際畫面逐一檢查；設定頁實際存檔成功。

## 2026-11-27 15:45 AutoEngine：主動情境規則（IoTtalk 判斷）＋多步驟自動化流程

- 新 IoTtalk 裝置 AutoEngine（DM 324，DF 803–806，Join 34/35/36），已綁定，DA 由 start_all 管理（`auto`）。
- 主動規則：每 15 秒把情境快照（M2、降雨、戶外溫度、時間、星期、計時模式、CPU／RAM／離開時間／前景程式、選配公車到站）連同啟用的規則送 Context-I；Join 34 的 IDF 函式 `autorules_314833008`（fn 1000）在 IoTtalk 伺服器判斷哪些規則成立，經 RuleFired-O 回來；由不成立變成立時觸發（每條有冷卻時間），執行該規則的流程。
- 多步驟流程：demo、ping、leave（下班）、morning（早安）、deepwork（深度專注）、air（通風）、rain_alert（帶傘）、cpu_hot。步驟種類：Discord 訊息、Windows 通知、裝置指令（等 IoTtalk 回應，逾時重試一次）、等待、等到條件成立、等裝置事件、Bulb 顏色（可記住／還原）、亮度漸變；每步可加條件。
- 入口：Dashboard 新分頁「自動化」（規則清單即時顯示 IoTtalk 判斷結果、下拉式規則編輯器、目前情境、流程執行與逐步進度）、Discord `/scene name:leave` 等（併入 /scene，指令數仍 100）。
- 實測：demo 流程 11 步全部 ✓（天氣經 InfoHub、計時經 SmartTimer、study_done 事件、Bulb 青色→亮度 30%→還原白色，燈光事件都經 Join 36 回來）；Dashboard 新增規則「時間 ≥ 00:00 → 規則測試」→ IoTtalk 判斷成立 → 自動執行並貼 Discord（測試規則已刪）。
- 未實測：Discord `/scene` 流程選項（與 Dashboard 走同一條 IoTtalk 路徑）；leave、morning、deepwork、air 的完整真實觸發（air 需 CO₂ > 1000）。
- 選配設定：`.env` 的 `AUTO_TRAIN`（例：臺北 桃園，給「下班」流程查車次）、`AUTO_BUS`（例：臺北市 307 捷運西門站，給規則用「公車到站」）。
- 測試：離線 26/26 PASS（新增 test_automation）。

## 2026-11-27 14:10 IoTtalk 即時檢視、Simulation 示範、按鈕與下拉選單

- Dashboard 新分頁「IoTtalk」：專案真實接線圖（從 IoTtalk 讀，正在傳資料的 Join 會動）、Bulb 實際收到的顏色（Monitor）、Join 即時數值、Simulation 示範按鈕。
- Simulation：class.iottalk.tw 只模擬「沒綁定」的方塊，所以新增永遠不綁定的 SimPanel（Join 32 → Bulb、Join 33 → 降雨判斷）。實測：3 個隨機顏色送到 Bulb，降雨 80% 觸發模擬提醒（Discord 有 🧪 標示），結束後真實顏色恢復。
- 按鈕、輸入框、下拉選單重新設計；車站、幣別、股票、區、分鐘等都有下拉清單（可選也可打字）。
- 測試：離線 25/25 PASS（新增 test_iottalk_live）。

## 2026-11-27 05:25 IoTtalk 端運算：數值 IDF、IDF 函式、多輸入 Join 函式

- InfoHub 新增 `RainProb-I`（int）與 `OutdoorTemp-I`（float），地點 `.env` 的 `INFO_HOME`（預設臺北市中正區）。
- Join 30（IDF 函式）：降雨機率 ≥60% 判定 RainAlert → WeatherReceiver → Discord 提醒（每 3 小時最多一次）。
- Join 31（多輸入 Join 函式）：M2 溫度 − 氣象署溫度。實測 +5.6°C（24.59 − 19.0）。Join 5/6/7 未變。
- 金鑰：讀 openweatherapi.txt（CWA）、Client Id.txt／Client Secret.txt（TDX），這些檔已加入 .gitignore。真金鑰實測：鄉鎮天氣、地震、臺鐵、高鐵、公車都正常。
- 05:00 IoTtalk 重置後專案被停止、綁定全掉：已重綁、Bulb 改為 b9bb.Bulb、專案已開啟；rebind 之後會自動開啟停止的專案。
- 測試：離線 24/24 PASS。

## 2026-11-27 04:20 InfoHub：天氣、匯率、新聞、臺鐵／高鐵／公車

- 新 IoTtalk 裝置 InfoHub（DM 322，DF 799/800，Join 28/29），已綁定，真實 E2E 通過（1–2.6 秒來回）。
- Discord `/info`（第 100 個指令，已達上限）；Dashboard 新分頁「資訊」。
- 等使用者：註冊 CWA 與 TDX 免費金鑰填進 .env（CWA_API_KEY、TDX_CLIENT_ID、TDX_CLIENT_SECRET），之後 `py start_all.py stop`、`py start_all.py`。沒填前：天氣用 Open-Meteo（只到縣市），地震與時刻表會提示需要金鑰。
- 填好金鑰後要做的驗收：/info weather 臺北市大安區、/info quake、/info train 臺北 新竹、/info hsr 臺北 左營、/info bus 臺北市 307（CWA 鄉鎮 JSON 格式已用兩種寫法測過，但未用真金鑰實測）。
- 測試：離線 24/24 PASS。

## 2026-11-27 03:15 卡片間距、網頁安全、有旁白的全功能錄影

- 版面：卡片之間有間距（隨螢幕 0.6–1.4 rem）、圓角、陰影、頂部橘色線開機時畫出、滑過浮起；總覽數值卡也分開。
- 網頁安全（參考 OWASP 做法）：
  - CSP 禁止 inline script（79 個 onclick 改成 data-act／data-do，由 main.js 統一處理）、防 iframe 嵌入、nosniff、no-referrer。
  - 防 DNS rebinding：只接受本機 Host；防 CSRF：外站 Origin 的 POST 拒絕，POST 必須是 JSON；請求上限 1 MB。
  - SQL 全部用 ? 參數；新測試 `tests/test_dashboard_security.py` 證明 `'); DROP TABLE todos; --` 只會被當成文字存起來。
- 旁白：`tools/narrate.py` 用本機 Qwen3-TTS（.venv-qwen、GPU、離線、內建 vivian 聲線，不仿任何真人）每句字幕產生一段語音；錄影時等上一句說完才換下一句字幕，影音同步（抽查 5:37 字幕與語音同時出現）。
- 影片 `docs/SmartLife_Desktop_Demo.mp4`：8 分 46 秒，1920×900，H.264＋AAC 旁白 44 句。錄完已確認：pc_test 清空、Demo 待辦 0 筆、Bulb 綁定還原（rebind 試跑：無需重綁）。
- 測試：離線 23/23 PASS（pose 用 .venv-pose），1920／1280／390 寬 console 0 錯誤（含 CSP）、無水平捲動。

## 2026-11-26 18:40 Dashboard 模組化、依螢幕比例縮放、全功能錄影

- 模組化：`web/static/js/`（core、tabs、pet、fx、main，每個分頁一個 `cards/*.js`，各自 `render(s)`）與 `web/static/css/`（tokens、base、layout、components、motion）。舊的 dashboard.js／dashboard.css 已刪除。新增分頁：寫一個 `cards/名稱.js`，在 main.js 的 CARDS 加一行。
- 比例：全部用 rem，根字級隨螢幕寬度（1280 → 13px、1920 → 15px、2560 → 18.6px，上限 22px）；欄寬用 fr 比例。QA：1280、1920、2560、390 寬，6 個分頁 console 0 錯誤、無水平捲動、桌面寬度剛好填滿。
- 動態：開機序列、背景格線資料封包（送出命令或新 IoTtalk 事件時爆發）、數字滾動到新值、泡泡打字機、CPU／記憶體環形儀表、計時剩餘條、走勢線描繪、長條長出、按鈕漣漪、游標光、分頁依方向滑入。系統「減少動態」時全部停止。
- 修正：SVG 圖表被卡片壓成 10px；數值掃光動畫結束後殘留；桌寵泡泡文字超出框 12px；行情清單價格清空再回來會當掉；字幕截斷切壞 emoji。
- 桌寵已重啟（watchdog 自動重開，確認只有一隻），字幕實測正常（「✨ 獅子座 今日運勢」「C: 已用 87%，剩 120.4 GB」）。
- 技能：依 codelove 文章，安裝官方 `frontend-design`（anthropics/skills）到 `.claude/skills/`。文章的 `npx @talisikai/claude-skills` 是第三方套件，未安裝。
- `iottalk_rebind.py --bulb 名稱`：把 Bulb 方塊綁到指定 Bulb 網頁（只接受完全相同名稱）。實測：Dashboard 變藍、變白，無頭 Bulb 網頁跟著變色，之後還原綁定 9163.Bulb。
- 錄影 `docs/SmartLife_Desktop_Demo.mp4`（8 分 29 秒，1920×900）：左 Dashboard 全功能；右上是錄影程式自己開的真實 IoTtalk Bulb 網頁（錄影時綁定，錄完還原 9163.Bulb）＋助理卡（與桌寵同一角色與字幕）；右下 Discord 訊息紀錄。刪除只在 pc_test（先放 2 組 ≥1 MB 測試複本：找到 2 個重複檔、移到回收筒、清空釋放 6 MB），視窗只動兩個測試視窗，Spotify 與系統音量只讀，Demo 待辦最後刪除。
- 錄影過程的問題：前 3 次結尾跑了真的「睡前模式」，它會 30 秒後關螢幕（18:23、18:34、18:45 各一次）；已改成只預覽。桌寵改用 Dashboard 助理卡入鏡：直接擷取桌面時，透明的桌寵背後會露出使用者正在用的視窗。
- 測試：離線 21/21 PASS；JS 模組語法檢查通過。
- 需要本人示範（影片未含）：Discord 指令畫面、鎖定電腦、關螢幕、關閉程式（confirm）、Spotify 換歌與調音量、睡前模式（會關螢幕）、Webcam 姿態、真的清理 C 槽。
- 注意：Chrome 目前沒開，9163.Bulb 網頁不在線。要看實體燈泡：開 https://class.iottalk.tw/da/Bulb/ ，記下標題的名稱，執行 `py iottalk_rebind.py --bulb 那個名稱`。

## 2026-11-26 15:45 Dashboard 吃滿螢幕＋動態效果、桌寵字幕

- 吃滿螢幕：桌面寬度（≥1200px）每個分頁固定網格，剛好填滿導覽列以下的整個視窗，長內容在卡片內捲動；700–1199px 兩欄、手機一欄。修正：body 改 flex 後導覽列被壓成 1px（overflow 元素 flex shrink），內容蓋住分頁按鈕；#overview 錨點讓瀏覽器自動捲動 → 改用 #/overview 路由。
- 動態效果（系統「減少動態」時全部關閉）：分頁切換卡片依序浮現、底線滑動、數值變動閃爍與掃光、價格漲綠跌紅、Bulb 依顏色發光呼吸、電源燈呼吸、有新事件時 IoTtalk 資料流箭頭跑光點、桌寵跳一下、新紀錄滑入、按鈕按壓縮放、提示訊息滑入。
- 總覽的 Discord 卡改列最新 12 則。
- 桌寵字幕：原本直接顯示原始裝置回覆（括號說明、網址、被截斷），尾巴與框分離。改為 subtitle()：只取第一句、去括號與網址、最多 40 字；打字機逐字出現；圓角泡泡、尾巴對準角色頭頂。test_pet 新增字幕測試 PASS。
- QA：Playwright 1920×1080 與 390 寬度 6 個分頁 console 0 錯誤、無水平捲動、方向鍵切換正常。

## 2026-11-26 15:33 SmartScene、LifeAnalytics、Discord 紀錄、Dashboard 重構、含真實 Bulb 的錄影

- 參考文章（codelove.tw「前端開發必裝 Skill 清單」）：內容是 Claude Code 前端 Skills。採用的重點：先定設計理念、不用 Inter／Roboto 與紫色漸層、所有外來文字跳脫（XSS）、長函式拆分、每張卡片要有載入／空狀態／錯誤狀態與 ARIA／鍵盤操作、測試分正常／邊界／異常。
- Dashboard 重構：6 個分頁（總覽、生活、電腦、娛樂、行情、紀錄），CSS／JS 拆到 `web/static/`，每張卡片一個 render 函式（單卡出錯不影響其他），ARIA tablist 鍵盤切換、#hash 與 localStorage 記住分頁、連線中斷橫幅、手機寬度無水平捲動。QA：Playwright 桌面 1440 與手機 390 兩種寬度、6 個分頁，console 0 錯誤。修正：M2 函式名 `history` 蓋掉 `window.history`；`[hidden]` 被 `display:block` 覆蓋。
- Discord 訊息紀錄 `discord_log.py`：包住 `Messageable.send`，bot 每則實際貼到頻道的訊息（含附圖檔名）存 SQLite，Dashboard「紀錄」分頁與總覽顯示。
- SceneController（新 IoTtalk 裝置，Join 26/27）`scene.py`：讀書、實驗、會議、遊戲、休息、睡前六種情境＋coding／research 工作區（開啟允許清單程式並排列視窗，不關閉）。真實 E2E：讀書情境 → SmartTimer 讀書 25 分、Bulb 藍、音量 30、縮小聊天視窗、開 VS Code、Windows 通知全部 ✓；休息情境還原；工作區用兩個測試視窗排成左右各半（0,0,960,516／960,0,960,516）。測完音量還原 50%、計時停止。
- LifeAnalytics `life.py`：時間分類（開發／瀏覽器／溝通／文書／娛樂／其他）與 7 天堆疊圖 `/life`；Defender 狀態（Get-MpComputerStatus，只讀）併入 `/health`。
- SmartPet：CPU ≥ 85% 顯示流汗（hot），連續使用提醒時顯示該休息（tired），Dashboard 與桌寵同步。
- Discord 斜線指令達 100 上限導致 bot 起不來：移除 `/scenes`（改用 `/scene preview`）與 `/defender`（併入 `/health`），現在 99 個。
- 測試：離線 21/21（新增 test_scene、test_discord_log，已加入 CI），真實端到端 `tools/full_e2e.py` 40/40 PASS。
- 錄影 `docs/SmartLife_Desktop_Demo.mp4`（5 分 16 秒，1920×900）：左 Dashboard（headless Edge）、右上是使用者 Chrome 裡真實的 IoTtalk Bulb 網頁（ffmpeg 只擷取燈泡區域，錄影期間把該視窗設為最上層，錄完還原）、右下是 Discord 訊息紀錄。第一次錄影時 bring-to-front 用了 SW_RESTORE 讓最大化的 Chrome 縮小、擷取位置跑掉，已改成只還原最小化的視窗、重新最大化後重錄。Bulb 網頁在背景分頁時 Chrome 會暫停更新，錄影時必須是前景分頁。
- 報告 `docs/SmartLife_Desktop_功能測試報告.docx` 更新為 22 頁（新增 SmartScene、LifeAnalytics、Dashboard 重構與 Discord 紀錄章節與截圖）。

## 2026-11-26 14:39 股市、幣安全市場、全功能測試、錄影、報告

- MarketWatch 加股市：`/stock`（預設台積電 2330；台股上市 .TW、上櫃自動改 .TWO、美股代號；中文名稱取自 TWSE MIS）、`/stock_history`（1–365 天走勢圖）、`/stock_watch`（每分鐘記錄）、`/stock_alert`（漲破／跌破）。資料：Yahoo Finance chart 公開端點，免金鑰。
- 幣安全市場：`/crypto_all`（USDT 交易對，排除穩定幣與槓桿代幣；成交額前 15、漲跌幅前 5，成交額 500 萬 USDT 以上才列入漲跌排行）；`/crypto symbol` 任何幣，預設 BTC。
- Dashboard 行情卡：全市場排行、股價／30 天走勢／追蹤股票、警示可選幣或股。
- MusicPlayer 狀態加入 Dashboard 白名單（`music status`）。
- 全功能測試：
  - 離線 19/19 PASS（`evidence/desktop_e2e/offline.md`）。
  - 真實端到端 `tools/full_e2e.py`：33/33 PASS（`evidence/desktop_e2e/results.md`），涵蓋 Bulb、M2、SmartTimer、MusicPlayer、PC Monitor、Desktop、FunHub、MarketWatch；每項都檢查 IoTtalk received 與 Discord notified。第一次 29/33 是測試程式等待太短（事件其實都已送達）和 music status 未在白名單，修正後全過。
- 錄影：`docs/SmartLife_Desktop_Demo.mp4`（4 分 25 秒、7.5 MB，中文字幕），新增行情段落；事件紀錄中的資料夾清單與開機程式清單自動模糊；卡片截圖前隱藏字幕。
- 截圖：`evidence/desktop_shots/`（IoTtalk Project、Dashboard 各卡片、塔羅／梗圖／扭蛋／走勢圖）。
- 報告：`docs/SmartLife_Desktop_功能測試報告.docx`（20 頁：摘要、架構與 IoTtalk 接線表、7 個模組功能介紹＋截圖、離線與端到端測試表、安全與隱私、限制），由 `tools/make_desktop_report.py` 產生；資料夾與開機程式清單在報告中省略。
- 需使用者另外錄：Discord 指令畫面、實體 Bulb 網頁變色、Spotify 聲音、Windows 通知彈出、選配 Webcam。

## 2026-11-26 14:04 MarketWatch：幣安行情查詢、紀錄、警示

來源：組員提到之前天候作業改做「幣安 API＋查詢、紀錄、警示，前端 LINE Bot」，程式碼沒留。依使用者選擇整合進 SmartLife，前端用 Discord 與 Dashboard（不用 LINE）。

- IoTtalk（Browser MCP，classgui，逐步讀回驗證）：DF `MarketEvent-I_314833008`（IDF string，795）、`MarketRequest-O_314833008`（ODF string，796），DM `MarketWatch_314833008`（320）；`marketwatch314833008` 註冊後自動綁定；Join 24 TimerCommand-I → MarketRequest-O、Join 25 MarketEvent-I → TimerNotify-O。其他 Join 未改動。
- `market.py`（DA `marketwatch314833008\`，start_all 服務 market，watchdog ping、自動重新綁定清單已加入）：
  - 查詢 `/crypto`：價格、24h 漲跌、高低、成交額。
  - 走勢 `/crypto_history`：1–168 小時 K 線收盤價，Pillow 畫圖附檔。
  - 紀錄：每 60 秒把追蹤清單（預設 BTC、ETH，`/crypto_watch` 增減）寫進 SQLite `market_prices`，保留 30 天。
  - 警示 `/crypto_alert`：漲破／跌破觸發一次（`market_alerts`），另有一小時內漲跌超過 `MARKET_MOVE_PCT`（3%）提醒，每小時最多一次；觸發時 Discord＋Windows 通知（scenes → PCAgent notify）。
  - 只用幣安公開行情 API，不需要帳號或金鑰，不下單。所有回覆註明「僅供參考，非投資建議」。
- Dashboard 12 行情卡：追蹤清單價格（每分鐘經 IoTtalk 心跳更新）、查價、24 小時走勢圖、加入追蹤、設定／列出警示。
- 測試：test_market（API 模擬；交易對正規化、警示只觸發一次、大漲大跌冷卻、刪除、走勢圖、白名單）PASS，加入 CI。
- 真實 E2E PASS（Dashboard → Join 24 → MarketWatch → Join 25 → Discord，約 4–5 秒，全部 received／notified = 1）：BTC、ETH 查價、BTC 24 小時走勢圖、追蹤 SOL、設定／列出／刪除警示；設定「BTC 跌破 1,000,000」後下一次取樣真的觸發 🚨 並跳 Windows 通知；Dashboard 顯示 BTC／ETH／SOL 即時價格。
- NOT_RUN：一小時漲跌超過 3% 的真實觸發（要等行情真的大動）。

## 2026-11-26 12:56 Demo 錄影

- `docs/SmartLife_Desktop_Demo.mp4`（3 分鐘、1440×900、5 MB），由 `tools/record_demo.py` 產生：Playwright 開一個獨立的 headless Edge，只顯示 IoTtalk Project 頁與本機 Dashboard，字幕畫在頁面內。所以不會錄到瀏覽器分頁、書籤、Windows 通知、Discord、LINE 等其他視窗。
- 專案密碼：程式從 pass.txt 讀取，輸入時整頁遮蔽，輸入框是密碼型；登入失敗就中止並丟棄影片（第一次因為選專案後沒等對話框就緒而失敗，已檢查失敗畫面沒有顯示密碼，影片已刪除重錄）。
- 內容（全部是真實操作，經 IoTtalk）：IoTtalk Project 全部 Join（標出 pcagent、funhub、Join 22/23）→ Dashboard 總覽 → Bulb 換藍色 → M2 → SmartTimer 休息（Bulb 變綠）、暫停、停止 → PC Monitor、網路、系統體檢 → Spotify 正在播放、下一首 → 清理預覽 → 三張塔羅 → 幸運色 → Bulb → 梗圖 → 模擬讀書完成發券（字幕標明「模擬」）→ 單抽 → 每日問答 → 燈光還原白色。
- 畫面中仍會出現的個人資訊：Dashboard 的電腦使用時間（各程式分鐘數）、很久沒用的程式清單、待辦「完成期末報告」、Spotify 歌名。沒有帳號、密碼、檔名、聊天內容或位置。
- 重錄：`.venv-docs\Scripts\python.exe tools\record_demo.py`（每次會讓 Spotify 跳下一首、用掉 1 張模擬抽卡券）。
- 需要使用者另外錄（Agent 不能或不該錄）：Discord 斜線指令與回覆、實體 Bulb 網頁變色、Spotify 實際聲音、Windows 通知彈出、Webcam 姿態（選配）。

## 2026-11-26 12:41 Dashboard 第 5 階段＋每日問答＋真實 Spotify

- 真實 Spotify PASS（使用者正在播放）：`media status` → Billie Eilish - lovely；`media next` → Hidden Citizens - Raise Your Flag；再查狀態一致。路徑 Dashboard → IoTtalk → PCAgent → Windows 媒體工作階段。
- Dashboard（`web/dashboard.html`、`dashboard.py`）：
  - 10 桌面控制：Spotify ⏮ ⏯ ⏭／正在播放／開啟 Spotify、系統音量與靜音、專注模式／還原、分心上限、允許清單開程式、清理預覽（pip、Temp、回收筒、下載重複檔；只預覽）、資料夾切換與列出。
  - 11 FunHub：每日塔羅（Bulb）、三張牌、幸運色、貓咪、星座、梗圖、單抽／十連／收藏（顯示券數與保底）、每日問答 A–D；顯示最新一張 FunHub 圖片（`/fun_out/<檔名>.png`，只服務該資料夾的 png，路徑穿越回 404）。
  - PC 卡加網路速度、網路與開機啟動按鈕；裝置活動改列 FunHub，移除 GPS／語音；移除 GPS 地圖卡與 Leaflet。
- FunHub 每日問答：`/quiz`、`/quiz_answer`（Open Trivia DB，免金鑰，英文題目；一天一題、一次作答、累計答對率與連續天數）。
- 測試：test_funhub（問答快取一整天、只能答一次、計分）、test_dashboard、test_assistant PASS。真實：Dashboard 按鈕「正在播放」「網路」「每日塔羅」實際點擊，3 則都經 IoTtalk 回到事件紀錄 PASS；問答出題與作答經 IoTtalk PASS（測試作答後已重設今天的題目給你玩）。

## 2026-11-26 12:26 FunHub：塔羅、星座、幸運色、梗圖、學習扭蛋

- IoTtalk（Browser MCP 操作 classgui，每步都讀回驗證）：
  - DF `FunResult-I_314833008`（IDF string，df_id 793）、`FunRequest-O_314833008`（ODF string，df_id 794），與 PCAgent 的 DF 同格式（Other、string、1 參數）。
  - DM `FunHub_314833008`（dm_id 319），加入 SmartLife_314833008 Project，`funhub314833008` 註冊後自動綁定。
  - Join 22 TimerCommand-I → FunRequest-O、Join 23 FunResult-I → TimerNotify-O（sample、x1）。其他 Join 未改動。
  - DA：`funhub314833008\`（DAI／DAN／csmapi 與 PCAgent 相同，SA.py 新 UUID），`start_all` 新增服務 funhub；watchdog 健康 ping 加入 fun；自動重新綁定清單加入 funhub。
- `funhub.py`：
  - `/tarot daily|three`：78 張牌（22 張大牌各有正逆位解釋、56 張小牌依花色與牌階），每日一張固定、三張牌過去／現在／未來，Pillow 自繪牌卡（不使用他人牌圖）；每日牌可讓 Bulb 變成代表色。
  - `/horoscope`、`/horoscope_set`：只給科技紫微網官方連結（轉載需書面同意，不擷取內文）＋SmartLife 自製娛樂小卡（幸運色、數字、讀書運、建議，同一天固定）。
  - `/lucky_color`：幸運色經 IoTtalk 改 Bulb。
  - `/meme top bottom preset`：Pillow 繪製；可放自己有授權的模板到 `meme_templates\`；PC Monitor 的 CPU 吃滿事件會自動產生「我的電腦正在渡劫」梗圖（`FUN_CPU_MEME`）。
  - `/gacha 1|10`、`/gacha_bag`：每完成一次讀書計時得 1 張券（SmartTimer 事件 → IoTtalk → Bot → IoTtalk → FunHub）；機率與保底仿常見抽卡規則（5★ 0.6%、74 抽起提高、90 抽保底；4★ 每 10 抽保底）；卡片是原創讀書主題，可用 `gacha_pool.json` 換成自己的卡池。
  - `/cat`：TheCatAPI（免金鑰）。
  - 圖片只在本機 `fun_out\` 產生，由 Bot 附檔；IoTtalk 只傳 JSON。
- `smart_timer`：事件的 `light` 支援 `[r, g, b]`（原本只有具名情境色）。
- 修正：`/meme` 的 preset 選項原本有空字串，Discord 拒絕同步指令，Bot 12:15–12:23 反覆重啟後被監控停用（約 8 分鐘 Discord 無回應）；改為 `none` 後恢復，83 個指令同步成功。

測試：
- 離線：test_funhub（78 張不重複、每日牌固定、三張牌圖、星座連結與固定小卡、梗圖、無券不能抽、90 抽保底與 10 抽 4★、白名單不允許 Dashboard 送 reward）、test_dashboard（讀書完成會送 reward）、test_pctools、test_smart_timer、test_assistant PASS。
- 真實 E2E（Dashboard → IoTtalk Join 22 → FunHub → Join 23 → Discord）：三張牌（附圖）、星座、梗圖（附圖）、單抽（附圖）、讀書獎勵券、背包、貓咪、幸運色，10 則事件全部 received／notified = 1 PASS，約 1–3 秒。
- 每日塔羅 bulb：抽到魔術師 → bulb_state [200,60,60] → DiscordBridge → IoTtalk → Bulb 網頁實際顯示 rgb(198,59,59) PASS。
- NOT_RUN：讀書計時真的結束時自動發券（離線測試 PASS，獎勵路徑本身已真實驗證）；CPU 吃滿自動梗圖。

未採用：
- 星鐵角色卡池：不直接用《崩壞：星穹鐵道》的角色名稱與美術；規則仿抽卡保底，卡片原創，使用者可自行放 `gacha_pool.json`。
- 用你的 email／密碼註冊第三方 API：這次用到的服務（TheCatAPI、科技紫微網連結）都不需要帳號，所以沒有註冊任何帳號。

## 2026-11-26 12:08 Desktop Controller：Spotify 背景控制、音量、通知、開程式、關閉前截圖、網路、資料夾瀏覽

- `desktop.py`（PCAgent 經 IoTtalk 執行）：
  - `/pc_media action app`：Windows 媒體工作階段（winrt GlobalSystemMediaTransportControls）控制背景播放，預設 Spotify；不用 Spotify Web API、不模擬按鍵。
  - `/pc_volume`：系統主音量（pycaw）。
  - Windows 通知：取代已停用的 TTS。情境提醒（`scenes.say`）改送 `notify` 給 PCAgent，經 IoTtalk 顯示 Windows 通知；安靜時段 23–7 不跳。
  - `/pc_open`：只開 `PC_LAUNCH` 允許清單（spotify、notepad、calculator、explorer、vscode、edge、taskmgr）。
  - 關閉前截圖：`/pc_close` 與分心上限關分頁前，用 PrintWindow 擷取該視窗存到 `closed_snapshots\`（保留 50 張、不上傳、已加入 .gitignore）。
- `pc.py`：網路速度（每 5 秒取樣）放進 `/pc` 與 Dashboard 心跳；`/pc_net` 列出連線最多的程式。
- `pctools.py`：`/pc_ls`、`/pc_cd`（只讀，目前資料夾存在 kv `pc_cwd`）；`/pc_downloads here:True` 改掃目前資料夾。
- 停用服務：triplogger、phonegps、voiceassistant、qwen（Qwen TTS 原本常駐約 400 MB 記憶體）；watchdog 不再 ping voice；`/voice_*` 指令不註冊，改用 `/ask` 文字指令。
- 新套件（Python 3.13 相容，已安裝並釘版本、只在 Windows 安裝）：pycaw 20260927、comtypes 1.5.0、winrt-runtime 4.2.1、winrt-Windows.Media.Control、winrt-Windows.Foundation。

測試：
- 離線：test_pctools（含 desktop 選擇邏輯、白名單、ls/cd）、test_pc、test_assistant、test_dashboard（情境改為 pc notify）、test_watchdog、test_smart_timer、test_health、test_summary PASS。
- 真實 E2E（Dashboard → IoTtalk → PCAgent → Discord，1–3 秒）PASS：
  - 媒體：自建測試播放器（Windows MediaPlayer，標題 smartlife-test-audio，音量 5%）status → pause → play → pause 皆正確；Spotify 未開時回報找不到工作階段。**沒有動使用者的 Spotify 或 Edge**。
  - 音量 100 → 99 → 100（還原）。
  - `/pc_net`、`/pc`（含網路）、`/pc_open calculator`（開啟後由測試程式截圖並關閉）。
  - 通知：PCAgent 經 IoTtalk 收到 notify 並執行（`[PC Command] notify ->`，靜默 ack）；PowerShell toast 回傳成功。
  - `/pc_cd pc_test` → `/pc_cd ..` → `/pc_ls pc_test`。
  - 截圖：測試分頁、小算盤關閉前截圖內容正確（PrintWindow 可擷取 Edge 與 UWP 視窗）。
- NOT_RUN：真實 Spotify（電腦上 Spotify 沒在執行）；真人分心超過上限時的自動關分頁。

## 2026-11-26 11:35 電腦工具：清理、分心上限、讀書工作區、下載整理、開機啟動

新模組 `pctools.py`（PCAgent 透過 IoTtalk 執行，`pc.execute` 轉交）。原則：會改變電腦的動作一律先預覽，要 confirm 才做；Dashboard／語音／LLM 只能預覽或動測試資料夾 `pc_test/`，真正刪除只能用 Discord 斜線指令加 `confirm:True`。

- `/pc_clean target:[pip|temp|recycle|test] confirm`：預覽大小；confirm 才清（pip cache purge／Temp 中超過 1 天沒動的檔案，略過使用中的與 Temp\claude／清空資源回收筒）。
- `/pc_limit`：分心網站每日上限 `PC_DISTRACT_LIMIT`（預設 30 分）；PCAgent 每分鐘檢查，超過時每天提醒一次；`PC_LIMIT_ACTION=close_tab` 時，若那個分頁正在最前面就送 Ctrl+W 關掉（送鍵前再確認一次前景視窗）。預設只提醒。
- `/pc_focus on|off`：最小化 `PC_FOCUS_HIDE`（Discord、LINE、Steam、Telegram…）的視窗，不關閉；off 只還原它自己最小化的視窗。
- `/pc_downloads confirm`：下載資料夾重複檔（大小＋SHA-256，保留最舊一份）與超過 30 天的安裝檔；confirm 把重複檔移到資源回收筒（可還原）。
- `/pc_startup`：開機自動啟動清單（登錄 Run 機碼＋啟動資料夾），只列出。

測試：
- test_pctools（預覽不刪、沙盒確認刪除、Temp 年齡與略過、上限每天一次、視窗比對、重複檔判定、白名單擋掉真刪除）、test_pc、test_assistant PASS。
- 真實 E2E 經 IoTtalk（Dashboard → IoTtalk → PCAgent → Discord），全部約 2 秒回應 PASS：
  - 複製一份 17 MB PDF 三份到 `pc_test/`：`downloads test` 找到 2 個重複檔 → `test:confirm` 移到資源回收筒（回收筒項目 459 → 461）→ `clean test` 預覽 17 MB → `test:confirm` 釋放 17 MB。
  - 真實項目只預覽：pip 39.0 GB、Temp 5.6 GB、回收筒 49.3 GB、下載資料夾重複檔 30 個 95 MB；沒有刪除。
  - `limit`（bilibili 13/30 分）、`startup`（12 個）PASS。
  - `focus test`：開一個測試視窗 smartlife-test-window → 經 IoTtalk 最小化 → off 還原 PASS；Discord／LINE 沒有動。
  - 關分頁：Edge 開測試分頁 smartlife-test-tab → `close_tab` 關閉 PASS；字詞不符時拒絕 PASS（本機直接呼叫，未經 IoTtalk；真人超過 30 分的自動觸發 NOT_RUN）。
- NOT_RUN：真的清 pip／Temp／回收筒、真的移動下載資料夾重複檔（等你決定）。

## 夜間開發總結（2026-11-25 23:00 → 2026-11-26 08:03）

共 39 個 commit，每一項都有離線測試，CI 全部綠燈（最後一次 commit 已確認）。08:03 狀態：15/15 服務執行中、監控 1 個、IoTtalk 正常、所有裝置已綁定。

**08:00 早安簡報：PASS**（08:00:27 由 PCAgent 自動產生，經 IoTtalk 送達 Discord，received／notified = 1，kv morning_day = 2026-11-26）。

做了什麼（全部真實經 IoTtalk 驗證，除非另外標示）：
- **PCAgent（電腦本身是 IoTtalk 裝置）**：狀態、今日使用、很久沒用的程式（依記憶體，可 /pc_close 正常關閉）、磁碟報告、CPU 吃滿提醒、連續使用 50 分鐘休息提醒、讀書中分心提醒與分心時間統計、記憶體／磁碟提醒、鎖定／關螢幕。
- **計時**：暫停／繼續（AGENTS.md 規格的 PAUSED 狀態）、離開座位自動暫停／回來繼續、番茄鐘循環 /pomodoro、睡前模式順便關螢幕。
- **報告**：每日總結 22:00、每週總結（週日）、專注分數、早安簡報 08:00、/health 系統體檢、Dashboard 今日卡片／一週使用圖／行程卡片、桌寵顯示番茄鐘與暫停。
- **可靠性**：IoTtalk 健康 ping（約 3 分鐘發現斷線）、分辨斷網與伺服器故障、**IoTtalk 05:00 重置後自動重新綁定**、告警合併與跨重啟、命令佇列塞車修正、資料庫每日備份、日誌輪替、只允許 1 個監控、開機自動啟動工具（未安裝）、安靜時段 23–7。
- **行事曆**：.ics／Google 日曆私密網址提醒與行程（等你填 .env）。

修掉的錯誤（多半是測試中自己發現）：CO₂ 誤報恢復、逾時命令誤報恢復、通知錨點誤報恢復、bot 重啟後不送恢復、命令佇列塞車、Dashboard 半夜念出回覆、/pc_close 可能關掉終端機、自動啟動腳本誤判自己、日誌被佔用。

NOT_RUN（需要你本人或需要時間）：/pc_lock、/pc_screen_off 實機；真人 50 分鐘休息提醒；真人分心提醒；22:00 每日總結與週日週總結自動送出；明天 05:00 自動重新綁定第一次真實觸發；真實 Google 日曆；重新開機自動啟動；完整 /sleep（會關燈、說話）。

需要你做的事：見上方「起床先看這裡」（C 槽空間、Bulb 每天要手動綁、選用的行事曆與自動啟動）。

## 夜間自動開發 backlog（2026-11-26 00:30 起，到 08:00 為止）

使用者要求：每輪做完就自己挑下一個電腦端功能、查資料、實作、測試、commit。不做語音；手機、雲端暫緩。
依序（做完打勾，可依新發現調整順序）：
- [x] （01:25 完成，見下方）IoTtalk 綁定健康檢查：各 DA 定期看 `__Ctl_O__` 是否有 SET_DF_STATUS；伺服器重置後「已註冊但未綁定」直接告警（今天 05:00 事件花了 18 小時才發現）。
- [x] （01:50 完成）磁碟清理建議（C: 已 90%）：列出 Downloads／Temp 裡大又舊的檔案、資源回收筒大小，只列不刪；/pc_disk。
- [x] （01:40 完成）每日總結 22:00：讀書時數、各程式使用時間、姿勢平均分數、M2 一天高低、未完成待辦 → 經 IoTtalk 到 Discord。
- [x] （01:56 完成，自動暫停計時未做：計時器沒有暫停狀態）睡前情境連動電腦：/sleep 時關螢幕（可設定），離開電腦時自動暫停專注計時（選配）。
- [x] （02:09 完成）Dashboard 一週電腦使用圖。
- [x] （02:22 完成）連續使用電腦休息提醒（不需鏡頭；參考 Stretchly：連續使用 50 分鐘提醒休息，閒置 5 分鐘算休息過）。
- [x] （02:35 完成）網路與 IoTtalk 伺服器連線品質：定期量 class.iottalk.tw 回應時間；分辨「本機斷網」和「IoTtalk 伺服器故障」，告警寫清楚是哪一種。
- [x] （03:01 完成）長時間吃滿 CPU 的程式提醒（例如卡住的程式持續 5 分鐘 > 80%），附 /pc_close 建議。
- [x] （03:13 完成）smartlife.db 每日自動備份（SQLite backup API，保留 7 份，存 backup\db\），/backup_status；資料庫損毀時可還原。
- [x] （03:29 完成）每週總結：週日 22:00 送一週版（專注總時數、每日電腦使用、姿勢趨勢、M2 一週高低、完成待辦數）。
- [x] （03:41 完成，等使用者填 .env）行事曆提醒：讀本機 .ics 或 .env 的 ICS 網址（Google 日曆私密網址），活動開始前 10 分鐘經 IoTtalk 提醒；網址不寫進程式或 GitHub。
- [x] （03:58 完成）SmartTimer 暫停／繼續（AGENTS.md 10.3 規格的 PAUSED 狀態，目前缺）：/pause、/resume，依 due_at 持久化剩餘時間；選配：PCAgent 偵測離開電腦時自動暫停、回來自動繼續（`PC_AUTO_PAUSE`）。
- [x] （04:10 完成）Dashboard 今明行程卡片（PCAgent 心跳帶 agenda）＋每日總結附上明天行程。
- [x] （04:23 完成）/health 一鍵總體檢：14 個服務狀態（supervisor）、IoTtalk 伺服器與各裝置 ping 往返、M2 新鮮度、磁碟、最近備份、目前告警 → 一則訊息（Demo 用）。
- [x] （04:38 完成）番茄鐘循環 /pomodoro rounds：讀書 → 休息 → 讀書… 自動接續 N 輪（第 4 輪後長休息），可 /stop 中斷；沿用 SmartTimer 與情境。
- [x] （04:55 完成，未安裝）開機自動啟動：tools\autostart.py install／remove（使用者「啟動」資料夾捷徑，不需系統管理員），登入後自動執行 start_all.py。預設不安裝，由使用者決定。
- [x] （05:13 完成）分心網站時間統計：前景視窗符合分心關鍵字時，只記「類別」分鐘數（youtube、bilibili…，不存標題），每日／每週總結與 /pc_usage 顯示。
- [x] （05:53 完成）桌寵顯示計時暫停與番茄鐘第幾輪（從 /api/state）。
- [x] （06:05 完成）每日專注分數：專注分鐘、分心分鐘、離開次數、姿勢平均 → 0–100 分與一句建議，附在每日總結。
- [x] （05:31 完成）**IoTtalk 每天 05:00 重置後自動重新綁定**：已抓到 classgui 的 API（connection_with_p_id_p_pwd → reload_data 取得各方塊 do_id → get_device_list → bind_device → restart_project）。watchdog 偵測到全部裝置 ping 失敗時，用 .env 的專案密碼自動綁回；Bulb 網頁仍需重新整理。
- [x] （06:18 完成）Dashboard「今日」卡片：專注分數、專注分鐘、分心分鐘、離開次數（來自 PCAgent 心跳，經 IoTtalk）。
- [x] （06:29 完成）夜間開發總結整理成一份給使用者看的「今天起床先看這裡」清單（需要使用者動手的項目集中列出）。
- [x] （06:44 完成）日誌輪替：logs\ 已 28 MB（weatherreceiver.log 14 MB、dashboard.log 5 MB）。start_all 啟動服務時，超過 5 MB 的日誌改名為 .1（保留 2 份）；Dashboard 關掉每 2 秒一筆的 HTTP 存取紀錄（只留警告）。
- [x] （07:11 完成）告警合併：同一輪 watchdog 有 3 個以上新告警（例如 05:00 伺服器重置時 5 台裝置同時不通）→ 合成一則「⚠️ N 個資料路徑同時中斷…」，恢復時也合成一則，避免 Discord 洗版。
- [x] （07:41 完成）早安簡報（`PC_MORNING_AT` 預設 08:00）：今天行程、未完成待辦、M2 現況、天氣預報（forecast.py）、昨天專注分數 → 經 IoTtalk 一則訊息；/morning 隨時查。
- [x] （07:27 完成）**命令佇列塞車**：TimerBridge IDF 只推「最舊的未確認命令」，某台裝置離線時它的命令會擋住其他裝置的命令，直到 120 秒逾時（實測：只停 3 台，VoiceAssistant 也被判定不通）。改成跟事件佇列一樣輪流推送（last_sent）。

## 2026-11-26 07:41 早安簡報（最新）

- `summary.morning()`：今天行程（有設定 CALENDAR_ICS 時）、未完成待辦、M2 站點現況（10 分鐘內的讀值，註明位置未確認）、Open-Meteo 今天預報、昨天專注分數。PCAgent 每天 `PC_MORNING_AT`（08:00）送一次（中午前、kv 記錄防重送），`/morning` 與 Dashboard 動作 `morning` 隨時查。
- 測試：test_summary（各段落、過期 M2 不列）PASS。真實：`/morning` 經 IoTtalk 送達 Discord PASS（☀️ 早安！11/26 簡報…毛毛雨 19–26 度…昨天專注分數 33）。08:00 自動送出 PASS（08:00:27，經 IoTtalk）。

## 2026-11-26 07:27 修正命令佇列塞車

- `smart_timer.next_command()`（TimerBridge IDF）原本永遠推「最舊的未確認命令」：某台裝置離線時，它的命令會擋住所有裝置的命令，直到 120 秒逾時。改成和事件佇列一樣輪流推送（`timer_commands.last_sent`，啟動時自動遷移）：沒送過的先送，再依上次送出時間輪流。
- 測試：test_smart_timer 新增輪流順序與確認後移除的檢查；test_music、test_split_host、test_gps、test_pose、test_watchdog、test_dashboard 等全部 PASS。
- 真實 E2E PASS：全部重啟（遷移）後只停 MusicPlayer，先排一個音樂命令、再排一個 PCAgent ping → PCAgent 1.5 秒就回應，音樂命令維持未確認（裝置確實離線）。修正前最壞要等 120 秒。

## 2026-11-26 07:11 告警合併＋告警狀態跨重啟

- `watchdog.messages()`：同一輪有 3 個以上資料路徑（M2、各裝置命令）同時中斷 → 一則「⚠️ N 個資料路徑同時中斷（…）。多半是 IoTtalk 伺服器重置…」；同時恢復也合成一則。CO₂、網路告警維持單獨訊息。
- 修正：bot 重啟後會忘記已發過的告警，所以「已恢復」永遠不會出現。現在已發出的告警存在 SQLite kv（`watchdog_active`），重啟後接續。
- 測試：test_watchdog（合併門檻、恢復合併、其他告警分開、狀態保存）PASS。真實 E2E：暫停 3 個本機 DA 程序（沒有動 IoTtalk 綁定）、ping 間隔暫設 60 秒 → Discord 只收到 1 則「4 個資料路徑同時中斷」（加 1 則自動綁定檢查：沒有需要）→ 關掉 bot、重新啟動監控 → 新的 bot 讀回狀態，送出 1 則「✅ 已恢復：4 個資料路徑…」PASS。原本這種情況會是 8 則以上。
- 測試中發現命令佇列塞車問題（見 backlog 優先項）。

## 2026-11-26 06:44 日誌輪替

- start_all.py：每個服務啟動前，若 `logs\<服務>.log` 超過 `LOG_MAX_MB`（5 MB）就改名為 .1（舊的 .1 變 .2，保留 2 份，更舊的刪掉）；監控啟動時也把所有沒被佔用的大日誌輪替一次。被執行中程式佔用的檔案（Windows 無法改名）跳過，等該服務下次啟動再輪替。
- Dashboard 關掉 werkzeug 的每次請求紀錄（網頁每 2 秒輪詢一次，原本一天約 4 萬行），只留警告與錯誤。
- 測試：tests\test_logs.py PASS（加入 CI；小檔不動、輪替順序、只留 2 份、不存在的檔案）。真實：重啟監控後輪替了舊的 weatherreceiver314833008_v2.out.log；重啟 Dashboard、WeatherReceiver 後 dashboard.log（5.4 MB）、weatherreceiver.log（14 MB）都變成 .1；新的 dashboard.log 10 秒內沒有新增任何 /api/state 行，網頁照常回應 200。之後每個服務的日誌最多約 15 MB。

## 2026-11-26 06:18 Dashboard 今日卡片

- `summary.today_card()`（分數、專注分鐘、分心分鐘、離開次數、建議）放進 PCAgent 每 60 秒的心跳（經 IoTtalk），`/api/state.today`；Dashboard「這台電腦」卡片最上方顯示「今日專注分數 34｜專注 2 分｜分心 0 分｜離開 1 次」與建議。
- 測試：test_summary（today_card）、test_dashboard（新欄位）PASS。真實：重啟後心跳經 IoTtalk 帶到 Dashboard，瀏覽器重新整理顯示正確、console 無錯誤 PASS。

## 2026-11-26 06:05 每日專注分數

- `summary.score()`：0–100 分＝專注時間（目標 `SUMMARY_FOCUS_GOAL` 120 分鐘，佔 50）＋分心網站（30 分鐘以上得 0，佔 25）＋姿勢平均（佔 25；當天沒有姿勢資料時其餘兩項按比例換算）。附一句針對最弱項的建議，90 分以上給鼓勵；也列出讀書中離開次數（PCAgent pc_away）。每日總結加「🎯 專注分數」，每週總結加平均與最高分。
- 公式刻意簡單、透明，不是醫學或心理評估。
- 測試：test_summary（滿分附近、無姿勢換算、分心扣分、姿勢最弱、沒資料不給分、格式）PASS。真實 E2E：`/daily_summary`、`/weekly_summary` 經 IoTtalk 送達，今天 34/100（只有 2 分鐘 Demo 專注）PASS。

## 2026-11-26 05:53 桌寵與 Dashboard 顯示番茄鐘／暫停

- `/api/state` 新增 `pomodoro`（{k, n}，沒有在跑時是 null）。Dashboard 計時顯示「🍅 1/2 專注 00:49（暫停）」。
- 桌寵：狀態列改用 `status_line()`（例：「🍅1/2 專注 00:49（暫停）　姿勢 85」）；右鍵選單新增「暫停計時」「繼續計時」「番茄鐘 4 輪」。
- 測試：tests\test_pet.py PASS（加入 CI 測試工作；沒有 tkinter 的 Docker 映像會顯示 SKIP）、test_dashboard（pomodoro 狀態）PASS。真實：Dashboard API 開 2 輪番茄鐘 → 暫停 → `/api/state` 為 paused、pomodoro 1/2，桌寵同一個函式算出「🍅1/2 專注 00:49（暫停）」；停止後 timer 與 pomodoro 都清空 PASS。桌寵視窗本身沒有截圖（不是瀏覽器頁面）。

## 2026-11-26 05:31 IoTtalk 自動重新綁定

- 新增 `iottalk_rebind.py`：照 classgui 網頁自己的 ajax.js 呼叫 API（登入專案 → reload_data 取得每個方塊與目前綁定 → get_device_list → bind_device → restart_project），只綁我們自己的 11 個裝置名稱；Bulb（網頁 DA，每次重新整理名稱都變）與課程 GPS 方塊不動；同一方塊有兩個候選時不猜。
  - 密碼：.env 的 `IOTTALK_PROJECT_PWD`，沒有就讀 pass.txt（兩者都不進 git），不印出。
  - 手動：`py iottalk_rebind.py --dry-run`（只檢查）或 `py iottalk_rebind.py`。
- watchdog 自動觸發（`IOTTALK_AUTO_REBIND=1`）：同時 ≥3 條命令路徑沒回應，或 M2 過期＋≥1 條，而且不是本機斷網 → 自動重新綁定並在 Discord 回報結果；10 分鐘最多一次。
- 測試：tests\test_rebind.py PASS（解析、只選自己的裝置、不猜、試跑不綁、登入失敗、watchdog 觸發條件與頻率；加入 CI）。真實伺服器 PASS：把 PCAgent 的兩個方塊解除綁定 → ping 不通 → `rebind()` 綁回 2 個方塊 → ping 恢復。
- NOT_RUN：watchdog 自動觸發的完整演練（要同時解除 3 個裝置的綁定，這個動作被安全機制擋下，我沒有繞過）。明天 05:00 伺服器重置時會是第一次真實觸發，請看 Discord 是否出現「🔗 已自動重新綁定…」。Bulb 仍要手動：重新整理 Bulb 網頁後在 GUI 點一下 Bulb 方塊。

## 2026-11-26 05:13 分心網站時間統計＋05:00 IoTtalk 重置

- PCAgent 記錄前景視窗符合分心關鍵字的時間，只存「類別」（youtube、bilibili…）到 `pc_distract`（沒有標題欄位）。`/pc_usage`、每日總結、每週總結都會顯示「📵 分心網站／程式 X 分（youtube N 分…）」；不到 1 分鐘顯示秒數。
- 測試：test_pc、test_summary PASS。真實：開一個標題含「YouTube」的測試視窗 25 秒（模擬活動）→ pc_distract 記到 youtube 25 秒，資料庫沒有標題；`/pc_usage` 經 IoTtalk 回到 Discord PASS。
- **05:00 class.iottalk.tw 又重置了**（05:00:02 Internal Server Error，跟昨天同一時間）→ 綁定全部遺失。今晚的健康檢查 ping 在約 3 分鐘內就發出 5 台裝置的告警（昨天花了 18 小時才發現）。已用 GUI 重新綁定 16 個裝置，Bulb 網頁重新整理後是 **9163.Bulb**；M2 恢復、命令往返恢復 PASS。
- 修正：watchdog 的 `delivered()` 把 PCAgent 自己的通知錨點列（建立時就是 processed）當成「裝置收到命令」，造成一次誤報「✅ 已恢復：PCAgent」。現在排除 notice 列（test_watchdog 新增檢查）。
- 這次也抓到 classgui 綁定用的 HTTP API，下一項把重新綁定自動化。

## 2026-11-26 04:55 開機自動啟動工具

- `tools\autostart.py install｜remove｜status`：在使用者「啟動」資料夾放 SmartLife.vbs（不需系統管理員），登入時隱藏執行 `py -u start_all.py`，輸出寫 `logs\autostart.log`。**目前沒有安裝**，要用請執行 `py tools\autostart.py install`。
- start_all.py 新增防重複：已有監控在跑時，第二個直接結束（「已經有 start_all.py 監控在執行」）。`stop` 改用同一個找監控的函式。
- 修正過程中發現：.vbs 的 cmd.exe 命令列也含有 start_all.py，第一版會把自己的祖先程序當成「另一個監控」而拒絕啟動；改成排除自己所有祖先程序。另外 supervisor.out.log 被手動啟動的監控佔用時無法附加，所以 .vbs 改寫 autostart.log。
- 測試：tests\test_autostart.py PASS（加入 CI；用暫存資料夾，不碰真正的啟動資料夾）。真實測試 PASS：沒有監控時執行 .vbs → 監控啟動並接管 15 個服務；再執行一次 → 拒絕，監控仍只有 1 個；真正的啟動資料夾 install → status → remove 都正常（最後是未安裝）；`start_all.py stop` → 全停、監控 0 個 → 重新啟動 → 全部 running、監控 1 個。重新開機實測 NOT_RUN。

## 2026-11-26 04:38 番茄鐘循環＋安靜時段

- `/pomodoro rounds minutes short_break long_break demo_seconds`（Dashboard API intent `pomodoro` 也可）：專注 → 短休息 → 專注 …，每 4 輪或最後一輪長休息；每一步都是一般 SmartTimer 命令（經 IoTtalk），由 SmartTimer 經 IoTtalk 回報的 study_done／break_done 事件推進。狀態存在 SQLite kv（bot 重啟可接續）。/stop 會取消（SmartTimer 停止事件新增 kind="stopped"）。每則到期訊息附「🍅 番茄鐘 第 k/n 輪…」。
- 新增安靜時段 `QUIET_HOURS`（預設 23-7）：情境與 Dashboard 回覆在這段時間不經喇叭說話，文字照常送 Discord。使用者自己對麥克風說的指令仍會語音回覆。
- **自我檢討**：今晚 23:00 之後我用 Dashboard API 做測試，Dashboard 會把每個回覆用喇叭念出來，共 16 次（例如「電腦指令已送出」）。現在已經修好：安靜時段不念。
- 測試：test_dashboard（安靜時段跨午夜、安靜時不送 speak、番茄鐘 2 輪完整流程與 /stop 取消）、test_assistant、test_smart_timer PASS。真實 E2E（全部經 IoTtalk、received／notified = 1）：2 輪 Demo（專注 30 秒／休息 10 秒）study → study_done → break → break_done → study → study_done → break（「番茄鐘完成 🎉」）→ break_done PASS；修正後 Dashboard 指令沒有再送 speak（0 次）PASS。

## 2026-11-26 04:23 /health 系統體檢

- 新增 `health.py`（由 PCAgent 在電腦上產生，經 IoTtalk 送出）：服務 N/15 執行中＋哪些停止、start_all.py 監控是否在跑、IoTtalk 伺服器與本機網路、各裝置 ping 往返、M2 資料新鮮度、C: 使用率、最新資料庫備份、目前告警。一行標題「全部正常／有需要注意的項目」。Discord `/health`，Dashboard「系統體檢」按鈕。適合 Demo 開場。
- 測試：tests\test_health.py PASS（加入 CI；正常、異常、無 M2 資料三種情境）。真實 E2E：Dashboard → IoTtalk → PCAgent → Discord，「🩺 系統體檢：全部正常、服務 15/15、IoTtalk 29 ms、SmartTimer 往返 0.5 秒…」PASS。
- 發現：C: 剩餘空間 01:30 約 90 GB → 04:25 約 71 GB。Hugging Face 快取多了 14 GB（04:18 新下載 Qwen2.5-7B），Temp 多了 5.5 GB。SmartLife 程式沒有用到 Qwen2.5-7B，是電腦上其他程式下載的；沒有動它，留給使用者判斷。

## 2026-11-26 04:10 Dashboard 行程卡片＋總結附明天行程

- `calendar_ics.agenda_items`：今明兩天即將到來的行程（已過的不列，整天活動保留）。
- PCAgent 心跳（經 IoTtalk）帶 `agenda`；Dashboard「待辦」卡片下方列出今明行程（未設定行事曆時顯示設定提示）。
- 每日總結最後一行附「📅 明天：…」（有設定 CALENDAR_ICS 才加；讀取失敗不影響總結）。
- 測試：test_calendar（agenda_items 今天已過不列、只看明天）、test_summary（明天那一行）PASS。真實 E2E：PCAgent 讀測試 .ics → 心跳經 IoTtalk → Dashboard 卡片顯示「今天 07:09 測試：交期末報告／明天 09:30 測試：IoT Demo」（console 無錯誤）；`/daily_summary` 經 IoTtalk 送達，最後一行「📅 明天：09:30 測試：IoT Demo」PASS。測完恢復為未設定行事曆。

## 2026-11-26 03:58 計時暫停／繼續＋離開電腦自動暫停

- SmartTimer 補上 AGENTS.md 10.3 規格的 PAUSED 狀態：`timer_jobs.paused_left`（啟動時自動遷移），暫停時把剩餘秒數存起來、due 移到很遠（不會到期），繼續時 due = 現在 + 剩餘。重啟後狀態仍在。
  - Discord `/pause`、`/resume`；Dashboard「暫停／繼續」按鈕，計時顯示「（暫停）」；語音／文字「暫停計時」「繼續讀書計時」（不影響「音樂暫停」）。`/timer` 會顯示暫停中剩餘時間。
- 離開電腦自動暫停（`PC_AUTO_PAUSE=1` 預設開）：讀書中 PCAgent 偵測離開（閒置 `PC_AWAY` 秒或鎖定）→ 情境自動送 pause；回來 → 自動 resume。不說話。暫停中不算讀書，分心提醒也停。每日總結的專注時間扣掉暫停的部分。
- 測試：test_smart_timer（暫停、重複暫停、暫停中不到期、繼續後剩餘正確、無計時可暫停）、test_summary、test_pc、test_assistant、test_dashboard（情境）全部 PASS。
- 真實 E2E PASS（全部經 IoTtalk）：開始 15 分鐘讀書 → 停止操作（PC_AWAY 暫設 30 秒）→ 「⏸️ 計時已暫停，剩 14:09」→ 模擬回到座位 → 「▶️ 專注計時繼續，剩 14:09」→ 停止。半夜沒有人，在座／離開用 0 像素滑鼠移動模擬；過程中 Bulb 網頁會變藍再變白（虛擬燈泡）。

## 2026-11-26 03:41 行事曆提醒

- 新增 `calendar_ics.py`：讀 `.env` 的 `CALENDAR_ICS`（本機 .ics 路徑或 Google 日曆「iCal 格式私密網址」，可用 ; 分隔多個），每 15 分鐘更新。支援 TZID／UTC／浮動時間、整天活動、RRULE 週期活動（dateutil 展開）、EXDATE、摺行。網址屬於秘密，只放 .env，錯誤訊息不含網址。
- PCAgent 每分鐘檢查：活動開始前 `CALENDAR_LEAD`（10 分鐘）經 IoTtalk 提醒「📅 N 分鐘後：活動（HH:MM）」，每個場次只提醒一次（cal_sent 表，重啟不重發）；整天活動不提醒。`/calendar` 列出今明兩天行程。
- requirements.txt 釘選 python-dateutil==2.9.0.post0（已安裝，原本沒列）；.env.example 加 `CALENDAR_ICS=`。
- 測試：tests\test_calendar.py PASS（加入 CI）。真實 E2E：本機測試 .ics（5 分鐘後的活動）→ 「📅 4 分鐘後：SmartLife 行事曆提醒測試」經 IoTtalk 送達 Discord；`/calendar` 經 IoTtalk 回到 Discord PASS。
- **待使用者**：Google 日曆 → 設定 → 你的日曆 → 「iCal 格式的私密網址」複製到 `.env` 的 `CALENDAR_ICS=`，然後重啟（`py start_all.py stop` 再 `py start_all.py`）。真實日曆 NOT_RUN。

## 2026-11-26 03:29 每週總結

- `summary.collect_week` / `fmt_week`：近 7 天的專注次數與時間、電腦總時數／每日平均／最多的一天、最常用 3 個程式、姿勢平均（依筆數加權）、M2 一週高低、完成待辦數、資料過期告警次數。
- 每週日 22:00 跟每日總結一起經 IoTtalk 送出；`/weekly_summary` 與 Dashboard 指令可隨時查。
- 測試：test_summary（7 天範圍、加總、跨日最小最大、空白週）PASS。真實 E2E：Dashboard → IoTtalk → PCAgent → Discord 週總結 PASS。週日自動送出 NOT_RUN（今天週四，邏輯與每日總結共用同一路徑）。
- 備註：Dashboard 程序要重啟才會吃到新的指令白名單（第一次送出回 400，重啟後 PASS）。

## 2026-11-26 03:13 資料庫每日備份

- 新增 `dbbackup.py`：用 SQLite backup API 線上備份 smartlife.db（裝置持續寫入時也安全）到 `backup\db\smartlife-YYYYMMDD.db`，先寫暫存檔再改名，備份完跑 `PRAGMA integrity_check`，保留最新 7 份（`DB_BACKUP_KEEP`）。backup\ 已在 .gitignore。
- PCAgent 每天第一次心跳時自動備份（記在 kv 表，重啟不重做）；成功不打擾，失敗或完整性檢查不過才經 IoTtalk 告警。
- `/backup_status`：備份份數、大小、最新一份、還原方式（`py start_all.py stop` 後把備份複製成 smartlife.db）。
- 測試：tests\test_dbbackup.py PASS（內容正確、同日覆蓋、只留 7 份、沒有殘留暫存檔；加入 CI）。真實 E2E：刪掉手動備份 → 重啟 PCAgent 後自動產生今天的備份 PASS；`/backup_status` 經 IoTtalk 回到 Discord PASS。實際還原沒有做（要停掉全部服務）→ NOT_RUN。

## 2026-11-26 03:01 持續吃滿 CPU 的程式提醒

- PCAgent 每 60 秒統計各程式 CPU（以一個核心 = 100% 計，同名程式加總）。某程式連續 `PC_CPU_HOLD`（5 分鐘）≥ `PC_CPU_HOG`（90%）→ 「🔥 xxx 已連續 N 分鐘佔用約 X% CPU…」經 IoTtalk 送 Discord，同一程式 1 小時最多一次。系統程序（svchost、Defender 等）和本專案、終端機不列入。
- `/pc_close` 現在也能關「持續吃滿 CPU」清單裡的程式（同樣只送 WM_CLOSE）。
- 安全修正：終端機與 shell（PowerShell、cmd、Windows Terminal、bash、WSL）和 Claude 加入永不建議／永不關閉名單。原因：依程式名稱關閉會關掉該程式的所有視窗，包括正在跑 SmartLife 或助理的終端機。
- 測試：test_pc（門檻、持續時間、冷卻、系統與終端機排除、真實 CPU 取樣）PASS。真實 E2E：用一個無限迴圈的背景 PowerShell 當「卡住的程式」。Windows 11 會把隱藏背景程序降速到約 40% 核心，所以把門檻暫設 30%、持續 60 秒 → 「🔥 powershell 已連續 1 分鐘佔用約 40% CPU」經 IoTtalk 送達 Discord PASS（之後 PowerShell 才加入排除名單，排除邏輯由單元測試驗證）。測試程序已結束。

## 2026-11-26 02:35 分辨斷網與 IoTtalk 伺服器故障

- watchdog 每 30 秒：HTTPS 連 class.iottalk.tw（`WATCHDOG_IOTTALK_URL`）＋ TCP 連 1.1.1.1:443／8.8.8.8:53（不送資料）。
  - IoTtalk 不通但外網通 → 「🌐 連線告警：IoTtalk 伺服器沒有回應…是伺服器端的問題，恢復後可能要重新綁定」。
  - 兩邊都不通 → 「這台電腦連不上網路，請檢查 Wi-Fi／網路線」（恢復連線後才送得出去）。
  - 連續 2 次失敗才告警，恢復時送「✅ 已恢復：網路／IoTtalk 伺服器連線正常」。
- 新 Discord 指令 `/iottalk_status`：伺服器回應時間、本機網路、各裝置最近一次 ping 往返時間（命令 → IoTtalk → 裝置）。本機實測：伺服器 56 ms；SmartTimer 0.1 秒、MusicPlayer 1.1 秒、PoseMonitor 2.1 秒、VoiceAssistant 3.1 秒、PCAgent 4.6 秒。
- 測試：test_watchdog（分類、連不上的探測、ping 往返）PASS。真實 E2E：把 IoTtalk 網址暫時指向本機沒開的連接埠 → Discord 收到連線告警；在那個連接埠開一個小型 HTTP 伺服器 → 收到「已恢復」PASS。真正拔網路線沒有測（使用者可能正用遠端桌面連線）→ NOT_RUN。

## 2026-11-26 02:22 連續使用電腦休息提醒

- PCAgent 依鍵鼠活動判斷連續使用時間（參考 Stretchly 的「自然休息」）：連續使用 `PC_BREAK_AFTER`（預設 50 分鐘）提醒起來休息；閒置 `PC_BREAK_RESET`（5 分鐘）以上或鎖定螢幕就算休息過、重新計算；還沒休息每 10 分鐘再提醒一次。讀書計時中不提醒（計時器有自己的休息）。設 0 可關閉。不需要鏡頭。
- 測試：test_pc（門檻、重複間隔、閒置重置、讀書中不提醒）PASS。真實 E2E：凌晨沒人使用電腦，用 0 像素的模擬滑鼠移動當作使用者活動，門檻暫設 60 秒 → 「🧘 已連續使用電腦 1 分鐘…」經 IoTtalk 送達 Discord（received、notified = 1）PASS。真人實際使用 50 分鐘 NOT_RUN。

## 2026-11-26 02:09 Dashboard 一週電腦使用圖

- PCAgent 每 60 秒的無聲狀態（經 IoTtalk）多帶近 7 天每日使用時數與當天最常用程式（`pc.week_usage`）。
- Dashboard「這台電腦」卡片新增 7 天長條圖：單一數列、細長條、圓角頂端、滑鼠移上去顯示「日期、時數、最多的程式」。
- 測試：test_pc（7 天順序、空白日為 0）、test_dashboard（新欄位）PASS。真實畫面：Dashboard 重新整理後長條圖正常，console 沒有錯誤，滑鼠提示顯示「11/26　0.6 小時　最多：msedge」PASS。資料從 11/25 晚上才開始記錄，之前幾天是 0。

## 2026-11-26 01:56 睡前情境關螢幕

- 睡前情境（/sleep、語音、Dashboard）在 SmartTimer 經 IoTtalk 回報 sleep 事件後，多送一個 PCAgent `screen_off` 命令，延遲 `SLEEP_SCREEN_DELAY` 秒（預設 30，讓你先看到 Discord 回覆；設 `off` 就不關螢幕）。
- PCAgent `screen_off` 支援延遲（0–600 秒）。
- 沒做：離開電腦時自動暫停專注計時。SmartTimer 目前沒有暫停狀態，要另外設計，先不做；離開與回來已經會通知。
- 測試：test_dashboard（sleep 情境依序送 music stop、pose stop、pc screen_off、voice speak）、test_pc（延遲排程）PASS。真實 E2E：screen_off（延遲 10 秒）經 IoTtalk 送到 PCAgent 並回覆（ack=1）PASS。完整 /sleep 沒在半夜實跑（會關燈並用喇叭說晚安）→ NOT_RUN。

## 2026-11-26 01:40 每日總結

- 新增 `summary.py`：從現有 SQLite 彙整一天的專注時間（讀書計時被停止或切換時只算到那一刻）、電腦使用（前 3 名程式）、姿勢平均分數、M2 一天高低（註明 M2 位置未確認）、待辦（今天完成幾項、還剩哪些）、資料過期告警次數。
- PCAgent 每天 `PC_SUMMARY_AT`（預設 22:00）自動送一次，經 IoTtalk 到 Discord；送過的日期存在 SQLite `kv` 表，重啟不會重送。另有 `/daily_summary` 和 Dashboard「今日總結」按鈕。
- 順手修正：磁碟提醒的「一天一次」原本只記在記憶體，PCAgent 重啟就會再發；改存 `kv` 表。
- 測試：tests	est_summary.py PASS（加入 CI）。真實 E2E PASS：把時間暫設 00:00 → 自動總結經 IoTtalk 送達 Discord；Dashboard → IoTtalk → PCAgent → Discord 隨選總結 PASS；重啟後沒有重發磁碟提醒。測完已清掉 summary_day，今晚 22:00 會正常送出（NOT_RUN，等 22:00）。

## 2026-11-26 01:50 磁碟空間報告

- PCAgent `/pc_disk`（Dashboard「磁碟空間」按鈕）：C: 使用率、資源回收筒、下載、Temp、pip／npm／Hugging Face 快取大小（≥ 1 GB 才列），附官方清理方式；下載資料夾超過 30 天、200 MB 以上的大檔前 5 名。參考 Windows 儲存空間感知與 WinDirStat 的做法。**只列出，不會刪除任何檔案。**
- C: ≥ 90%（`PC_DISK_HIGH`）時每天最多自動提醒一次。
- 本機實際結果（約 2.7 秒掃完）：C: 90%、剩 90 GB；Hugging Face 快取 114.8 GB（含 SmartLife 用的 Qwen3-TTS、faster-whisper，提示別全刪）、資源回收筒 49.3 GB、pip 快取 39 GB、下載 23 GB（兩個 Ubuntu ISO 共 10.6 GB 已 260 天沒動）。
- 測試：test_pc PASS（排序、門檻、冷卻、舊大檔篩選、資料夾大小）。真實 E2E PASS：自動提醒經 IoTtalk 送達 Discord（received、notified = 1）；Dashboard → IoTtalk → PCAgent → Discord 回覆 PASS。

## 2026-11-26 01:25 IoTtalk 健康檢查 ping

- 先實測 `__Ctl_O__`：已綁定但重新註冊過的 pcagent 也是空的 → 不能拿來判斷綁定。改用端到端 ping。
- watchdog 每 10 分鐘（`WATCHDOG_PING_EVERY`）對 timer、music、pose、voice、pc 各送一個無聲 `ping` 命令，經 IoTtalk 來回。
  - `smart_timer.claim_command` 統一回覆無聲 pong（ack），各裝置不用改程式。Discord／Dashboard 不顯示。
  - 沒回應 → 原本的「命令超過 60 秒沒收到」告警（文字加上「裝置是否仍綁定在 Project」）。最慢約 11 分鐘發現，原本要等到有人下指令。
- 測試：test_watchdog（ping 排程、claim 回 pong、delivered）PASS，其他測試全 PASS。
  - 真實 E2E PASS：重啟後 5 台裝置的 ping 全部經 IoTtalk 回應（processed／ack／received 都是 1）。
  - 故障演練 PASS：停掉 PCAgent DA（ping 間隔暫設 60 秒）→ Discord 收到「⚠️ PCAgent 超過 60 秒沒有收到 IoTtalk 命令…」→ 重開 → 「✅ 已恢復」。只告警一次，沒有洗版。
- 沒涵蓋：Bulb（瀏覽器 DA，不能回覆）、M2（已由資料新鮮度檢查）、PhoneGPS／TripLogger（沒有命令路徑）。

## 2026-11-26 00:20 可關閉程式清單（記憶體）

- PCAgent 新增：列出「有視窗、超過 30 分鐘沒用」的程式，依記憶體（private bytes，不重複計算瀏覽器共用記憶體）排序。
  - 「沒用多久」只從 PCAgent 開始記錄（pc_seen 表最早時間）起算，不推測之前的使用情況。
  - Discord：`/pc_cleanup`、`/pc_close 程式名稱`。Dashboard「這台電腦」卡片列出清單，每項有「關閉」按鈕（先確認）。
  - 關閉方式：送 WM_CLOSE（跟按視窗 X 一樣，程式可詢問存檔），不會強制結束；而且只關得掉清單裡的程式。
  - 記憶體持續 2 分鐘 ≥ 85% 時自動提醒一次（1 小時冷卻），附上清單。
  - Chrome 單一分頁的記憶體拿不到（需要擴充功能），改提示 Chrome 內建「記憶體節省」。
- 測試：test_pc PASS（排序、KEEP 清單、時間起算、提醒冷卻、白名單）。真實 E2E：Dashboard → IoTtalk → PCAgent → IoTtalk 回覆清單 PASS。WM_CLOSE 實測：只關掉自己開的空白記事本視窗，使用者另一個未存檔的記事本視窗不受影響。
- NOT_RUN：對真正「30 分鐘沒用」的程式執行 /pc_close（等清單有項目時由使用者決定）。

## 2026-11-25 23:45 IoTtalk 重新綁定、PCAgent

- **IoTtalk 已恢復**（用 pass.txt 開專案，經使用者同意）：15 個裝置全部重新綁定；Bulb 網頁重新整理後名稱為 **cd4e.Bulb**。Join 沒有改動。
  - 回歸 PASS：M2 資料恢復即時；音樂音量命令經 IoTtalk 回應；燈光紅色＋亮度 50%（Bulb 網頁截圖確認）。
  - CO₂ 提醒實際送到 Discord：**PASS**（暫時把門檻設為 400 ppm 測試，讀值 432，notified=1）。測完已恢復預設 1000。
  - M2 停止資料過期測試（AGENTS.md Phase 2 未勾項目）：**PASS**。停掉 M2 DA → 「⚠️ M2 資料過期」送達 Discord，CO₂ 提醒沒有誤報恢復 → 重開 M2 → 「✅ 已恢復」送達。
- **新功能 PCAgent（電腦本身當成 IoTtalk 裝置）**，參考 HASS.Agent（PC 感測＋遠端指令）、ActivityWatch（閒置／前景程式紀錄，資料只存本機）、Stretchly（閒置偵測）：
  - `pc.py` ＋ DA `pcagent314833008\`（device_id 2f805107-1968-4acb-a626-622a64465e05，主環境 `py DAI.py`，已加入 start_all.py）。
  - IoTtalk：DF PCStatus-I_314833008（IDF string）、PCControl-O_314833008（ODF string），DM PCAgent_314833008；Join 19 TimerCommand-I → PCControl-O，Join 20 PCStatus-I → TimerNotify-O（sample、x1，與其他裝置相同）。
  - 感測：鍵鼠閒置秒數、螢幕鎖定、前景程式（只存程式名稱；視窗標題只在本機比對分心關鍵字，不儲存、不上傳）、CPU、記憶體、磁碟、電池。
  - 事件：讀書中離開電腦／回來、讀書中在 YouTube 等分心網站停留 60 秒（10 分鐘冷卻，`/pc_guard` 開關）、筆電電量低（本機是桌機，沒有電池）、每 60 秒無聲狀態給 Dashboard。
  - Discord：`/pc`、`/pc_usage`、`/pc_lock`、`/pc_screen_off`、`/pc_guard`。Dashboard 新增「這台電腦」卡片。
  - 測試：tests	est_pc.py PASS（加入 CI）。真實 E2E PASS：Dashboard → IoTtalk → PCAgent → IoTtalk → Discord 回覆狀態與今日使用；Dashboard 卡片顯示 IoTtalk 送來的狀態，console 沒有錯誤。
  - NOT_RUN：`/pc_lock`、`/pc_screen_off` 實機執行（會打斷使用者，留給使用者自己按）；分心提醒真實情境（需要真的開讀書計時並看 YouTube 60 秒）。

## 2026-11-25 23:30 IoTtalk 綁定遺失、watchdog 修正

- **IoTtalk 目前斷線（BLOCKED，需使用者）**：class.iottalk.tw 在 2026-11-25 05:00 回傳 Internal Server Error，全部 DA 自動重新註冊，但之後 Project 沒有再送 SET_DF_STATUS（探測 musicplayer、weatherreceiver、m2 的 `__Ctl_O__` 皆為空）→ 裝置在 Project 裡的綁定已遺失。
  - 現象：M2 資料停在 05:00；新命令（音量）超過 40 秒沒有被裝置接收。
  - 已做：23:07 用 `start_all.py stop` 再啟動，14 個程序全部重新註冊成功（Register successfully），問題不變 → 不是本機程式的問題。
  - 需要：使用者用密碼開啟 SmartLife_314833008，把每個 Device Model 重新綁到對應的 Device Name（Bulb 目前頁面名稱是 82d3.Bulb），確認 Simulation 關閉。Join 本身不用動。
- **watchdog 修正兩個錯誤通知**（離線測試 PASS）：
  - M2 資料過期時，原本會誤發「✅ M2 CO₂ 已回到 900 ppm 以下」。現在資料過期 = 未知，CO₂ 提醒維持原狀。
  - 命令只是逾時被丟棄（沒有被裝置接收），原本會誤發「✅ 已恢復：MusicPlayer…」，接著又再告警，來回洗版（23:07 實際看到）。現在要裝置真的接收到最新命令才算恢復。
- **已實測 PASS**：watchdog 告警 → Discord 實際送達（notified=1，M2 過期、MusicPlayer、VoiceAssistant 告警）。CO₂ 提醒走同一條通知路徑，但 CO₂ 本身要等 M2 資料恢復才能觸發 → NOT_RUN。
- **整套重新啟動回歸**：`start_all.py stop` → 啟動，14 個程序全部 running；全部離線測試 PASS（test_pose 用 .venv-pose）。燈光／天氣的 IoTtalk 回歸 BLOCKED（等重新綁定）。

## 2026-11-24 19:25 一鍵啟動、姿態加強、喚醒詞、M2 歷史

- **一鍵啟動**：`py start_all.py`（`status`／`stop`／`--skip pet,qwen`）。日誌寫在 logs\<服務>.log。
  - 實測 PASS：14 個程序全部沿用，沒有重複啟動；手動砍掉 smarttimer 後約 5 秒自動重啟，Discord 收到「🔁 已自動重啟」，重啟後計時指令經 IoTtalk 正常回應。
  - **目前由 start_all.py 監控全部程序**。
- **姿態加強**：
  - 離線測試 PASS：分數、距離、護眼、暫停、心跳。
  - 真 MediaPipe 跑授權人像影片 PASS：校準完成，心跳分數 87。
  - `/posture_snooze` 經 IoTtalk 實測 PASS。
  - Dashboard／桌寵顯示分數：程式與 API 已測，但真人在鏡頭前的即時分數 **NOT_RUN**。
- **喚醒詞**（預設關閉）：
  - 合成語音評估：3 種聲線說「Hey Jarvis」6/6 偵測到，中英文非喚醒句 0/15 誤觸。
  - `/voice_wake on/off` 經 IoTtalk 實測 PASS。
  - 真人對麥克風說喚醒詞 **NOT_RUN**：麥克風是耳麥（CORSAIR VOID），收不到喇叭的聲音，需要使用者本人測。
  - 測完已關閉喚醒詞。
- **M2 歷史與 CO₂ 提醒**：
  - WeatherReceiver 重啟後持續寫入 weather_history，M2 原本的 JSON 路徑正常。
  - /api/weather_history 與圖表已出現（headless Edge 截圖檢查版面）。
  - CO₂ 規則用即時資料、門檻 400 驗證會觸發；預設 1000 ppm 正常不觸發。Discord 實際收到 CO₂ 提醒 **NOT_RUN**（目前讀值約 424 ppm）。
- **待使用者決定**：把 CO₂ 門檻判斷移到 IoTtalk Join Function。這需要新增 Join／ODF，等於修改共用的課程 Project，尚未動手。

## 2026-11-24 18:45 雲端／電腦分離部署

- **問題**：以前雲端 Bot 與電腦上的音樂／姿態／語音 DA 必須共用同一個 smartlife.db，分開部署時所有命令與回覆都會被丟掉。
- **修正**：命令與事件改成「自帶簽章」經 IoTtalk 傳送（HMAC，金鑰 `SMARTLIFE_LINK_KEY`，已產生並寫入本機 .env，不得外流）。本機資料庫查不到時，只接受簽章正確且未過期的訊息。
- **測試**：
  - tests\test_split_host.py PASS（兩個資料庫模擬雲端與電腦）。其他 8 個離線測試全部 PASS。
  - **真實 IoTtalk 分離測試 PASS**：MusicPlayer DA 改用獨立資料庫（evidence\splitdb），其餘維持原本資料庫。Dashboard 送出音量指令，經 TimerBridge → IoTtalk → MusicPlayer 執行，回覆經 IoTtalk → TimerBridge → Discord，兩邊資料庫都正確標記。
  - 測完已改回單機模式。回歸測試：燈光藍色、音樂音量、語音播報都經 IoTtalk 確認 PASS，bot 沒有錯誤。
- **尚未做**：真的把 docker compose 部署到雲端主機（主機還沒決定；本機 Docker 引擎目前回 500 錯誤）。
- **分離部署限制**：姿態快照圖片是本機檔案，不會經 IoTtalk 傳送，雲端 Bot 收到的提醒不會附圖。
- **雲端部署時**：兩台主機的 .env 都要設定相同的 `SMARTLIFE_LINK_KEY`；同一個 device_id 的 DA 只能在其中一台執行。

## 2026-11-24 12:40 資料過期告警、Dashboard 改版、桌面寵物

- **watchdog.py（已實測）**：
  - M2 經 IoTtalk 的資料超過 120 秒沒更新，或命令 60 秒沒有被裝置接收，就自動告警一次；恢復時再通知一次。
  - 告警同時出現在 Discord、Dashboard 橘色橫幅和桌寵泡泡。
  - 門檻可用環境變數調整：WATCHDOG_M2_STALE、WATCHDOG_CMD_STALE。
  - 實測：停掉 M2 DA 約 2 分鐘後 Discord 收到告警；重啟 DA 後收到恢復通知。截圖在 evidence\pet\。
- **Dashboard 改版**：依 web-design-engineer 技能，採 Dieter Rams／Braun 設備面板風格。所有 ID、intent、API 都不變，test_dashboard PASS。
- **桌面寵物**：`py desktop_pet.py`（需要 Dashboard 在執行）。
  - 置頂浮動、透明背景、可拖曳，會記住位置。
  - 雙擊開啟控制台；右鍵選單有讀書、休息、燈光、音樂、睡前、文字指令。
  - 新事件和告警會跳出泡泡。
  - 已實測：告警泡泡、事件泡泡。右鍵選單送出的請求與 tools\act.py 相同，但選單本身沒有實際點擊測試。
## 2026-11-24 09:05 全面測試

- 報告：docs\TEST_REPORT.md、docs\SmartLife_全面測試報告.docx。影片：docs\SmartLife_全面測試.mp4（2 分 24 秒，Qwen 中文旁白，14 個場景）。
  - 截圖等證據在 evidence\fulltest\（已列入 git ignore）。
  - 重新產生影片：`.venv-docs\Scripts\python.exe tools\make_test_video.py`（需要 Qwen TTS 服務在執行）。
- 結果：
  - 離線測試 7/7 PASS。
  - 實機 13 項：11 PASS、2 項修正後 PASS。
  - 檔案鎖定壓力測試修正後 PASS。
  - 語音合成評估：5 組 100%，Hanhan 加噪音 87%。
- **事故**：IoTtalk 伺服器重置（約 05:00），Project 被關閉，所有裝置解除綁定，資料流中斷約 4 小時。已恢復：開啟 Project、重啟 DA、重新綁定，Bulb 現在是 **82d3.Bulb**；平台 GPS 尚未綁定，等手機開頁。
  - 建議下一步：資料過期監控，自動在 Discord 告警。
- **修正**：
  - 10 個 DAI.py 的 on_message 加上例外保護（原本一個 ODF 回呼的例外就會讓 MQTT 接收迴圈停止）。
  - WeatherReceiver 與 bot 的 os.replace 加上重試。
  - LLM 提示詞帶入實際曲名。
  - Dashboard 新增文字指令框（與語音共用 handle）。
  - 修改前的檔案已備份到 backup\2026-11-24b。
- tools\act.py：用 Dashboard 控制器送指令做測試（避免在 Discord 打字）。
## 2026-11-24 上午更新

- GitHub：private repo https://github.com/fader2077/SmartLife-IoT-Assistant（帳號 fader2077）。CI（測試 + Docker build + 容器內測試 + compose 驗證）兩次都 PASS。push 前會用 git grep 掃描機密；課程 MQTT 帳密只放在 private repo。
- Discord 誤送到私訊的兩則訊息（/light、green）已刪除。
- 手機鏡頭：phone.html 可開前／後鏡頭，約 3 fps JPEG 送到 /api/phone/frame（需 token，只存在記憶體）→ /api/phone/mjpeg → PoseMonitor。Discord 用 `/posture_start camera:phone`。
  - 模擬測試 PASS：用公有領域人像假裝手機，結果為校準完成、在座、停止並釋放。
  - 真手機實測 NOT_RUN。
- 天氣預報：forecast.py（Open-Meteo，免金鑰），`/forecast today|tomorrow`，語音「明天天氣」「會不會下雨」。位置取 .env 的 FORECAST_LAT/LNG，否則用手機最後定位四捨五入到 0.01°（約 1 km）。台北參考點 API 實測 PASS。
- LLM 備援：llm.py（Gemini，`gemini-flash-lite-latest`，失敗改用 `gemini-3.5-flash-lite`）。只在規則判斷為 unknown 時呼叫，只送出那句話；回傳經 schema 限制的 JSON，再經 `assistant.validate()` 白名單（與 Dashboard 共用）。
  - 6 句口語實測：5 句正確；1 句因免費額度限流（HTTP 錯誤）失敗，回覆「聽不懂」。
  - `gemini-2.5-flash-lite` 已不開放給新使用者。
- Bot 共 48 個指令（新增 /forecast；/posture_start 加上 camera 參數）。
## 2026-11-24 清晨更新

- **手機 GPS（固定 ID，免重新綁定）**：新增 DM PhoneGPS_314833008（DF PhoneLocation-I_314833008，IDF string "lat,lng,accuracy"），DA `phonegps314833008\`（device_id 2e4c761c-dbb8-450a-9c86-915bf4376c0a），Join 21：PhoneLocation-I → Location-O（TripLogger）。
  - 手機頁面 `web\phone.html`（Dashboard 的 `/phone?token=...`，token 為 .env 的 PHONE_TOKEN，不得公開）：watchPosition、Wake Lock 防休眠、即時地圖顯示經 IoTtalk 回傳的位置、開始／結束行程、Google Maps 連結。精度超過 150 m 的定位不送出。
  - 實測 PASS：API 送一筆定位 → PhoneGPS → IoTtalk → TripLogger，約 1 秒（座標未輸出）。
  - HTTPS 完成（2026-11-24）：電腦與手機（realme-x50-5g）都改用 Tailscale 帳號 jiexinli233，`tailscale serve --bg 5000`（只限 tailnet）。手機開 https://desktop-pf5bfv9.tail53df64.ts.net/phone?token=（PHONE_TOKEN，見 .env）。已驗證：憑證有效；/phone 沒帶 token 回 403，帶 token 回 200；/api/state 回 200。筆電 laptop-olrl25kj 仍在舊帳號 jiexinli3，連不到。
- **語音評估**（docs\voice_eval.md，合成語音，不是真人）：
  - 修正前意圖正確率 71–86%。加入 STT 詞彙提示與同音字校正表後提升到 95–100%。此校正表是針對同一組句子調的，有過擬合風險。
  - 每句 STT＋解析約 1.4 秒。
  - oCam 錄影沒有可用語音（音軌靜音），無法用來測試。
- **Qwen3-TTS**：`.venv-qwen`（Py3.11、torch 2.6 cu124、qwen-tts），模型 Qwen3-TTS-12Hz-1.7B-CustomVoice（Apache-2.0）。
  - `qwen_tts_server.py`（127.0.0.1:5051）。角色：normal=vivian、coach=dylan、keynote=uncle_fu，再加上風格指示。
  - `speech.speak` 優先使用 Qwen，失敗時改用 Windows 語音。每句合成 1.4–6.5 秒（28 字約 9.8 秒）。
  - 18 句意圖 18/18 正確，但數字參數有誤（例如「二十五」辨識成「一十五」）。
  - 播報前會先播放程式合成的原創提示音（TTS_CHIME=1）。
- **假人姿態測試**（tests\pose_fake_person_eval.py，使用 downloads\people 的公有領域與 CC 照片，授權見 LICENSES.md）：校準、久坐、離席、回座、姿勢提醒全部觸發，PASS。
  - 修正 bug：側面坐姿時肩寬接近 0，傾斜值被算成 143 而誤判；現在改判 UNKNOWN。
- **Dashboard 助理角色**：使用 pixel-weaver-chibi-v2 sprite sheet（8×11，192×208），依狀態切換動畫：待機、說話中（waving）、聆聽中、情境觸發、處理中、錯誤。實測說話時會切到 waving。注意：這是 sprite 動畫，不是 Live2D 模型。
- **DevOps**：
  - 資料路徑改為可由 SMARTLIFE_DATA 設定（預設專案根目錄，Windows 行為不變；改動前已備份到 backup\2026-11-24）。燈光與氣象回歸測試 PASS。
  - Dockerfile（核心服務，不含硬體 DA）、docker-compose.yml（Discord token 以 secret 掛載、Dashboard 只對 127.0.0.1 開放）、.github\workflows\ci.yml（測試、在 image 內跑測試、檢查 compose）。
  - 本機 docker build 成功（206 MB），容器內 4 個核心測試 PASS，`docker compose config` 通過。
  - Kubernetes 不採用：硬體 DA 綁定 Windows 的 Webcam、麥克風、GPU；單機也沒有排程需求。
  - 已 `git init`，**尚未 commit 或 push**。SA.py 與 sensors.py 內有課程 MQTT 帳密，只能放 private repo。
- 音效：不使用 memes.tw 的館長音檔（真人聲音，沒有授權）。
- 事故：Browser MCP 操作 Discord 時，分頁被切到使用者的私訊，因此誤送一則文字訊息「/light green」，也跳出 Wordle 授權視窗（已取消，未授權）。是否刪除該訊息待使用者決定。之後改為先確認網址，或改用 Dashboard API 測試（已記到 memory）。
## Phase 9 繳交資料（2026-11-24 00:45）

- /sleep 情境真實測試 PASS：bulb_state brightness 0、Bulb 網頁 rgb(0,0,0)、音樂停止、姿態監測停止且攝影機可被其他程式重新開啟、TTS「晚安，祝你好夢。」acknowledged、bot log 有 [Scene] sleep。
- 使用者自行觸發的 /posture_snapshot PASS（Discord 附原圖與骨架圖）。
- 新增 docs\REPORT.md（14 節完整報告，只列真實結果，PASS 與 NOT_RUN 分開）、docs\DEMO_SCRIPT.md（14 個分鏡，約 7 分鐘，含備案）。
- 使用者選擇 Word + PowerPoint：
  - docs\SmartLife_期末報告.docx（10 頁，由 docs\REPORT.md 轉換，架構圖為 docs\architecture.png）。
  - docs\SmartLife_期末簡報.pptx（14 頁 16:9，每頁附講者備註）。
  - 兩份都經 Word／PowerPoint COM 轉 PDF 檢查版面，修正了表格欄寬、巢狀清單、架構圖溢出、PASS 數（15）。
- 重新產生：.venv-docs\Scripts\python.exe tools\make_arch_diagram.py、tools\make_report_docx.py、tools\make_slides.py（改 REPORT.md 後重跑即可）。
- 剩下：依 docs\DEMO_SCRIPT.md 錄影（使用者執行）；NOT_RUN 項目可在錄影時順便實測，再回填報告。

## Phase 8 情境自動化與 Dashboard（2026-11-24 00:37）

- 參考資料：使用 Browser MCP 看原 Hikari 專題 YouTube demo（298 秒關鍵影格，無逐字稿）與 53 頁 Canva 簡報，沒有下載影片，也沒安裝第三方 video 外掛（供應鏈風險）。
  - 對方 Dashboard 是 Node-RED UI：GPS 歷史地圖、熱力圖、開關燈、時間；資料存 Google Sheet。
- `scenes.py`（bot 內唯一的情境控制器）。所有動作都走共用命令佇列（TimerBridge → IoTtalk → 裝置），觸發條件是經 IoTtalk 回來的裝置事件的 `kind`：
  - /study_mode（以及語音「開始讀書」）：計時 STUDY（藍燈）、專注音樂 FOCUS_TRACK（Moonlight）、姿態監測、TTS 一次啟動。
  - study_done：讀書模式中改播休息曲 BREAK_TRACK（Chopin Op69）並播報 TTS；一般 /study 只播報 TTS，不自動放音樂。
  - break_done：停止音樂並播報。
  - sleep（/sleep 或語音「晚安」）：停止音樂、停止姿態監測、播報晚安。
  - sedentary、posture_warning（PoseMonitor）：TTS 提醒。
  - fence_enter（地理圍欄）：TTS「歡迎回家」。
  - 超過 120 秒的過期事件不觸發情境。
- 事件加入結構化 `kind`：SmartTimer（study_done、break_done、sleep）、PoseMonitor（sedentary、posture_warning、away、back）、TripLogger（fence_enter、fence_exit）。
- Dashboard：`dashboard.py`（Flask 3.1.3，只綁定 127.0.0.1:5000）加上 `web\dashboard.html`（每 2 秒輪詢、Leaflet+OSM 地圖、Google Maps 連結、深淺色主題）。
  - 卡片：燈泡、M2（30 秒過期標示、註明遠端量測）、計時器、音樂、待辦、姿態、裝置近期活動、GPS 地圖、事件紀錄。
  - 按鈕送出白名單意圖到 `ui_requests` 表，由 bot 用同一個 `assistant.execute` 執行（經 IoTtalk）並在 Discord 與 TTS 回覆。Dashboard 本身不寫任何裝置狀態。
  - 啟動：`cd D:\iot\SmartLife; py dashboard.py`，然後開 http://127.0.0.1:5000/
- 測試：
  - `py tests\test_dashboard.py` PASS（白名單、數值範圍、400 拒絕、state API、讀書模式依序送出 4 條命令、study_done 反應、過期事件忽略）。
  - 回歸 test_smart_timer、test_gps、test_assistant、test_music PASS（test_music 改成依實際曲目數判斷）。
  - 真實 Discord：/study_mode demo_seconds:20 → 「專注模式開始」、播放 04_Beethoven_Moonlight、姿態監測啟動、校準完成 → 20 秒後「⏰ 專注時間結束」→ 燈變綠、音樂自動切到 05_Chopin_Waltz_Op69（bot log 有 `[Scene] study_done`）。PASS。
  - Dashboard 實測：畫面顯示燈泡綠色、M2 26.1 °C、各裝置活動時間、地圖；按「停止並釋放攝影機」和「⏹」→ Discord 顯示「🖥️ Dashboard：姿態監測停止命令已送出」「姿態監測已停止，攝影機已釋放」「🎵 已停止」。PASS。
  - TTS 播報 4 次，全部 acknowledged。
  - NOT_RUN：睡前情境連動、久坐 TTS、回家 TTS 的真人實測。
- Bot 共 47 個指令。目前背景執行：bot、dashboard，以及 9 個 DA（discordbridge、m2、weatherreceiver、timerbridge、smarttimer、musicplayer、posemonitor、triplogger、voiceassistant）。

## Phase 7 語音助理（2026-11-24 00:25）

- 架構：
  - VoiceAssistant DA（`.venv-voice`）：麥克風錄音 → faster-whisper small（本機 CPU）辨識成文字 → `emit(source="voice", transcript=...)`。
  - IDF `VoiceCommand-I_314833008` → Join 17 → TimerBridge `TimerNotify-O` → bot 的 `event_hooks` → `assistant.parse()`（純規則、白名單意圖）→ 執行（燈光、M2、計時器、音樂、待辦、睡前、拍照、姿態）→ Discord 回覆。
  - 回覆文字經 TimerCommand-I（target voice, speak）→ Join 16 → `VoiceControl-O_314833008` → Windows 內建語音 TTS 從喇叭播出。
- TTS：WinRT OneCore 系統語音，離線執行，不需外部服務。角色 normal＝Yating 女聲；coach（熱血教練）、keynote（科技發表）＝Zhiwei 男聲加原創措辭與語速，不模仿真人聲音，並標示為 AI 合成。
- Spotify：語音提到 Spotify 一律拒絕，並引導使用 /spotify（遵守 Spotify Developer Policy 與 AGENTS.md）。
- Discord：/voice_listen（2–10 秒）、/voice_text（文字測試）、/voice_say（TTS）、/voice_persona。電腦上按 F8 可直接說話 5 秒（push-to-talk，回覆到最近一次 /voice_listen 的頻道，或 SMARTLIFE_CHANNEL_ID）。
- IoTtalk：DF VoiceCommand-I_314833008（IDF string）、VoiceControl-O_314833008（ODF string），DM VoiceAssistant_314833008（device_id 97d16969-5fa0-4de8-89e6-155cb2202f4d），Join 16、Join 17。
- 啟動：`cd D:\iot\SmartLife\voiceassistant314833008; ..\.venv-voice\Scripts\python.exe DAI.py`
- 測試：
  - `py tests\test_assistant.py`：PASS（23 種說法、中文數字、M2 過期判斷）。
  - TTS 合成語音再交給 STT 辨識：「開始讀書 25 分鐘。」PASS。
  - Discord 實測：/voice_text「播放蕭邦的歌」→ MusicPlayer 播放 05_Chopin（經 IoTtalk）PASS；「現在溫度多少」→ M2 即時值 PASS；「用Spotify播放無中生有」→ 拒絕並引導 /spotify PASS。
  - 3 次 speak 命令經 IoTtalk 送達並播放完成（acknowledged=1）。
  - /voice_listen 3（Agent 端無人說話）→ 走完整條路徑，回覆「沒有聽到聲音」PASS。
  - NOT_RUN：使用者真人說話的辨識率、F8 熱鍵、/voice_persona 切換。
- 音樂：新增 4 首公有領域錄音（Internet Archive，Public Domain Mark 1.0 或 CC0；Beethoven、Chopin），下載到 `downloads\music\`，經 pygame 載入驗證後複製到 `music\`，授權記錄在 `music\LICENSES.md`。
  - Wikimedia Commons 對校園 IP 回 429（限流），所以改用 Internet Archive。
  - 沒有從 YouTube 下載（違反 YouTube 服務條款）。〈無中生有〉是有版權的流行歌，沒有合法免費來源，未下載。
- Phase 5 鏡頭前驗收：Discord 紀錄顯示使用者已完成校準、姿勢提醒、久坐提醒（30 秒）、離席、回座、停止，全部 PASS。
- GPS：使用者刷新手機頁面後，名稱從 9d4d 變成 cf6b；cf6b.GPS 已綁定，資料正常流入。

## 2026-11-24 更新

- 手機 GPS 端到端 PASS：手機開 GPS 頁 → Project 的 GPS 物件自動綁定 `9d4d.GPS`（當時線上只有這一個 GPS 裝置，**待使用者確認手機頁面頂端顯示的名稱是 9d4d.GPS**）→ Join 18 → TripLogger 每秒 `[GPS] ok`，最後定位 0.2 秒前。座標沒有輸出到紀錄或對話中。
- Google Maps（不需要 API key）：/location 附 Google Maps 查詢連結；/trip_history 附 Google Maps 步行路線連結（起點、終點，加上最多 8 個均勻取樣的中途點）。`gps.google_route()` 已加入 test_gps。
- `/posture_snapshot`：只有下指令時才拍照，存原圖與骨架圖到 `evidence\snapshots\`（已列入 .gitignore），由 bot 附加到 Discord。監測中用最近一格畫面，沒在監測就臨時開相機拍一張後立即釋放。影像不經過 IoTtalk，只傳事件文字與本機路徑；bot 只附加專案資料夾內的檔案。
  - 測試：test_pose PASS（影片來源單次快照產生 2 個檔案）。範例人物圖的骨架標註經肉眼確認正確。真實 Webcam 快照 NOT_RUN（留給使用者自己觸發，Agent 不主動拍攝使用者）。
- Bot 共 42 個指令。重啟過 bot、TripLogger、PoseMonitor（bot 只有 1 個實例）。

## Phase 6 狀態（2026-11-24）

- 方案 A：沿用平台 GPS Cyber Device。手機開 https://class.iottalk.tw/da/GPS/（HTTPS，需允許定位）→ IDF `Geolocation`（2 個 float）。平台 Smartphone DA 只有加速度、陀螺儀、方位，沒有定位。
- IoTtalk：
  - 新 DF `Location-O_314833008`（ODF string），新 DM `TripLogger_314833008`。
  - Join 18：GPS.Geolocation → Location-O。ODF function `latlng_314833008` 輸出 `"lat,lng"` 字串，避免數值被縮放。
  - 專案中的 `GPS` 物件**尚未綁定**：手機每次開頁都會產生新的隨機名稱，開頁後要在 Project 綁定一次。
  - 誤加的 2 個 TripLogger 重複物件（do_id 5920、5921，未綁定、沒有 Join）已刪除。單一 DF 的 DM 在 Model 選單點一次就會加入一次，不要重複點。
- 程式：`gps.py`（Haversine、0,0／超出範圍／NaN 過濾、>50 m/s 跳點過濾、<5 m 抖動不計距離、地理圍欄 1.2 倍遲滯、Leaflet+OSM 地圖 `web\trip_map.html`），DA `triplogger314833008\`（device_id f704dcc0-dfe0-449f-89ed-f26bf6a03516，主環境）。
- `smart_timer.notify_direct()`：資料已經過 IoTtalk 送達 ODF 時，直接產生 Discord 通知（anchor 命令已確認，不會進入命令佇列）。
- Discord（全部只有自己看得到的 ephemeral 回覆）：/location /trip_start /trip_stop /trip_status /trip_history /geofence_set /geofence_clear /trip_delete。
- 測試：`py tests\test_gps.py` PASS（離線，座標為合成 demo 值）。回歸 test_smart_timer、test_music PASS。Bot 註冊 41 個指令。
- NOT_RUN：手機真實定位 → IoTtalk → TripLogger，地圖與圍欄實測。需要使用者手機開頁並授權，Agent 再綁定 GPS 物件。
- /spotify：已設定 `SPOTIFY_PLAYLIST_URL`，Discord 實測回傳官方歌單連結。PASS。

## Phase 5 狀態

- `pose.py` 加上 DA `posemonitor314833008\`（device_id c7c4da11-5823-45e5-baf4-35bd5f576c8d），**必須用 `.venv-pose` 執行**：
  `cd D:\iot\SmartLife\posemonitor314833008; ..\.venv-pose\Scripts\python.exe DAI.py`
- IoTtalk：DF Posture-I_314833008（IDF string）、PoseControl-O_314833008（ODF string），DM PoseMonitor_314833008；Join 14 TimerCommand-I → PoseControl-O，Join 15 Posture-I → TimerNotify-O。都已綁定。
- Webcam：Live Streamer CAM 310P（index 0）。`POSE_CAMERA` 可改成手機 IP-cam URL 或影片檔。
- 測試結果：
  - `.venv-pose\Scripts\python.exe tests\test_pose.py`：PASS（規則、狀態機、真實 MediaPipe 跑影片檔、攝影機開啟失敗的處理）。
  - MediaPipe 範例人物圖：偵測到 33 個關鍵點，判定 PRESENT。PASS。
  - Discord 真實操作：/sedentary 30、/posture_start（Webcam 開啟）、自動「🚶 偵測到離席」（鏡頭前無人）、/posture、/posture_stop（之後另一個程式可以重新開啟攝影機，證明已釋放）。PASS。
  - NOT_RUN（需要使用者坐在鏡頭前）：回座、校準、姿勢提醒、30 秒久坐提醒、預覽視窗（`POSE_PREVIEW=1`）。
    驗收步驟：/sedentary 30 → /posture_start → 正坐 3 秒 → 頭往下或肩膀歪 3 秒 → 正坐 30 秒 → 離開 5 秒再回來 → /posture_stop。

## 已完成

- Phase 1 燈光、Phase 2 M2 氣象（2026-11-21；2026-11-23 回歸 PASS）。
- Phase 3 計時器／提醒／待辦（`smart_timer.py`，2026-11-23 全部 PASS）。
- Phase 4 本機音樂（`music.py`，2026-11-23 全部 PASS）；Spotify 只提供官方連結（`/spotify`，需要設定 `SPOTIFY_PLAYLIST_URL`）。

## 架構重點（新 Session 必讀）

- 正式入口：`bot.py`（= bot_v2 + `register_timer` + `register_music`）。`bot_v2.py` 只做備份，不要執行。
- Token：`bot.py` 優先讀 `token.txt`，其次 `.env` 的 DISCORD_TOKEN。Project 密碼在 `pass.txt`。兩個檔案都已列入 .gitignore，**內容不得輸出**。
- 命令佇列（`smartlife.db`，`smart_timer.py`）：
  - `submit(action, channel, target="timer"|"music")` 寫入 `timer_commands`。
  - TimerBridge IDF `TimerCommand-I` 會一直推送最舊、尚未確認的命令。
  - IoTtalk Join 11 → SmartTimer `TimerControl-O`；Join 12 → MusicPlayer `MusicControl-O`。兩個 ODF 都會收到所有命令，`claim_command()` 只接受 target 符合的命令。
  - 處理後 `emit(source=...)` 寫入事件。SmartTimer IDF `TimerEvent-I`（Join 10）和 MusicPlayer IDF `MusicStatus-I`（Join 13）各自推送自己 source 的事件，送到 TimerBridge ODF `TimerNotify-O`。
  - 事件 received=1 後，bot 的 notify_loop 才會發 Discord 訊息並改燈。
- 限制：一條命令佇列。如果 MusicPlayer 沒在執行，音樂命令最多會卡住後面的計時命令 120 秒（COMMAND_TTL）。
- 亮度：IoTtalk 對 Luminance-O 的縮放不可預測，所以 Join 3 的 ODF 函式改成 `lum_full_314833008`（固定 100）。DiscordBridge 的 `DiscordColor-I` 改為送出 color × brightness（bulb_state.json 格式不變）。

## IoTtalk 實際設定（2026-11-23 以 Browser MCP 建立並驗證）

| Join | IDF | ODF | ODF Function |
|---|---|---|---|
| 2 | DiscordColor-I_314833008 | Color-O | 原設定 |
| 3 | DiscordBrightness-I_314833008 | Luminance-O | lum_full_314833008（return 100） |
| 5/6/7 | CO2/Humidity/Temperature_314833008 | message-o-314833008-v2 | 原設定 |
| 10 | TimerEvent-I_314833008 | TimerNotify-O_314833008 | x1 |
| 11 | TimerCommand-I_314833008 | TimerControl-O_314833008 | x1 |
| 12 | TimerCommand-I_314833008 | MusicControl-O_314833008 | x1 |
| 13 | MusicStatus-I_314833008 | TimerNotify-O_314833008 | x1 |

| DM | Device Name | device_id | DF |
|---|---|---|---|
| TimerBridge_314833008 | timerbridge314833008 | 8ebf0cf4-4f1d-4ad1-949d-e5526ddc26df | TimerCommand-I, TimerNotify-O |
| SmartTimer_314833008 | smarttimer314833008 | ba13eb26-3ad6-4ace-b54f-07b3d9cd9725 | TimerEvent-I, TimerControl-O |
| MusicPlayer_314833008（新） | musicplayer314833008 | 82738573-f2d4-4ee5-8340-0d13e8953de9 | MusicStatus-I（IDF string）, MusicControl-O（ODF string） |
| M2_314833008 | m2hw7314833008 | MAC 005056C00008 | |
| Bulb | 1cfa.Bulb（網頁重新整理會改名，需要重新綁定） | | |

GUI 操作要點：
- 建立 DF／DM：classgui `/dfm` → 點左上「Device Feature」切換到「Device Model」→ 選「add new DM」→ 勾選 DF → `#model_save` → 在 prompt 輸入名稱。
- 建立 Join：先點 IDF 方塊，再點 ODF 方塊，然後按 Save。
- 開啟 Project：點「Select a project」下拉 → 點專案 → 輸入密碼。

## 測試結果（2026-11-23，全部是真實 Discord + IoTtalk）

| 項目 | 結果 |
|---|---|
| tests\test_smart_timer.py、tests\test_music.py（離線） | PASS |
| /ping /light red /brightness 50 /off /on /status /weather | PASS（Bulb 網頁 RGB 與 M2 數值已核對） |
| /study(15s) /break /timer /stop /remind /water(重複, 0 停止) /alarm(台灣時間) /sleep(關燈) /todo_add/list/done/delete | PASS |
| /music_play pause resume volume next previous status stop、播完自動下一首、/playlist | PASS（播放器紀錄 `logs\musicplayer314833008.out.log`） |
| /spotify | PASS（未設定 URL 時正確提示） |
| Discord 斷線重連不重複啟動 loop | NOT_RUN（程式有 is_running() 防護） |
| 停止 M2 超過 30 秒的過期顯示 | PASS（2026-11-23 M2 斷流期間顯示「資料已過期」0/3） |

## 目前執行中的 Process（Agent 以背景方式啟動，輸出在 `logs\`）

bot.py、discordbridge、m2hw7、weatherreceiver_v2、timerbridge、smarttimer、musicplayer。
- 查 PID 與資料夾：`py -c "import psutil; [print(p.pid, p.cwd()) for p in psutil.process_iter(['name']) if p.info['name']=='python.exe']"`

## 重新啟動指令

```powershell
cd D:\iot\SmartLife; py bot.py
cd D:\iot\SmartLife\discordbridge314833008; py DAI.py
cd D:\iot\SmartLife\m2hw7314833008; py DAI.py
cd D:\iot\SmartLife\weatherreceiver314833008_v2; py DAI.py
cd D:\iot\SmartLife\timerbridge314833008; py DAI.py
cd D:\iot\SmartLife\smarttimer314833008; py DAI.py
cd D:\iot\SmartLife\musicplayer314833008; py DAI.py
cd D:\iot\SmartLife\posemonitor314833008; ..\.venv-pose\Scripts\python.exe DAI.py
cd D:\iot\SmartLife\triplogger314833008; py DAI.py
cd D:\iot\SmartLife\voiceassistant314833008; ..\.venv-voice\Scripts\python.exe DAI.py
cd D:\iot\SmartLife; py dashboard.py      # http://127.0.0.1:5000/
cd D:\iot\SmartLife\phonegps314833008; py DAI.py
cd D:\iot\SmartLife; .venv-qwen\Scripts\python.exe qwen_tts_server.py   # GPU TTS（選用）
```

手機 GPS：手機開 https://class.iottalk.tw/da/GPS/，每次刷新都會產生新名稱，要在 Project 重新綁定 GPS 物件。

Bulb：https://class.iottalk.tw/da/Bulb/（重新整理後要在 Project 重新綁定）

## 未完成／待確認

- [ ] `.env` 加入 `SPOTIFY_PLAYLIST_URL=`（使用者自己的官方歌單連結）。
- [ ] `music\` 目前只有 3 首自動產生的示範音（`tools\make_demo_music.py`）。真正的音樂請放入合法取得的 mp3/wav/ogg。
- [ ] 選配：/study 自動播放專注音樂（留到 Phase 8 情境整合）。
- [ ] 專案不是 Git repository，修改都沒提交（備份在 `backup\2026-11-23\`）。
- 舊的拆分 DA 資料夾（`idf*`、`*odf`）與 zip 已不使用，不要執行。

## 下一個具體工作

1. 使用者在鏡頭前完成 Phase 5 的 NOT_RUN 驗收（步驟見上方）。
2. Phase 6 GPS：先查上課平台既有的 GPS/Smartphone Cyber Device（class.iottalk.tw 首頁 Cyber Devices 有 GPS、Smartphone）提供哪些 IDF 和格式；能用就優先沿用。
3. 不能用的話，自建 HTTPS 手機定位網頁（watchPosition）→ DF Location-I_314833008 → SQLite 行程、Haversine 距離、Leaflet 地圖。

