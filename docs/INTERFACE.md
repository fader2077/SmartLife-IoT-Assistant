# SmartLife 跨組介接規格（SmartLifeLink_314833008）

SmartLife Desktop 是電腦端的「生活中樞」：我們知道使用者現在在讀書還是休息、人在不在座位上、房間空氣舒不舒服。這些狀態用簡單型態（整數、字串）公開給其他組；其他組的感測結果也可以送進來，我們會貼到 Discord、顯示在 Dashboard，並且能當成自動化規則的條件。

- IoTtalk 伺服器：https://class.iottalk.tw
- Device Model：`SmartLifeLink_314833008`
- Device Name：`smartlifelink314833008`（在我們的電腦上執行）

## 我們送出的 IDF（接到你們的 ODF）

| DF 名稱 | 型態 | 範圍 | 意思 | 什麼時候送 |
|---|---|---|---|---|
| `FocusMode-I_314833008` | int | 0–2 | 0 待命、1 讀書中、2 休息中 | 改變時立刻送，之後每 10 秒重送一次 |
| `Comfort-I_314833008` | int | 0–100 | 房間舒適度（M2 溫度、濕度、CO₂ 經 IoTtalk Join 37 算出） | 同上；M2 沒資料時不送 |
| `LifeEvent-I_314833008` | string | 見下 | 生活事件 | 只在事件發生時送一次 |

`LifeEvent` 的值：

| 值 | 意思 |
|---|---|
| `STUDY` | 開始讀書（專注計時） |
| `BREAK` | 開始休息 |
| `IDLE` | 計時結束或停止 |
| `AWAY` | 使用者離開座位（Webcam 姿態辨識，本機推論） |
| `BACK` | 回到座位 |
| `POSTURE` | 姿勢不良警告 |

## 我們接收的 ODF（你們的 IDF 送進來）

| DF 名稱 | 型態 | 我們怎麼處理 |
|---|---|---|
| `PeerMessage-O_314833008` | string | 貼到我們的 Discord 頻道（「🤝 別組經 IoTtalk 傳來：…」），Dashboard 顯示最新一則 |
| `PeerValue-O_314833008` | float | Dashboard 顯示；自動化規則可用「別組數值」當條件，例如「別組數值超過 50 就提醒我」 |

輸入限制（保護雙方）：

- 文字最多 120 字，`@` 會被換成全形，不會在 Discord 標記任何人。
- 同一段文字 60 秒內只貼一次 Discord，所以你們的 IDF 每秒重送同一句也不會洗版。
- 數值必須是有限的數字，不是數字的資料會被丟掉；超過 10 分鐘沒更新就視為過期。
- 我們**不接受控制指令**：別組不能透過這個裝置操作我們的電腦、檔案或燈。

## 怎麼接

### 方法 A：你們的專案加入我們的裝置（建議）

1. 在 https://class.iottalk.tw 開你們的專案。
2. 上方 **Model** 選單選 `SmartLifeLink_314833008`，畫面上會出現兩個方塊（左邊 IDF、右邊 ODF）。
3. 點方塊上的齒輪，裝置選 `smartlifelink314833008`。名稱是藍色才代表我們的 DA 有在跑；黑色請先跟我們說一聲，我們開起來。
4. 拉 Join：
   - 我們 → 你們：從 `FocusMode-I`、`Comfort-I` 或 `LifeEvent-I` 拉到你們的 ODF。
   - 你們 → 我們：從你們的 IDF 拉到 `PeerMessage-O` 或 `PeerValue-O`。
5. 型態不同時，在 Join 加 IDF 函式轉換（範例見下）。
6. 告訴我們接好了，雙方一起看 Discord 和 Dashboard 驗收。

### 方法 B：我們的專案加入你們的裝置

給我們你們的 Device Model 和 Device Name，我們在 `SmartLife_314833008` 裡加方塊，拉到 `PeerMessage-O` 或 `PeerValue-O`。適合你們的 IDF 本來就是文字或數字的情況。

> 同一個裝置能不能同時綁在兩個專案，我們還沒有跟別組實測過。第一次接的時候會一起確認；如果不行，就改用另一個方法。

## 轉換函式範例

把你們的數字變成我們 Discord 上看得懂的一句話（Join 的 IDF 函式，接到 `PeerMessage-O`）：

```python
def run(*args):
    if not args or args[0] is None:
        return None
    return "門口感測器：{}".format(args[0])
```

把我們的 `FocusMode` 變成你們燈的顏色（接到你們 RGB 型態的 ODF）：

```python
def run(*args):
    # 0 待命 -> 白、1 讀書 -> 藍、2 休息 -> 綠
    return {0: (255, 255, 255), 1: (0, 0, 255), 2: (0, 255, 0)}.get(args[0], (255, 255, 255))
```

只在事件是 `AWAY` 時才觸發（例如讓你們的蜂鳴器響）：

```python
def run(*args):
    return 1 if args and args[0] == "AWAY" else None
```

## 可以一起做的情境

| 別組有什麼 | 怎麼接 | 效果 |
|---|---|---|
| 燈、LED、螢幕、機器人 | `FocusMode-I` → 你們的 ODF | 使用者開始讀書，你們的燈變藍；休息變綠 |
| 門磁、噪音、PIR、心率等感測器 | 你們的 IDF → `PeerMessage-O` | 感測事件直接出現在我們的 Discord |
| 任何數值（溫度、噪音 dB、人數） | 你們的 IDF → `PeerValue-O` | 我們的自動化規則用它觸發提醒 |
| 需要知道人在不在的系統 | `LifeEvent-I` → 你們的 ODF | 使用者離座（`AWAY`）時你們關燈或暫停 |

## 我們怎麼驗證過

我們自己的專案裡有兩條自我測試 Join（2026-12-08 實測）：

- **Join 40**：`FocusMode-I` → `PeerValue-O`。待命時送 0，Dashboard 收到 0。
- **Join 41**：`LifeEvent-I` → `PeerMessage-O`。開始休息送 `BREAK`，停止計時送 `IDLE`，都經 IoTtalk 回到 Dashboard。我們自己的事件回送時標成「自我測試」，不會貼到 Discord。

Dashboard「IoTtalk」分頁的卡片 75 會即時顯示我們送出和收到的值。
