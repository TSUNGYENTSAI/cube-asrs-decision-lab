# DQN K=0 — Current-state Relocation 與精確最優參考

協議在執行任何正式 DQN 訓練之前寫定（2026-12-23）；結果寫在文末與
[Research log](../RESEARCH_LOG.md)。改變協議時新增紀錄，不改寫本節。

## 研究問題

1. 在目前資訊條件（K=0）下，比 Nearest 更好的策略**最多**能好多少？
2. 只給 elapsed-time reward，DQN 能學到離最優多近？是否勝過 Nearest？
3. 差距來自哪裡：網路容量、credit assignment（discount）、還是樣本量？
4. 模型學到什麼行為？和 heuristic、PPO 有何不同？

## 固定條件

沿用 [PPO K=0 契約](PPO_CURRENT_STATE.md)：3×3×4、27 個同質 bins、uniform demand、
100 tasks、Return-to-Source、simulator 與物理時間都不改。
Observation 是同一個 256 維 `role_inventory_v1`，網路寬度與 PPO actor 相同（64→64，改用 ReLU）。
Reward 是 action 後到下一個決策或結束的負 elapsed seconds，最後的 retrieval／return／retract 全數計入。

| Split | Cases | 用途 |
| --- | --- | --- |
| Train | `train` index 1000 起 | 與 PPO extended 相同的 1,600 個 episodes |
| Validation | `validation` index 1000–1039 | 選 checkpoint 與 discount；PPO 階段已看過 |
| Test | `test` index 1000–1199 | 200 cases，之前沒有任何研究使用過；只在設定凍結後執行一次 |

## 精確參考：為什麼 K=0 可以直接解

Bins 同質且需求 uniform，所以 bin ID 對未來沒有資訊。一個決策完全由九個 stack 高度、
source、target slot 與剩餘 tasks 決定；27 bins 共有 19,855 種高度組合。
[`height_model.py`](../../src/asrs/experiments/height_model.py) 對這個有限 MDP 做 backward induction，得到：

- K=0 下任何策略都不能突破的最低期望完成時間。
- 任一固定策略（heuristic 或網路）的**精確**期望完成時間，沒有 workload 抽樣誤差。

它是分析模型，不取代 simulator。測試要求它在三種 occupancy、三種策略的完整 episodes 中，
每個決策狀態與每段 elapsed time 都和共用 simulator 完全相同。

## DQN 設定

Double DQN：online network 選下一個合法 action，delayed target network 評分。
Legal mask 同時用於探索、greedy action 與 target。只有正常完成的 episode 才有 terminal target；
其他 outcome 直接停止該次訓練。設定值見 [dqn_discounts.json](dqn_discounts.json)，沒有做超參數搜尋。

唯一的實驗因子是 discount（每個 relocation 決策折扣一次）：1、.99、.95、.9、.5、0。
γ=1 是與完成時間完全一致的目標；較小的 γ 改變目標，但縮小 value 的範圍。
Value scale 依固定規則 `40 s × min(1/(1-γ), 120)` 決定，不依結果調整。

`episode_source=reduced` 以精確模型產生 episodes，讓多 seeds 可行；`simulator` 使用共用環境。
兩者在相同 seed 下必須得到相同的 transitions 與權重，並以一次完整長度的訓練確認。

## 預先決定的判讀規則

- 每個 (discount, seed) 選 validation mean 最低的 checkpoint；同時報告最後一個 checkpoint。
- 主要 discount = 五個 seeds 的 selected validation mean 平均最低者。
- 主要指標 = selected checkpoint 的精確期望完成時間，以及剩餘差距
  `(policy − optimal) / (random − optimal)`。
- 「勝過 Nearest」= 至少 4/5 seeds 的精確期望低於 Nearest。
- 第二階段：主要 discount 與 γ=1 各以 8 倍 episodes（12,800）重跑五個 seeds，檢查樣本量。
- 容量檢查：同一個網路用 supervised learning 擬合最優 action；若它接近最優，差距就不是容量造成的。
- Test 在共用 simulator 執行，配對比較所有策略；不用 test 結果回頭改設定。
- 所有 runs 都保留並列出，包括失敗與較差的 seeds。

## 修訂 1：目標的表示方式（第一階段結果出來後、第二組訓練前寫定）

第一階段 30 個 runs 全部完成，沒有任何一個接近 Nearest。精確解確認了第一個原因，並提示第二個（待下面的比較檢驗）：

- **每決策折扣會扭曲目標。** Reward 全為負時，多做一次 relocation 就讓後面的成本多折一次。
  即使完美學會，γ=.99 的最優策略也要 4,442.2 s，比 Nearest（4,415.6 s）差；γ=.9 為 4,481.4 s，
  每 episode 多搬約 8 次。每 **task** 折扣一次則沒有這個誘因：γ=.95 的最優策略為 4,409.2 s。
- **推測：γ=1 的訊號太小。** 最佳與次佳動作差距的中位數是 .53 s，而網路要同時表示 0 到 −4,600 s 的剩餘時間。

因此新增一組受控比較，其他設定全部不變（同樣 1,600 episodes、五個 seeds）：

| Objective | Discount | Task baseline |
| --- | --- | --- |
| `gamma1`（第一階段已執行） | 1 | 無 |
| `gamma1_baseline` | 1 | 46 s |
| `task95` | .95／task | 無 |
| `task95_baseline` | .95／task | 46 s |

Task baseline 對每個完成的 task 加回固定的 46 s（Random 策略平均每 task 時間的整數值）。
寫成 potential `Φ(r) = c(1-γ^r)/(1-γ)` 的差，因此不改變任何策略的排序，只移除「還剩幾個 task」
這個與動作無關的大趨勢。它不是 reward engineering：最終評分仍是未修改的完成時間。

第二階段（8 倍樣本）改為：validation 最佳的 objective，加上 `gamma1` 作為對照。

## 結果與停止點（2026-12-23）

45 個 runs 全部完成。Selected checkpoint 的**精確**期望完成時間（五個 seeds）：

| Policy | Mean s | Best / worst seed |
| --- | ---: | ---: |
| K=0 最優（下限） | 4,406.6 | — |
| 同一網路，以最優 action 監督學習（3 seeds） | 4,408.0 | 4,407.9 / 4,408.0 |
| Nearest | 4,415.6 | — |
| DQN `gamma1_baseline` | 4,496.8 | 4,489.4 / 4,506.9 |
| DQN `task95` | 4,503.4 | 4,481.4 / 4,528.8 |
| DQN `task95_baseline` | 4,503.4 | 4,497.8 / 4,506.6 |
| DQN `decision0` | 4,519.4 | 4,516.6 / 4,522.1 |
| DQN `decision99` | 4,521.7 | 4,509.0 / 4,533.9 |
| DQN `gamma1` | 4,528.6 | 4,510.4 / 4,541.9 |
| PPO 200 iterations，argmax | 4,531.0 | 4,510.9 / 4,547.9 |
| DQN `decision50` | 4,536.1 | 4,528.4 / 4,546.7 |
| DQN `decision95` | 4,536.5 | 4,523.5 / 4,557.6 |
| DQN `decision90` | 4,538.9 | 4,521.5 / 4,551.3 |
| PPO 200 iterations，sampled | 4,546.7 | 4,535.0 / 4,556.0 |
| Emptiest / Random | 4,594.4 / 4,640.9 | — |

- PPO 為既有設定加跑 seeds 43–46（共五個），使用最後一輪 checkpoint，沒有 validation 選擇。
- 沒有任何 DQN run 勝過 Nearest；在這個設定下，完美策略也只能比 Nearest 快 9 s（.2%）。
- 不是容量問題：同一網路有答案時可到 4,408 s。差距在於從 elapsed-time reward 試錯的訊號太弱：
  最佳與次佳 action 差距的中位數 .53 s，單一決策間隔的 SD 為 29 s。
- Task baseline 讓 γ=1 平均改善約 32 s，方向支持「value 範圍過大」的推測，但不足以接近 Nearest。

**當時未執行：** 8 倍樣本的第二階段（後來完成，見修訂 2）與 200-case test。DQN 沒有使用 test cases：
精確期望值已經沒有抽樣誤差，test 不會增加資訊。
第一階段原始 run 使用較早的設定格式；`dqn_discounts.json` 是同一組設定的現行格式。

## 修訂 2：補完 8 倍樣本（執行前寫定）

Owner 要求收尾既有實驗。只執行原協議已承諾的一輪：validation 平均最佳的 `gamma1_baseline` 與對照
`gamma1`，各五個 seeds、12,800 episodes，其他設定完全不變（[dqn_extended.json](dqn_extended.json)）。
目的只有一個：判斷「樣本不足」能解釋多少差距。無論結果如何，之後不再調整 DQN。

### 結果

10 個 runs 全部完成（`artifacts/dqn/training/268d0693-60bd-45c6-8dbf-92222ac245c4`，每 run 約 152 萬次決策；
精確成本在 `artifacts/dqn/exact-extended.json`）。

| Objective | 1,600 episodes | 12,800 episodes | Best / worst seed（12,800） |
| --- | ---: | ---: | ---: |
| `gamma1_baseline` | 4,496.8 | 4,485.0 | 4,478.1 / 4,494.1 |
| `gamma1` | 4,528.6 | 4,499.8 | 4,491.7 / 4,516.2 |

8 倍樣本有幫助，但只縮小約 12 秒與 29 秒；與最優仍差 78 秒，55 個 DQN runs 沒有一個勝過 Nearest。
樣本不足只解釋一小部分差距。這不證明 DQN 在任何設定下都學不會：只測了一組超參數與一種網路寬度。
DQN 到此停止。
