# Demo 錄影流程（約 6–8 分鐘）

錄影只展示已通過驗收的功能。本流程獨立於正式報告。

## 錄影前準備（不入鏡）

1. 啟動所有程式（指令見 PROGRESS.md 的「重新啟動指令」）：bot、9 個 DA、dashboard。
2. 開啟 Bulb：https://class.iottalk.tw/da/Bulb/。到 Project 綁定新的 Bulb 名稱，並確認 Simulation 為 OFF。
3. 手機開啟 https://class.iottalk.tw/da/GPS/ 並允許定位，再到 Project 綁定新的 GPS 名稱。
4. Discord 開啟 #iottalk；瀏覽器開啟 Dashboard http://127.0.0.1:5000/。
5. 喇叭音量調到適中；Webcam 對準座位。
6. 為了隱私，錄影時遮住 GPS 地圖（或改用 Demo 地點），以及任何 Token 或密碼視窗。

## 分鏡

| # | 時間 | 畫面 | 操作 | 預期結果 |
|---|---|---|---|---|
| 1 | 0:00 | IoTtalk Project 全景 | 捲動顯示 11 個裝置、14 條 Join，裝置名稱都是藍色 | 說明架構 |
| 2 | 0:30 | Discord + Bulb | /light red → /brightness 50 → /off → /on | 燈泡依序變化 |
| 3 | 1:00 | Discord | /weather | M2 三項數值；說明這是遠端量測，超過 30 秒會標示過期 |
| 4 | 1:20 | Discord + Bulb + 喇叭 | /study_mode demo_seconds:20 | 藍燈、月光奏鳴曲、姿態校準、語音「讀書模式開始」 |
| 5 | 1:50 | 同上 | 等 20 秒 | 「⏰ 專注時間結束」、綠燈、改播蕭邦、語音提醒休息 |
| 6 | 2:20 | Webcam | /sedentary 30 → /posture_start → 低頭 3 秒 → 坐正 30 秒 → 離開再回來 | 姿勢提醒、久坐提醒（語音）、離席與回座 |
| 7 | 3:20 | Discord | /posture_snapshot | 原圖與骨架圖 |
| 8 | 3:40 | 麥克風 | 按 F8 說「播放蕭邦的歌」，再說「現在溫度多少」 | 音樂播放；語音播報 M2 |
| 9 | 4:10 | 麥克風 | 說「用 Spotify 播放無中生有」 | 拒絕並提示 /spotify（說明平台政策） |
| 10 | 4:30 | Discord | /spotify | 官方歌單連結 |
| 11 | 4:45 | 手機 + Discord | /trip_start → 走一小段 → /trip_stop → /trip_history | 距離與 Google Maps 路線（只有自己看得到） |
| 12 | 5:30 | Dashboard | 按顏色、音樂 ⏹、讀書模式 | Discord 出現「🖥️ Dashboard：…」，裝置有反應 |
| 13 | 6:10 | Discord + 全部 | /todo_add 寫報告 → /sleep | 關燈、音樂停止、攝影機釋放、列出待辦、語音晚安 |
| 14 | 6:50 | 結尾 | 架構圖 | 總結 |

## 備案

- 某個裝置沒有反應：照 AGENTS.md §9.5 的除錯順序檢查。最常見的原因是 Bulb 或 GPS 重新整理後換了名稱，要重新綁定。
- 語音辨識不準：改用 /voice_text 輸入同樣的句子，示範後面的流程。
- M2 斷流：如實展示「資料已過期」畫面，這也是設計的一部分。
