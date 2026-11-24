# SmartLife 電腦端全面測試報告

- 測試日期：2026-11-24 08:50–09:05（台灣時間）
- 範圍：電腦端全部服務（bot、Dashboard、10 個 DA、Qwen TTS）、IoTtalk 資料流、Dashboard 與 Discord 畫面。
- 方法：
  - 實機操作一律透過 Dashboard 控制器（`tools\act.py` → `/api/action`）發出。它走的是和 Discord、語音相同的 bot 控制器與 IoTtalk 路徑。
  - Discord 只截圖、不打字，避免影響使用者正在使用的瀏覽器。
  - 截圖使用 Browser MCP；燈泡顏色直接讀取 Bulb 網頁 DOM 的實際 `background-color`。
- 證據：`evidence\fulltest\`（截圖、離線測試輸出、bulb_dom.csv）、`docs\voice_eval.md`、`logs\`。
- 隱私：地圖畫面一律模糊處理；人物影像只使用公有領域照片（`downloads\people\LICENSES.md`）；token 與金鑰不出現在報告或影片中。

## 1. 結果總覽

| 類別 | 項目數 | PASS | 修正後 PASS | NOT_RUN |
|---|---|---|---|---|
| 離線測試套件 | 7 | 7 | — | 0 |
| 實機端到端 | 13 | 11 | 2 | 0 |
| 穩健性（檔案鎖定壓力） | 1 | — | 1 | 0 |
| 未涵蓋（需要手機或真人） | 4 | — | — | 4 |

## 2. 離線測試（7 套）

| 套件 | 環境 | 結果 | 秒數 |
|---|---|---|---|
| test_smart_timer | main | PASS | 2.5 |
| test_gps | main | PASS | 0.2 |
| test_assistant | main | PASS | 0.1 |
| test_dashboard | main | PASS | 0.4 |
| test_music | main | PASS | 2.1 |
| test_pose | .venv-pose | PASS | 8.8 |
| pose_fake_person_eval | .venv-pose | PASS | 39.6 |

同一批核心測試也在 GitHub Actions 與 Docker 容器內通過（commit cc977e2）。

## 3. 實機端到端測試

| # | 項目 | 結果 | 證據 |
|---|---|---|---|
| 1 | 燈光變紅 | PASS | Bulb DOM rgb(252,0,0) |
| 2 | 亮度 50% | PASS | Bulb DOM rgb(125,0,0) |
| 3 | 關燈 | PASS | Bulb DOM rgb(0,0,0) |
| 4 | 開燈 | PASS | Bulb DOM rgb(252,0,0) |
| 5 | 文字「現在溫度多少」→ M2 | PASS | Discord：24.8 度、濕度 66%、CO₂ 417 ppm（03 截圖） |
| 6 | 文字「明天天氣如何」→ Open-Meteo | PASS | 明天毛毛雨，16–24 度，降雨 33%（03 截圖） |
| 7 | 文字「我有點累了，想聽點輕鬆的古典音樂」→ LLM | 修正後 PASS | 第一次 LLM 回傳 classical，清單中沒有這首；修正後回傳 05_Chopin_Waltz_Op69_No1 |
| 8 | 讀書模式 1 分鐘 | PASS | 藍燈（DOM rgb(0,0,252)）、播放 Moonlight、姿態監測啟動、角色顯示「說話中」（04 截圖） |
| 9 | 到期情境 | PASS | `[Scene] study_done`、綠燈 rgb(0,252,0)、自動改播 05_Chopin_Waltz_Op69（05 截圖） |
| 10 | 待辦新增／查詢、音樂下一首／音量 30 | PASS | MusicPlayer 紀錄、Discord（08 截圖） |
| 11 | 手機頁面（Tailscale HTTPS） | PASS | 頁面載入、狀態顯示正常（06 截圖） |
| 12 | 手機鏡頭姿態（以公有領域人像模擬約 3 fps，共 95 張） | PASS | 校準 → 在座 → 快照（原圖與骨架）→ 停止並釋放（07、08 截圖） |
| 13 | 睡前情境 | PASS | `[Scene] sleep`、Bulb DOM rgb(0,0,0)、音樂停止、姿態停止（08 截圖） |
| 14 | 檔案鎖定壓力（30 秒內佔住 175 次） | 修正後 PASS | 寫入 102 次、安全跳過 3 次、崩潰 0 次、氣象資料持續更新 |

## 4. 語音管線（合成語音，非真人）

| 聲線 | 乾淨 | SNR 10 dB 噪音 | 每句秒數 |
|---|---|---|---|
| Yating | 23/23（100%） | 23/23（100%） | 1.5 |
| Zhiwei | 23/23（100%） | 23/23（100%） | 1.3 |
| Hanhan | 23/23（100%） | 20/23（87%） | 1.3 |

- 同音字校正表是針對同一組句子調整的，可能過擬合；真人辨識率尚未評估。
- Qwen3-TTS：18 句全部能被辨識回正確意圖，但數字參數會出錯（例如「二十五」被辨識成「一十五」）。

## 5. 測試中發現並修正的問題

1. **IoTtalk 伺服器重置**（嚴重，影響約 4 小時）：伺服器出現 `Attach failed: Internal Server Error` 後，Project 被關閉，所有裝置被解除綁定，所有 ODF 都停止轉送。
   - 修正：開啟 Project、重啟 10 個 DA 重新註冊、全部重新綁定（Bulb 新名稱為 82d3.Bulb）。
   - 建議：加入資料過期監控，自動在 Discord 告警。
2. **WeatherReceiver 寫檔被鎖定導致整個 DA 停止接收**（嚴重）：Windows 上其他程式正在讀 `weather_state.json` 時，`os.replace` 會拋出 `PermissionError`。這個例外發生在 MQTT 回呼裡，導致 paho 的接收迴圈中止。
   - 修正：寫檔加入重試（WeatherReceiver 與 bot 的 `save_state`），並在 10 個 DA 的 `DAI.on_message` 統一加上例外保護。
   - 驗證：上表第 14 項壓力測試。
3. **LLM 曲名不在清單中**：提示詞改為帶入實際檔名；找不到曲名時改播目前曲目並說明，不再直接失敗。
4. **工具限制**：Bulb 分頁的截圖會逾時，改為讀取 DOM 的實際顏色，影片中依實際數值繪製燈泡。

## 6. 未涵蓋（NOT_RUN）

- 真實手機 GPS 定位與手機鏡頭（需要使用者手機操作）。
- 真人說話的語音辨識率與 F8 熱鍵。
- 在 Discord 實際輸入 Slash 指令：本次刻意不在使用者瀏覽器打字，改用相同的控制器路徑代替。
- 實際走路的行程距離與地理圍欄進出。
