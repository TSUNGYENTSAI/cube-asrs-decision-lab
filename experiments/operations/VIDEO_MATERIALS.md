# 影片素材清單

2026-12-24。整理已驗證、可以直接使用的素材與限制，供規劃分鏡時引用；分鏡本身還沒有決定。
數字來源都在 [REPORT.md](REPORT.md)。回放頁是 `/operations.html`，表中的網址參數接在後面。

## 30 秒短片：草案每一段的素材

| 段落 | 字幕（草案） | 素材 | 還缺什麼／要注意 |
| --- | --- | --- | --- |
| 0–4 秒 | Where should this box go? | `?case=batch-day&left=baseline&right=&t=51`：第 3 張訂單，要先搬開一箱 | 畫面還不會亮起可選的目的地 |
| 4–9 秒 | …within 0.2% of optimal. | Nearest 4,416 s、最優 4,407 s、最好的 DQN 4,485 s（3.1） | 74 分鐘只差 9 秒，並排回放看不出差別，要用數字或長條圖。標明 *future orders unknown* |
| 9–13 秒 | But what if we optimize a different decision? | 同一天拉遠，顯示等待中的訂單 | 畫面還沒有訂單列 |
| 13–21 秒 | Choose the next order. Choose where to return each box. | 順序：`?case=sequence-moment`（同樣兩張訂單交換先後，少翻一箱，省 14 秒）。放回：`?case=return-moment`（現在多 3 秒，下一張少翻一箱，淨省 8 秒） | 兩個特寫是單一時刻的例子，不能拿秒數推算整天 |
| 21–26 秒 | 74 → 41 minutes | `?case=batch-day&left=baseline&right=planner_finish`（73:52 → 40:52） | 見下方「並排鏡頭」。標明 *all orders known* |
| 26–30 秒 | Optimize the right problem first. | 決策範圍圖 | 尚未製作 |

0.2% 與 74 → 41 分鐘的條件不同（未來未知／全部已知），兩個數字不能放在同一張比較圖裡。

## 並排鏡頭：兩個選擇

| | `batch-day` | `no-repeats-day` |
| --- | --- | --- |
| 結果 | 100 張，73:52 → 40:52（−45%） | 27 張，20:55 → 15:07（−28%） |
| 畫面 | 右邊有 63 次放回去又立刻取同一箱。模型不合併訂單，所以這是正常行為 | 每箱只取一次，翻箱 40 → 10 次 |
| 需要說明 | 一句話即可：每張訂單分開處理，沒有合併 | 不需要；可視為訂單先合併之後的情況 |

## 長片可用的案例

| 論點 | 網址參數 | 必須同時說明 |
| --- | --- | --- |
| 最佳規則會反轉 | `?case=narrow-problem-nearest-wins`、`?case=wide-problem-emptiest-wins` | 原因還沒有檢驗，只當作實驗觀察 |
| 積壓時最佳化才值錢 | `?case=busy-online-day&left=baseline&right=planner_waiting` | 有限時間內的結果，不代表長期穩定 |
| 預測有用，過時更糟 | `?case=popular-items-day&left=rollout-frequency_1000&right=rollout-stale_1000` | 需求是合成的，規律很簡單 |

全部素材都是合成情境、一台機器人、模擬時間。
