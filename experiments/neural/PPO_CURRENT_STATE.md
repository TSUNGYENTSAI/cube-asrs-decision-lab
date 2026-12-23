# PPO K=0 — Current-state Relocation

第一階段為 Single Iteration Inspection（8 episodes）及 Pilot（20 iterations / 160 episodes）。
這是探索性訓練；正式多 seed baseline、held-out 評估與 checkpoint selection 尚未決定。
目前本機執行紀錄見 [Research log](../RESEARCH_LOG.md)。

## 固定研究邊界

3×3×4、27 個同質 bins、單車／WS、100 retrieval tasks，固定 Return-to-Source。
九個 destination actions，合法性由共用 simulator 提供 mask。
初始庫存使用既有 `scenario_partition("train", ...)` 的 randomized Reference（27 bins），
需求為 uniform；inputs 從 partition index 1000 開始並完整保存。
K=0 policy 不接收 workload 或 future IDs；不是 demand prediction 研究。

## Observation：Role-based slot-level，256 維

`RoleInventoryEncoder` 位於 `src/asrs/experiments/ppo_observation.py`。

| Field | Shape | Meaning |
| --- | --- | --- |
| occupancy | 9×4 | Slot occupied flags |
| current_roles | 9×4×2 | Current target / blocker flags |
| future_roles | 9×4×3 | Ordered future roles；K=0 全零 |
| source | 9 | One-hot source |
| stacks | 9×3 | Distance/4, height/4, free/4 |
| remaining_tasks | 1 | `(task_count-task_index)/task_count`，含當前 task |
| future_valid | 3 | K=0 全零 |

Slot 由 bottom-to-top，stack 依 action order。Legal mask 為獨立 bool tensor，不加入 features。
保留空間結構和角色關係，不保留任意 Bin ID；不使用 learned embedding。
一致重命名所有 Bin ID 或互換普通 Bin ID 都得到完全相同的輸入。
這個 invariance 以同質 bins / uniform demand 為前提；尚未證明 sample efficiency 改善。
K=3 欄位僅預留，尚未實作 future-aware training。

原 `CurrentInventoryEncoder`（V0, 1,204 維 one-hot）保留作未來對照，這次不訓練或比較 V0。
Context progress 由 persistent lifecycle 提供；舊 records 的未知 progress 不補造數值，PPO encoder 拒絕未知 progress。
Task index 不等於 decision index；task 可以沒有 relocation。

## Reward、完整 episode 與 GAE

Reward 是 action 後到下一個 decision / terminal 的負 elapsed seconds，γ=1。
最後 reward 包含剩下的 retrieval / return / retract。
首個 decision 前的 prefix 分開記錄，完整 completion time 含 prefix。
無 decision 的 episode 保留完整成本，不虛構 gradient sample。

只有正常完成的 episodes 才建立 GAE，terminal value=0。
每個 episode 獨立倒推 TD error、GAE(lambda=.95)、Monte Carlo return-to-go。
Critic target = old value + raw GAE；不是 normalized advantage 或一般 MC return。
整批 rollout 用 population std（correction=0, epsilon=1e-8）正規化 advantage 一次，
後續四個 update epochs 使用相同的固定 targets / old log probabilities。
沒有 BatchNorm layers。整批沒有 decisions 時停止，不能執行 PPO 更新。

非法動作、模型錯誤或 horizon/wall 中止：保存 `failure.json`、模型與可用的 episode 診斷，
立刻停止整次研究，不重試，不拿短失敗軌跡取得較好的 return。

## 模型與已確認的訓練設定

Independent actor / critic，沒有共享參數。Actor 256→64→64→9，critic 256→64→64→1。
Hidden Tanh、linear output；使用 PyTorch Linear default initialization 並記錄。
Critic prediction 是 scaled value，scale 固定 1,000 秒；GAE 仍以秒計算。
Value output 沒有 [-1,1] 限制；Tanh 不保證 policy update 穩定或優於 ReLU。

| Setting | Value |
| --- | --- |
| Rollout | 8 complete 100-task episodes |
| Actor / critic optimizer | Independent Adam，lr=3e-4，betas=(.9,.999)，eps=1e-8 |
| GAE lambda / gamma | .95 / 1 |
| Clip ratio / entropy coefficient | .2 / .01 |
| Update epochs / minibatch | 4 / 128 decisions |
| Gradient clip | Actor / critic 各自 global L2 norm .5 |
| Critic loss | .5 × mean squared scaled value error |
| KL | Diagnostic only，沒有 KL early stopping |
| Initialization/action/minibatch seed | 42；action 與 minibatch 使用獨立 RNG streams |
| Runtime | CPU，one PyTorch thread，版本與實測 wall time 保存 |

Actor loss = negative mean clipped surrogate - .01 × mean entropy。
Ratio clipping 是更新誘因，不是硬限制 ratio 的範圍。

## 執行與可檢視證據

```bash
uv run --locked --extra neural asrs-ppo --config experiments/neural/ppo_inspection.json
uv run --locked --extra neural asrs-ppo --config experiments/neural/ppo_pilot.json
```

CLI 預設重用相同設定且完整的本機 study；修改實作後以 `--force` 重新執行。
快取不比對 source fingerprint；必須檢視原始 source metadata，不能把舊結果當作新實作的證據。

Inspection / Pilot 使用相同 seed 與前八筆 inputs，因此 pilot 第一輪應完全重現 inspection。
這是刻意的重現檢查，不是兩個獨立 replicas。Pilot 後續每輪使用新的 train inputs。
每次從初始化開始；checkpoint 提供凍結推論，不包含 optimizer resume。

每個 `artifacts/ppo/training/<id>/` 保存：

- `config.json`、`inputs.json`、`initial.pt`：設定、source/runtime、真實場景與 workloads。
- `iterations/NNNN/episodes/`：原生、可 replay 的完整 episodes。
- `rollout.json`：每筆 raw context、old outputs、reward、TD / GAE / MC return、固定 targets。
- `update.json`：before / after probabilities、values、objectives、KL、histograms，以及每次 minibatch loss / gradient norm。
- `after.pt`、`summary.json`：該輪 checkpoint 與摘要；全階段完成才發布 `report.json`。

`notebooks/ppo_relocation.ipynb` 可選一筆真實 decision，檢查同一次更新前後的概率、ratio、
value、entropy、clipped/unclipped objective；並顯示 pilot curves、Tanh 飽和、梯度 clipping、advantage / value distributions。
Snapshot after metrics 在更新後對原 rollout 重算；實際 minibatch losses 另外列出，兩者不混稱。
HTML 在 repo 外 `../generated/ppo_relocation.html`，Git notebook 無 outputs。

訓練 completion curve 同時改變 workloads 與 policy，不能單獨支持 held-out improvement、
convergence 或勝過 Nearest / Random。正式比較預算與 selection protocol 留待 pilot 後共同決定。

## 驗證與歷史 preflight

測試覆蓋 ID 置換不變性、角色位置保留、reward ledger / final tail、GAE terminal boundary、
固定 normalized targets、多 epochs、mask、兩個網路更新、checkpoint 輸出重現與異常停止。
舊 V0 return-scale preflight：`artifacts/ppo/return-scale/c62097bd-7630-49d5-a90c-d47fc7cb0980/report.json`。
那九條非訓練軌跡的 MC return 範圍 -4,805 至 -34 秒，是歷史 one-hot 診斷，不是本輪 role-based 學習結果。

方法來源：[PPO](https://arxiv.org/abs/1707.06347)、[GAE](https://arxiv.org/abs/1506.02438)。
論文 benchmark 結果不是本 ASRS 的證據。

## 固定 validation comparison 與 200-iteration follow-up

使用者授權將 budget 延至 [200 iterations](ppo_extended.json)，從相同 seed / initialization
重跑，共 1,600 episodes；其餘 optimizer、rollout、reward、architecture、observation 都不改。
這是探索性預算，不是收斂標準，也沒有 optimizer resume。
前 20 輪應重現原 pilot；比較數值 update diagnostics，不比較 wall time / UUID。

[Evaluation 設定](ppo_evaluation.json) 固定 40 個 validation cases，index 1000–1039、
每條 100 tasks；seed namespace 與全部 training cases 分離。
比較 Random、Nearest、Emptiest、PPO 初始化及第 20 輪；第 200 輪完成後也在同組 cases 評估。
既有 BC Nearest checkpoint 只做 frozen evaluation，不重新訓練；它用來確認先前監督式模型能否
在相同 workloads 重現 Nearest，不當作 PPO architecture / sample efficiency 的證據。
PPO **sample 為主**、argmax 為獨立診斷，不混成同一條策略曲線。
每個 case 使用 policy seed `42+case_index`；各 checkpoint 同 seed，軌跡分歧後不宣稱逐決策配對。
沒有在 validation 自動選擇最好的 checkpoint；後續用這些結果做決策後，它們不再是 untouched test。

```bash
uv run --locked --extra neural asrs-ppo --config experiments/neural/ppo_extended.json

uv run --locked --extra neural asrs-ppo-evaluate \
  --config experiments/neural/ppo_evaluation.json \
  --training artifacts/ppo/training/<pilot-id> --iterations 0 20 \
  --bc-checkpoint artifacts/neural/runs/<bc-run-id>/best.pt

uv run --locked --extra neural asrs-ppo-evaluate \
  --config experiments/neural/ppo_evaluation.json \
  --training artifacts/ppo/training/<extended-id> --iterations 200 --without-baselines
```

Evaluation 預設保存在 `artifacts/ppo/evaluation/<id>/`，含 resolved inputs、checkpoint 來源、
raw episodes、逐 relocation 行為、逐決策 critic predictions / MC returns 與摘要。
使用相同設定、training directory、checkpoint iterations 的完整快取；`--force` 新建證據。
`compare_evaluations` 僅在 controls / inputs digest 一致、policy-case 不重複時合併。
每個策略每個 case 都正常完成才發布 report；異常保存 failure 後停止，不省略困難 cases。

| Metric | 計算方式 |
| --- | --- |
| Completion time | 完整 episode 秒數，含 prefix 和最後 return / retract |
| Mean relocation distance | 使用 context 既有 source→destination Manhattan 格數，episode 內取平均，再 episodes 等權平均；零 relocation 為 null |
| Relocation count | Episode blocker 搬運次數，不含 target retrieval / return |
| Stack height variance | 每個 task return / retract 完成時九個 stack heights 的 population variance，再平均該 episode 的 tasks |
| Fixed Nearest agreement | 與 `(distance, stack rank)` 固定 tie-breaking 所選 action 完全相同的比例 |
| Tie-aware min-distance agreement | 選到任一最短距離合法 action 的比例 |
| Probability mass on min distance | PPO actor 對所有最短距離合法 actions 的 masked probability 總和 |
| Probability on fixed Nearest | PPO actor 對固定 tie-broken Nearest action 的 masked probability |
| Excess relocation distance | 實際選擇距離減去當下合法候選的最短距離 |

使用固定 task 邊界量測 variance，避免不同策略的 decision 數量決定量測權重。
比較以 episode 為統計單位，報告 matched-case deltas / SD / wins；tasks 與 decisions 不是獨立 replicas。
這些 aggregate features 類似某 heuristic，不足以證明兩者逐筆使用相同決策規則。

## Critic vs Monte Carlo return 與 progress-only baseline

對 frozen **sampled policy** 的每個 visited decision 保存當時 critic prediction 和之後
全部真實 rewards 的 MC return-to-go（γ=1），不使用 GAE targets，也不以 argmax return
評分 sampled-policy critic。每個 state 只有一次 rollout，非精確 expected value。

`experiments/ppo_value_diagnostics.py` 使用前 20 個完整 evaluation episodes 擬合
`intercept + slope × remaining_tasks`，在後 20 個完整 episodes 評分；沒有額外 RL training。
Least squares 和 scoring 都讓每個非空 episode 等權（decision weight=1/該 episode decision 數）。
報告 RMSE / MAE / bias / R²。無 decisions 的 episodes 明確列出，不發明 value samples。

Notebook 加入 critic / progress-only prediction vs MC return，依 Remaining Tasks 著色。
另將 scoring 資料依相同 Remaining Tasks 各自去均值後，檢查 centered correlation / RMSE。
後者是描述性診斷，其 group means 來自 scoring 資料，不是獨立驗證的新 predictor。
即使比 progress-only 好，也無法單獨把效果歸因於 inventory；target / blocker / source、
action randomness、value bias 都可能影響結果。高整體 R² 本身不證明 inventory understanding。

## 本輪實際結果

200-iteration run：`artifacts/ppo/training/8e83b4e7-5b29-46c5-959b-5914dbfa42d0`。
完成 1,600 episodes / 192,595 decisions，wall time 1,358.63 秒；前 20 輪與原 pilot
的 update diagnostics 和 checkpoint weights 完全相同。

固定 40-case validation 顯示 sampled PPO completion time：初始化 4,616.18 秒、
第 20 輪 4,668.95 秒、第 200 輪 4,577.40 秒；Nearest 為 4,419.40 秒。
第 200 輪相對初始化 matched mean -38.775 秒、勝 23/40；相對 Nearest +158.0 秒、勝 8/40。
其平均 relocation distance 為 1.7254，介於 Random 1.9975 與 Nearest 1.1536；
relocation count 122.9，height variance 1.2837。這支持距離行為開始朝 Nearest 移動，
但不支持已學到 Nearest、Emptiest 或更佳 completion policy。

更直接的逐決策診斷顯示，sampled PPO 的 tie-aware min-distance agreement 從初始化 .391、
第 20 輪 .378 升至第 200 輪 .568；actor 放在所有最短距離 actions 的 probability mass
從 .387 升至 .573，mean excess distance 從 .881 降至 .571。第 200 輪確實學到距離重要性，
但仍沒有學成 Nearest。Frozen BC checkpoint
`artifacts/neural/runs/a1467e53-296f-487c-969e-edb1c416c1f4/best.pt` 在同 40 cases
的 completion 與全部 Nearest 行為指標完全一致；因其 observation / architecture 不同，
這只證明既有 BC 路徑能表示 Nearest。

目前 evaluation evidence：
`artifacts/ppo/evaluation/ee9849cf-4cb6-48fe-9ed2-fe97658d56c6`（baselines、BC、PPO 0/20）與
`artifacts/ppo/evaluation/51fbfcdc-d39c-469f-bef6-c753244a858c`（PPO 200）。

第 200 輪 sampled critic 在後 20 validation episodes 對 MC return 的 episode-equal-weighted
RMSE=174.88 秒、R²=.982；progress-only 為 179.34 秒、R²=.981。
Within-progress centered correlation=.102，差異很小，只能視為待多 seeds 驗證的弱訊號。
完整表格、limitations 與 artifacts 路徑見 `experiments/RESEARCH_LOG.md`。
