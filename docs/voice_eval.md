# 語音管線合成語音評估

TTS 合成語音（非真人）→ faster-whisper small（CPU int8）→ assistant.parse，比對預期意圖與參數。

| 聲線 | 條件 | 意圖完全正確 | 平均每句 STT+解析秒數 |
|---|---|---|---|
| Yating | clean | 23/23（100%） | 1.50 |
| Yating | noise10dB | 23/23（100%） | 1.50 |
| Zhiwei | clean | 23/23（100%） | 1.33 |
| Zhiwei | noise10dB | 23/23（100%） | 1.34 |
| Hanhan | clean | 23/23（100%） | 1.26 |
| Hanhan | noise10dB | 20/23（87%） | 1.27 |

## 失敗案例

| 聲線 | 條件 | 原句 | STT 結果 | 解析意圖 |
|---|---|---|---|---|
| Hanhan | noise10dB | 燈光變藍色 | 燈光點燃著。 | unknown |
| Hanhan | noise10dB | 音量三十 | 音量、暫時 | unknown |
| Hanhan | noise10dB | 新增待辦寫期末報告 | 新增待辦解寂寞報告。 | todo_add |
