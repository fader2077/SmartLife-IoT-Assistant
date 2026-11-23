M2 DeviceTalk 生成碼修正版 (2026-11-14)
================================
修正：
(1) 從老師提供的 M2_library 原始 ZIP 加入 sensors.py 到程式根目錄。
(2) safuncs.py 的 M2 感測器實例只初始化一次；保留三個 IDF 回傳邏輯。
(3) 新增拼字正確的 requirements.txt；保留原有 requiremnets.txt。

Windows VS Code / PowerShell 執行：
1. 解壓縮 ZIP，打開內層 m2hw7314833008 資料夾。
2. 終端機切換到該資料夾（內有 DAI.py、SA.py、sensors.py）。
3. py -m pip install -r requirements.txt
4. py DAI.py

預期日誌：
  Connected: Success              (M2 sensor MQTT)
  Register successfully. https://class.iottalk.tw
  Device name: m2hw7314833008
真正的感測數值會透過 IDF 推送到 IoTtalk，每 5 秒一次；
生成程式預設不會逐筆在終端機印出數值。

注意：
- 不要同時執行多份用相同 device_id 註冊的程式。
- 若報 ModuleNotFoundError: sensors，請確認你在有 sensors.py 的資料夾執行。
- 這是靜態修復、未實際連接課堂 IoTtalk 伺服器或 LINE Bot 測試。
- Makefile 原版的 sa.py/iottalkpy 指令與此壓縮包不相符，請用 py DAI.py。
- IoTtalk 頁面仍需綁定註冊後的裝置，之後另外完成 LINE Bot DA。
