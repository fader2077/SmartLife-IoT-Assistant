# 組員上手指南

給 SmartLife Desktop 組員：怎麼把程式拿下來、怎麼跑、哪些東西不能碰。功能總覽見 `README.md`。

## 先看這三條

1. **不要直接跑 `py start_all.py` 或任何 `DAI.py`**，除非已經跟組長講好。每個 DA 資料夾的 `SA.py` 裡有固定的 `device_id`（UUID）。同一個 UUID 同時在兩台電腦跑，IoTtalk 會互搶，正在 demo 的裝置會壞掉。
2. **金鑰和密碼不在 GitHub 上。** `.env`（Discord Bot token）、`pass.txt`（IoTtalk 專案密碼）、`openweatherapi.txt`、`Client Id.txt`、`Client Secret.txt` 都被 `.gitignore` 排除了。需要的話私下跟組長拿，**不要 commit、不要貼到群組或截圖裡**。
3. **Bulb 只綁自己的那顆。** IoTtalk 的候選清單裡有別組的燈泡，綁定時一定要比對完整名稱（例如 `d788.Bulb`）。

## 0. 系統長什麼樣子：三個介面

所有操作都經過 IoTtalk：任一介面下的指令 → IDF → Join → ODF → 裝置，裝置回報再經 IoTtalk 回到介面。

| 介面 | 網址／位置 | 用途 |
|---|---|---|
| **Web Dashboard（主控台）** | http://127.0.0.1:5000/ （跑系統的那台電腦） | 主要操作介面，11 個分頁，下面有截圖 |
| **Discord Bot `laoda`** | 課程伺服器 `#iottalk` 頻道 | 第二操作介面，斜線指令，例如 `/light red`、`/study 25`、`/weather` |
| **IoTtalk 專案 GUI** | https://class.iottalk.tw/ → 專案 `SmartLife_314833008` | 看裝置綁定和 Join 連線，Demo 和報告要截這頁 |

截圖裡模糊的地方是私人資訊（住家地區、通勤、程式使用紀錄、Discord 訊息、攝影機畫面），不是壞掉。

### Web Dashboard

| 分頁 | 內容 |
|---|---|
| 總覽 | 裝置在線狀態、IoTtalk 資料流、最新 Discord 訊息 |
| 生活 | Bulb 燈光、M2 氣象、專注計時器、情境、本機音樂、待辦 |
| 電腦 | PC Monitor、生活紀錄、桌面控制、姿態辨識 |
| 娛樂 | 塔羅、梗圖、學習扭蛋 |
| 行情 | 幣安和台股報價、價格警示 |
| 資訊 | 天氣、地震、交通時刻、匯率新聞、演唱會 |
| IoTtalk | 專案接線圖、Bulb 實際收到的值、Simulation、虛擬遙控器 |
| 自動化／流程設計 | 情境規則（在 IoTtalk Join 函式判斷）、自訂流程 |
| 紀錄 | Discord 訊息和系統事件紀錄、文字指令 |
| 設定 | 住家地區、安靜時段、音樂、主題 |

**總覽**
![總覽](docs/team/overview.png)

**生活**：點色塊就會經 IoTtalk 改 Bulb 顏色
![生活](docs/team/life.png)

**電腦**
![電腦](docs/team/pc.png)

**IoTtalk**：Dashboard 直接畫出 IoTtalk 專案的真實接線
![IoTtalk](docs/team/iot.png)

**自動化**
![自動化](docs/team/auto.png)

<details>
<summary>其他分頁截圖（娛樂、行情、資訊、流程設計、紀錄、設定）</summary>

![娛樂](docs/team/fun.png)
![行情](docs/team/market.png)
![資訊](docs/team/info.png)
![流程設計](docs/team/flows.png)
![紀錄](docs/team/logs.png)
![設定](docs/team/settings.png)

</details>

### Discord

Bot 回覆的內容和 Dashboard 一樣，都是裝置經 IoTtalk 回報的結果：

![Discord](docs/paper/figs/dc_study.png)

### IoTtalk 專案 GUI

左邊是 IDF，右邊是 ODF，中間是 Join：

![IoTtalk 專案](docs/shots/iottalk_project.png)

## 1. 安裝（約 10 分鐘）

需要：Windows、Git、Python 3.13（`py --list` 要看得到 3.13）。

```powershell
git clone https://github.com/fader2077/SmartLife-IoT-Assistant.git
cd SmartLife-IoT-Assistant
py -3.13 -m pip install -r requirements.txt
```

姿態辨識是選配，需要另一個虛擬環境：

```powershell
py -3.13 -m venv .venv-pose
.venv-pose\Scripts\python.exe -m pip install -r requirements-pose.txt
```

## 2. 不連 IoTtalk 也能做的事（隨時可以跑）

離線測試會模擬 IoTtalk，不碰真的裝置、不發 Discord 訊息：

```powershell
$env:PYTHONIOENCODING = "utf-8"
py tests\test_smart_timer.py
py tests\test_dashboard.py
py tests\test_pc.py
```

完整測試清單在 `.github\workflows\ci.yml`。每次 push 之後，GitHub Actions 也會自動跑一遍。

改 Dashboard 前端（React）：

```powershell
cd web\app
npm install
npm run dev        # 開發模式
npm run build      # 輸出到 web\dist，dashboard.py 讀這裡
```

## 3. 跑完整系統（跟組長講好再做）

同一時間只能有**一台電腦**跑完整系統。

1. 組長先在自己的電腦執行 `py start_all.py stop`，停掉所有服務。
2. 從組長那裡私下拿到 `.env` 和 `pass.txt`，放在專案根目錄。
3. 瀏覽器開 IoTtalk 專案 `SmartLife_314833008`（https://class.iottalk.tw/），確認專案是開啟狀態。
4. 開 Bulb 網頁 https://class.iottalk.tw/da/Bulb/ ，記下分頁標題的名稱。
5. 啟動全部服務並綁定：

```powershell
py start_all.py                          # 啟動全部，當掉會自動重啟
py iottalk_rebind.py                     # 自動補綁我們自己的裝置
py iottalk_rebind.py --bulb xxxx.Bulb    # 換成第 4 步看到的名稱
```

6. 驗收：開 Dashboard http://127.0.0.1:5000/ ，或在 Discord `#iottalk` 頻道下 `/light red`，Bulb 網頁應該變紅。
7. 用完執行 `py start_all.py stop`，並通知組長可以開回去了。

### 手動一個一個啟動時的順序

1. IoTtalk 專案開啟，Bulb 網頁打開。
2. 接收端 DA（各資料夾裡 `py DAI.py`）：`weatherreceiver314833008_v2`、`timerbridge314833008`，接著是 `smarttimer`、`musicplayer`、`pcagent`、`funhub`、`marketwatch`、`scenecontroller`、`infohub`、`autoengine`、`remotecontrol`（資料夾名稱後面都接 `314833008`）。姿態辨識用 `..\.venv-pose\Scripts\python.exe DAI.py`。
3. 送出端 DA：`m2hw7314833008`、`discordbridge314833008`。
4. 介面：`py bot.py`、`py dashboard.py`。
5. 綁定和驗收：同上面第 5、6 步。

## 4. 改程式的規則

- 用分支開發：`git switch -c 你的名字/功能名稱`，做完開 Pull Request，不要直接 push 到 `main`。
- 改 IoTtalk 的 Join 或函式之前先在群組講。改完要執行 `py iottalk_snapshot.py --save` 更新基準。
- 不要新建帶版本號的裝置（`_v3` 之類）。現有名稱裡的 `_v2` 要保留。
- Discord 斜線指令已經 100 個，是上限。新功能要併進既有指令的選項裡。
- 刪除、關程式這類破壞性操作只能動測試資料夾 `pc_test\`。
- 錄影和截圖不能有私人資訊：臉、帳號、歌名、檔案路徑都不行。
- 做完一個功能要更新 `PROGRESS.md` 和 `CHANGELOG.md`。

## 5. 跨組介接

給別組看的規格在 [`docs/INTERFACE.md`](docs/INTERFACE.md)：我們公開哪些 IDF/ODF、怎麼接、轉換函式範例。找到要接的組，就把這個連結給他們。

開發細節和歷史紀錄見 `AGENTS.md`、`PROGRESS.md`。
