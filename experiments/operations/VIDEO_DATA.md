# ASRS 影片數據包

一台機器人在 3×3×4 倉儲處理訂單的模擬結果，全部是合成情境。這個資料夾由 `scripts/export-video-data.py`
從已完成的實驗產生，可以重複執行；原始檔案沒有修改。

## 先看 3D

需要一個本機網頁伺服器，直接點開 HTML 檔不會動：

```
cd asrs-video-data
python3 -m http.server 8080
```

然後開啟 `http://localhost:8080/3d/`。可以選案例、並排比較兩個策略、拖動時間、旋轉視角。
網址會記住案例、策略與時間，例如 `http://localhost:8080/3d/?case=batch-day&left=baseline&right=planner_finish&t=1200`。
頁面載入時會核對 digest，結果被改過就拒絕播放。`3d-source/` 是頁面的 TypeScript 原始碼（three 0.180.0）。

## 可以講的結論

「條件」不同的數字不能放在同一張比較圖裡。`±` 是配對差的一個標準誤。

| 結論 | 數據檔 | 樣本與條件 | 對照組 | 不能推論到 |
| --- | --- | --- | --- | --- |
| Nearest 離最優只差 0.2%（4,416 vs 4,407 秒）；55 個 DQN、5 個 PPO 都沒有贏 | `stats/relocation_policies.json` | 精確期望值；**未來未知**；先到先做、放回原位 | 精確最優 | RL 在其他決策無效；失敗原因沒有被分離 |
| 放得高的 stack 現在省 2.0 秒，之後賠 2.1 秒 | `stats/relocation_anatomy.json` | 40 天、3,000 個決策；未來未知 | 每個選項的精確值 | 自由放回的情況 |
| 74 → 41 分鐘（−44.6%）；兩條規則 46 分鐘 | `stats/interactions.json`，`uniform/*` | 100 天 × 100 張；**訂單全部已知** | `uniform/baseline` | 訂單會合併的系統；即時訂單 |
| 訂單不重複時 21 → 15 分鐘（−27.6%） | 同上，`distinct/*` | 100 天 × 27 張；全部已知 | `distinct/baseline` | 同上 |
| 問題放大後 Nearest 輸給 Emptiest（+186 秒變 −71 秒） | `stats/rule_map_test.json`，`uniform_27bins_{1,100}visible/*` | 100 天 × 100 張 | 同一天的另一條規則 | 反轉的原因，沒有檢驗 |
| 最忙時平均等待少 69%，最閒時只少 5 秒 | `stats/operating_modes.json` | 100 天 × 100 張，四種到達速度 | 各條件的 `baseline` | 長期穩定性 |
| 需求有規律時預測省 9–21%；過時的預測慢 379 秒 | `stats/information_{hotspot,family}.json` | 歷史 1,000 筆；每次只看得到目前的訂單；往後看 8 筆 | `rollout:none` | 真實訂單；「神經網路沒用」 |
| 預測能拿回「已知後 8 筆」效益的 83–85%（熱門）、44–47%（關聯） | `stats/matched_horizon.json` 與 `stats/oracle_horizon.json`，`*_h16` | 看到結果後才加的診斷；歷史 1,000 筆；往後看 16 筆 | `none_h16` | 聯合最優的上限；往後看 8 筆的結果 |
| 一條規則用到底，平均只多花 0.4%，最差 2.3% | `stats/rule_map_{validation,test}.json` | 36 種情境 × 12 條規則 × 100 天；在 validation 選、test 評分 | 每種情境各自的最佳規則 | 這 12 條以外的策略 |

完整說明在 `docs/REPORT.md`，每個鏡頭的建議與限制在 `docs/VIDEO_MATERIALS.md`。

## 欄位

**`runs/index.json`**：8 個案例與各自的策略。`index.case_index` 是那一天的編號，`index.selection` 是挑選方式。

**`runs/<案例>/<策略>.json`**：一天的完整過程，時間單位都是毫秒（模擬時間）。

| 欄位 | 意思 |
| --- | --- |
| `orders[]` | `bin` 要取的箱子、`release_ms` 訂單出現的時間 |
| `rows[]` | 依執行順序，每張訂單的開始、送達（`delivered_ms`）、放回完成（`finished_ms`）、原位置、放回位置、當時壓在上面的箱數（`blockers`） |
| `decisions[]` | 依序的決策：`order` 選第幾張、`relocate` 擋路箱搬到哪個 stack、`place` 放回哪個 stack |
| `intervals[]` | 機器人的每個動作：`start`、`due`、從哪個位置到哪個位置，中間是等速直線 |
| `intervals[].purpose` | `blocker` 搬開擋路箱、`target` 取目標箱、`return` 放回 |
| `scenario.stacks` | 開始時的庫存，由下往上 |
| `custody[]` | 每次抓起或放下之後（時間 `t`），每個 stack 的箱子、機器人手上（`cargo`）與工作站（`ws`）的箱子；由後端從動作重建並核對 |
| `final_stacks`、`digest` | 最終庫存，以及用來核對內容的 SHA-256 |

**`geometry.json`**：平面座標的單位是一格；箱子高 1。`grip_z` 是夾具高度，等於被夾箱子的頂面；移動時固定在 5。
`motion_ms_per_unit` 是每移動一格、每升降一層、每次抓放的時間。

**`stats/*.json`**（實驗）：`days["條件/策略"]` 內每個陣列有 100 個值，第 k 個值是編號 `first_index + k` 的那一天；
同一個 k 在所有策略之間是同一天，可以直接相減。單位在欄名：`_s` 是秒，`relocations` 是翻箱次數，
`same_bin_in_a_row` 是連續兩次取同一箱的次數。`oracle_horizon` 與 `matched_horizon` 是看到結果後才加的診斷，
planner 往後看 16 筆，不能和往後看 8 筆的 `information_*` 混在一起計算比例。

**`provenance.json`**：commit、每組實驗的參數、run id、原始檔的相對路徑與程式碼 SHA-256。
`uncommitted_changes: true` 表示產生結果的程式還有一部分沒有 commit，以程式碼 SHA-256 為準。
每一天的亂數 seed 是 `3 × 編號 + {train: 0, validation: 1, test: 2}`。

## 沒有測量的事

多機、壅塞、多工作站、工作站處理時間、合併同一箱的訂單、deadline、補貨、真實訂單、長時間運轉、
端到端神經策略，以及 planner 離聯合最優還有多遠。
