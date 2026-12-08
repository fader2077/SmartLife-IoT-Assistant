# SmartLife Desktop

基於 IoTtalk 的 Windows 智慧電腦管理與自動化系統（國立陽明交通大學「物聯網應用設計與實作」期末專題，原名 SmartLife IoT Assistant）。

電腦本身、Bulb、M2 氣象站與計時器都是 IoTtalk 裝置。Discord 與 Web Dashboard 下的每個指令都經過 IoTtalk 的 IDF → Join → ODF 再送到裝置，裝置的事件也經 IoTtalk 回到 Discord、Dashboard 或 Windows 通知。

## 功能

| 模組 | 功能 | 主要指令 |
|---|---|---|
| Bulb／M2 | 燈光顏色亮度、M2 溫溼度與 CO₂（M2 位置未必在電腦旁） | `/light` `/brightness` `/weather` |
| SmartTimer | 讀書／休息計時、暫停、番茄鐘、待辦、提醒、喝水、鬧鐘、睡前模式 | `/study` `/break` `/pomodoro` `/todo_*` `/remind` `/alarm` `/sleep` |
| MusicPlayer | 本機音樂播放；系統音量；Spotify 背景播放控制（Windows 媒體工作階段）與官方歌單連結 | `/music_*` `/pc_volume` `/pc_media` `/spotify` |
| PC Monitor | CPU、RAM、磁碟、網路、程序；很久沒用的程式、CPU 吃滿、記憶體／磁碟提醒、使用時間 | `/pc` `/pc_net` `/pc_usage` `/pc_cleanup` `/pc_disk` |
| Desktop Controller | 專注（最小化聊天／遊戲視窗）、分心上限、Windows 通知、允許清單開程式、清理、下載整理、開機啟動清單、資料夾瀏覽 | `/pc_focus` `/pc_limit` `/pc_open` `/pc_clean` `/pc_downloads` `/pc_startup` `/pc_ls` `/pc_cd` |
| MarketWatch | 幣安即時價格、走勢圖、每分鐘紀錄、漲破／跌破警示、一小時大漲大跌提醒（僅供參考） | `/crypto` `/crypto_history` `/crypto_watch` `/crypto_alert` |
| SmartScene | 讀書／實驗／會議／遊戲／休息／睡前情境、工作區視窗排列（SceneController 裝置） | `/scene` `/workspace` |
| LifeAnalytics | 電腦時間分類與 7 天圖、Defender 狀態（只讀） | `/life` `/health` |
| 報告 | 08:00 早安簡報、22:00 每日總結、週總結、系統體檢 | `/morning` `/daily_summary` `/weekly_summary` `/health` |
| 選配 | Webcam 姿態（本機推論，不錄音、不上傳影像） | `/posture` |

安全原則：刪除、清空、關閉程式等破壞性操作預設只預覽；真正執行只能用 Discord 斜線指令加 `confirm:True`。關閉視窗前會先在本機 `closed_snapshots\` 存一張截圖（不上傳）。

已取消（程式保留為歷史，預設不啟動）：手機 GPS、行程紀錄、語音助理、STT、TTS。

組員第一次拿到專案：先看 [`TEAM_README.md`](TEAM_README.md)（安裝、不能同時跑同一個 DA、金鑰不在 GitHub）。

## 啟動

```powershell
cd D:\iot\SmartLife
py start_all.py            # 啟動全部服務並自動重啟當掉的服務
py start_all.py status
py start_all.py stop
```

Dashboard：http://127.0.0.1:5000/ 。Bulb：https://class.iottalk.tw/da/Bulb/ （重新整理後要在 IoTtalk Project 重新綁定）。

設定放在 `.env`（範本 `.env.example`，不要提交 `.env`）。

## 測試

```powershell
py tests\test_smart_timer.py
py tests\test_pc.py
py tests\test_pctools.py
```

完整清單見 `.github\workflows\ci.yml`。開發紀錄見 `PROGRESS.md`，變更紀錄見 `CHANGELOG.md`，開發規則見 `AGENTS.md`。
