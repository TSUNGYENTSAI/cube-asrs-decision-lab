# 研究階段紀錄

2026-11-25 整理時回填既有本機結果。以下數值來自原有 artifacts，並非本次重構重跑的研究成果。
這份紀錄保留問題、結論與證據位置；完整指標與權重仍由 artifacts 管理。
後續階段沿用此格式，並在執行前記下預算與停止條件。

## Context exploration — 已有閱讀入口

問題：策略在真實 relocation 決策點能看到什麼？
入口：`notebooks/observation_exploration.ipynb`，由同一環境取三個 occupancy cases 的
早／中／晚期 context。這是資料觀察，不是策略優劣或模型品質的實驗。

## Nearest BC / model comparison — 已有探索性證據

問題：能否走通 raw context → encoder → model → masked action → simulator？
Distance V0、Nearest labels、固定 train/validation/test episodes；設定見
[distance_bc.json](neural/distance_bc.json)。比較架構時只改 model。

本機 [三模型比較](../artifacts/neural/comparisons/c392960a-ad23-4ffb-a352-05c667168915/comparison.json)
記錄：固定 Linear validation agreement 100%；learned Linear 在 200 epochs 的選定 checkpoint
為 93.47%；MLP 為 100%，首次達到 validation 100% 為 epoch 127。
該 manifest source 為 `cd6911c`、clean。只有一個 training seed，不支持普遍收斂速度結論。
固定 Linear 已能表達 Nearest，因此 learned Linear 未在預算內達標不能解讀為容量不足。

## Extended Linear — 已有探索性證據

問題：只增加訓練預算，Linear 是否能達標？
固定原始資料、初始化 seed、minibatch 順序與模型，只將 epochs 延長至 2,000；
見 [預算設定](neural/model_comparison.json)。
本機 [延長比較](../artifacts/neural/comparisons/dbabc8bd-de92-471d-9810-12c915c00512/comparison.json)
記錄 Linear 首次達到 validation 100% 為 epoch 1,008，選定 checkpoint agreement 100%。
原三組沿用既有 runs。這支持該設定下的可學習性；前輪 test 已被查看，屬探索性後續。
該 manifest source 為 `cd6911c`、dirty；不能僅靠 commit 精確還原當時未提交程式。

## Relative XY / input order — 已有探索性證據

問題：Distance vs Relative XY 的學習差異，以及 grouped/interleaved 排列差異是否源自初始化？
固定 seeds 42/43/44、200 epochs、Nearest BC、dataset 與 mask。

未對齊初始函數的 [study](../artifacts/observation-representation/dffb8e9f-967d-48cb-a089-218a60985491/study.json)：
grouped 首次 validation 100% epochs 為 [75, 81, 64]，interleaved 為 [63, 70, 64]。
對齊第一層權重欄的 [study](../artifacts/observation-representation/03ec487a-dff9-4e6e-8b29-6759e004604d/study.json)：
兩者皆為 [75, 81, 64]。觀察與「相同資訊的排列可由全連接權重欄重排補償」一致；
不支持 interleaved 在此 MLP 中自動獲得空間鄰接優勢。

[目前設定](neural/representation.json) 使用對齊初始化；若研究未對齊條件，另存設定並記錄新 study。
固定九個 source-relative patterns，尚未證明未見幾何泛化或長期成本改善。

## Parameter budgets — 已有探索性證據

問題：Relative XY 的差異是否只因參數比較多？
固定 grouped XY、seeds 42/43/44、200 epochs；[配對設定](neural/parameter_matched.json)。
證據：[comparison manifest](../artifacts/observation-representation/parameter-matched/63dda0d8-72d8-4b4a-b970-c452ce7ce2e5/comparison.json)。

| 表示與 width | 參數量 | 達到 validation 100% | 首次達標平均 epoch |
| --- | ---: | --- | ---: |
| Distance H32 | 617 | 3/3 seeds | 115.67 |
| Relative XY H22 | 625 | 3/3 seeds | 84.67 |
| Distance H47 | 902 | 3/3 seeds | 99.00 |
| Relative XY H32 | 905 | 3/3 seeds | 73.33 |

這三個 seeds 在兩個量級內都觀察到 XY 較早達標。調整 width 同時改變參數化與最佳化，
近似參數數量不等於架構完全相同，因此結果不足以建立 representation 的單一因果效果。
本階段只讀 validation；沒有新增 untouched test 結論。

程式責任整理後，下一步是選定新的研究問題。
共享候選評分模型仍是候選方向，尚未實作或取得結果。


## PPO K=0 — Single Iteration Inspection 與 Pilot 已執行

問題：能否在共用 ASRS 環境完整追查 PPO 的 rollout / GAE / masked policy update，
並在短 pilot 觀察學習訊號及實測成本？正式策略優劣仍待 held-out、多 seeds 比較。

固定：Role-based slot-level 256 維、K=0；independent 64→64 Tanh actor/critic；
同質 27 bins、randomized Reference inventory、uniform demand、100 tasks、Return-to-Source。
Reward 為負 elapsed seconds、γ=1、prefix 分開，最後 retrieval/return/retract 全數計入。
設定：[inspection](neural/ppo_inspection.json)、[pilot](neural/ppo_pilot.json)；
[完整方法與 artifacts 契約](neural/PPO_CURRENT_STATE.md)。沒有調參或比較其他 representation。

| Stage | Evidence directory under `artifacts/ppo/training/` | Budget / actual decisions | Wall time |
| --- | --- | --- | --- |
| Single iteration | `b5732d22-bb83-4a2e-8ddc-a3a26a2860d4` | 8 complete episodes / 897 decisions | 6.37 s |
| Pilot | `f67c9e33-17f4-425f-9840-1eea5fd67676` | 20 iterations / 160 complete episodes / 19,082 decisions | 133.69 s |

每條 episode 都完成 100 tasks，沒有中止或重試。每輪保存原生 episodes、固定 GAE 資料、
更新前後輸出、每次 minibatch losses / gradients、after checkpoint。
Inspection 與 pilot 都用 seed 42，前八筆 inputs 與模型相同；第一輪所有 update diagnostics
完全一致。這是刻意重現檢查，不是兩組獨立 replicas；沒有 168 個獨立 scenarios 的主張。
執行 source metadata 為 Git revision `a020752d2b3d59f477380fac853e105b5f54dd70`、dirty（以各 `config.json` 完整值為準）；
研究程式當時尚未提交，單靠該 revision 不能還原執行時完整 source。

觀察：

- Inspection：平均 completion 4,535.0 秒；同批 scaled critic MSE 在更新前後為 .53129 → .02743，
  exact KL .00483。四 epochs 實際共 32 個 minibatches，targets / old probabilities 保持固定。
- Pilot：前五輪平均 completion 4,656.675 秒，後五輪 4,639.475 秒（約低 .37%）；
  workloads 和 policies 同時變動，沒有明確改善或收斂證據。
- 更新後 entropy 第一／最後輪為 1.4850 / 1.3991 nats；最大每輪 exact KL .01408。
  最後一輪 ratio-outside-clip fraction .24897；clipping 不是 ratio 的硬界限。
- 最後一輪同批 scaled critic MSE 為 .01545 → .01384；這是當輪 GAE target 的 fitting，
  不等於真實 MC value accuracy。跨輪 target 會改變。
- 最後一輪 scaled GAE target 範圍 -5.04248 至 -.036；critic scaled prediction
  -4.96611 至 .16973，沒有 [-1,1] 限制。Actor / critic 的兩層 Tanh 飽和比例
  （|activation|>.95）在第一／最後輪更新後皆為 0，不能外推所有訓練條件。

驗證：187 backend tests 通過；含 ID 重命名／普通 Bin 身分互換不變性、保留 target depth、
reward terminal tail / ledger、GAE episode boundary、fixed rollout normalization、mask、
獨立網路更新、clipped gradients、checkpoint 輸出重現，以及異常保存並停止。
八條 inspection 與一條最後 pilot 軌跡均經額外 native replay，digest 完全一致。
Notebook 在獨立 Jupyter kernel 成功執行；HTML 為 repo 外 `../generated/ppo_relocation.html`。

限制與下一步：只有一個 training seed；沒有 held-out 評估、checkpoint selection 或 heuristic 排名。
先共同閱讀真實 single-iteration update 與 pilot curves，再決定正式預算與評估規則。
不直接擴充 K=3、DQN、Transformer 或 architecture sweep。
原 1,204 維 one-hot encoder 與歷史 return-scale preflight 保留為 V0 參考，
不能將其未訓練 actor 結果當作本輪 role-based PPO 的證據。

## PPO K=0 — 固定 Validation 與 200 Iterations 已執行

問題：第 20 輪 policy 是否已學到有效行為？若延長到 200 iterations，固定 workload
的 completion time 與 relocation 行為是否改善？同時檢查 critic 是否只學到 episode progress。

證據：

- Extended training：`artifacts/ppo/training/8e83b4e7-5b29-46c5-959b-5914dbfa42d0`
  （200 iterations、1,600 complete episodes、192,595 decisions、1,358.63 秒）。
- PPO 0 / 20 + heuristics + existing BC Nearest：
  `artifacts/ppo/evaluation/ee9849cf-4cb6-48fe-9ed2-fe97658d56c6`
  （40 fixed validation cases、320 complete episodes）。
- PPO 200：`artifacts/ppo/evaluation/51fbfcdc-d39c-469f-bef6-c753244a858c`
  （相同 40 cases、80 complete episodes）。

Extended training 的前 20 輪 update JSON 與 checkpoint weights 完全重現原 pilot。
所有 1,600 episodes 均正常完成，沒有重試或被排除的 trajectories。
Training workloads 每輪不同；前／後 20 輪平均 completion time 為 4,645.13 / 4,561.51 秒，
僅作 learning-curve 描述，不作泛化結論。第 200 輪更新後 entropy=.82554、exact KL=.00630、
clip fraction=.08316；同批 GAE-target scaled critic MSE=.00270。

固定 validation 的 episode 等權平均：

| Policy | Completion s | Mean relocation distance | Relocation count | Mean task-end height variance |
| --- | ---: | ---: | ---: | ---: |
| Random | 4,651.25 | 1.9975 | 119.400 | 1.1508 |
| Nearest | **4,419.40** | **1.1536** | 120.925 | 1.2631 |
| BC Nearest | **4,419.40** | **1.1536** | 120.925 | 1.2631 |
| Emptiest | 4,623.95 | 1.7865 | **109.100** | **0.4881** |
| PPO 0 sampled | 4,616.18 | 1.9805 | 117.450 | 1.1542 |
| PPO 20 sampled | 4,668.95 | 2.0063 | 121.150 | 1.1548 |
| PPO 200 sampled | 4,577.40 | 1.7254 | 122.900 | 1.2837 |
| PPO 200 argmax diagnostic | 4,543.45 | 1.7233 | 123.425 | 1.4281 |

PPO 200 sampled 對 Nearest 的 matched-case completion delta 平均 +158.0 秒，40 cases 中勝 8；
仍未達到 Nearest。相對 PPO 0 sampled，平均 delta -38.775 秒，勝 23/40，顯示延長訓練後
有小幅改善，但單一 training seed 與已讀 validation 不足以建立穩健提升。
行為上 PPO 200 的 relocation distance 從接近 Random 的 1.9805 降到 1.7254，開始朝
Nearest 方向移動；height variance 升到 1.2837，沒有朝 Emptiest 的低 variance 移動。
Relocation count 反而升到 122.9，因此 completion 改善主要不能解讀成減少搬運次數。

逐決策 Nearest 診斷將固定 `(distance, stack rank)` tie-breaking 與「任一最短距離候選」分開；
probability mass 對所有最短距離合法 action 加總，excess distance 則為實際選擇距離減去
當下最短合法距離：

| Policy | Fixed Nearest agreement | Tie-aware min-distance agreement | Probability mass on min distance | Mean excess distance |
| --- | ---: | ---: | ---: | ---: |
| Random | .237 | .387 | — | .902 |
| Nearest | 1.000 | 1.000 | — | 0 |
| BC Nearest | 1.000 | 1.000 | — | 0 |
| Emptiest | .324 | .490 | — | .772 |
| PPO 0 sampled | .231 | .391 | .387 | .881 |
| PPO 20 sampled | .233 | .378 | .387 | .907 |
| PPO 200 sampled | .488 | .568 | .573 | .571 |
| PPO 200 argmax diagnostic | .571 | .612 | .584 | .509 |

PPO 20 仍接近初始化／Random；PPO 200 的 sampled policy 已把約 57.3% probability mass
放在最短距離 action，tie-aware agreement 也升至 56.8%。這是模型開始自主學到距離規律的直接證據，
但離 Nearest 的 100% 還很遠，且 completion time 仍較差，所以不支持已找到更佳長期策略。
既有 BC checkpoint 在同 40 cases 完全重現 Nearest，證明先前的 Distance V0 + Tiny MLP
監督式路徑可表示該 heuristic；它使用不同 observation 與 architecture，不能證明本 PPO actor
應以相同 sample efficiency 學會 Nearest。

Critic 與 MC return 使用 validation cases 0–19 calibration progress-only linear baseline，
cases 20–39 scoring；episodes 等權：

| Checkpoint | Critic RMSE s / R² | Progress-only RMSE s / R² | Within-progress centered correlation |
| --- | ---: | ---: | ---: |
| PPO 0 | 2,821.03 / -3.568 | 172.71 / .983 | .036 |
| PPO 20 | 286.17 / .954 | **156.98 / .986** | -.007 |
| PPO 200 | **174.88 / .982** | 179.34 / .981 | .102 |

第 200 輪 critic 的整體 scoring RMSE 略優於 progress-only（約 4.46 秒），bias -18.31 秒；
相同 Remaining Tasks 去均值後 correlation=.102，critic centered RMSE=168.69 秒，
zero-centered baseline=169.31 秒。這是很弱的正向訊號，尚不足以主張 critic 已可靠捕捉
inventory-specific cost；單一 stochastic return、target / blocker / source 與 action randomness
都混在殘差中。第 20 輪則沒有額外狀態辨識的正向證據。

本階段只支持：目前實作能學到距離的重要性與較短 relocation distance；200 iterations
仍沒有學成或超越 Nearest。K=0 單 seed 診斷階段在此停止，不以增加 K=3 解釋這個缺口。
若要形成正式的 K=0 結論，需先固定 checkpoint selection、增加 training seeds，並保留新的
untouched test workloads；這 40 個 validation cases 已用於研究判斷。若先研究 learning mechanism，
只選一項由上述證據驅動的受控比較，避免同時改 observation、credit assignment 與 optimizer。

## DQN K=0 與精確最優參考 — 已完成

問題：K=0 之下 Nearest 還有多少改善空間？DQN 能否從 elapsed-time reward 學到？
協議、修訂與完整結果表：[DQN study](neural/DQN_CURRENT_STATE.md)。
設定：[discounts](neural/dqn_discounts.json)、[objectives](neural/dqn_objectives.json)、[8 倍樣本](neural/dqn_extended.json)。

| Evidence under `artifacts/dqn/` | 內容 |
| --- | --- |
| `training/fb06e1e4-b22a-46ce-b198-a5b480cd6fe5` | 6 discounts × 5 seeds，各 1,600 episodes |
| `training/be8f7de8-75c9-4533-bd4d-da64c6cb4055` | 3 objectives × 5 seeds，各 1,600 episodes |
| `training/268d0693-60bd-45c6-8dbf-92222ac245c4` | 2 objectives × 5 seeds，各 12,800 episodes |
| `exact-selected.json`、`exact-extended.json` | 45 + 10 個 selected checkpoints 的精確期望時間 |
| `capacity/report.json` | 同一網路監督學習最優 action，3 seeds |

觀察：K=0 的精確最優為 4,406.6 s，Nearest 為 4,415.6 s，只差 .2%；O50 與 O86 的差距同樣很小
（20.3 s 與 4.8 s）。45 個 DQN runs 都在 4,481–4,558 s，沒有一個勝過 Nearest。8 倍樣本的 10 個 runs
為 4,478–4,516 s，最好的 objective 平均只從 4,496.8 改善到 4,485.0 s，因此樣本不足只解釋一小部分差距。
同一網路監督學習可到 4,408.0 s。因此先前 PPO 未勝過 Nearest 不能解讀為演算法較差的證據：
這個設定幾乎沒有可以勝過的空間。

限制：只比較一組 DQN 超參數與一種網路寬度。DQN 到此停止。

## 被固定的決定各值多少 — 探索性分析，已由營運模式研究取代

問題：與其換演算法，放開目前寫死的決定（未來資訊、return 位置、訂單順序）能省多少？
40 個 validation cases、100 requests、單車；與 Nearest + Return-to-Source + FIFO 配對。
腳本與輸出：`artifacts/dqn/decision-levers/`（由 `height_model` 的相同物理時間計算）。

| 放開的決定 | Mean s | 相對基準 | Wins |
| --- | ---: | ---: | ---: |
| 基準：Nearest、FIFO、放回原位 | 4,419.4 | — | — |
| 只把 relocation 換成最優 | 4,384.9 | -.8%（精確期望為 -.2%） | 25/40 |
| 已知後 3 筆 | 4,204.3 | -4.9% | 40/40 |
| 自由 return | 4,305.0 | -2.6%（精確期望為 -1.9%） | 28/40 |
| 自由 return + 已知後 3 筆 | 3,974.9 | -10.1% | 39/40 |
| 從 5 筆等待訂單挑最便宜的 | 3,953.3 | -10.5% | 40/40 |
| 從 20 筆等待訂單挑最便宜的 | 3,511.9 | -20.5% | 40/40 |
| 20 筆 + 自由 return（皆為簡單規則） | 3,063.4 | -30.7% | 40/40 |

這些是「至少可以省這麼多」：planner 與挑選規則都不是最優。

限制：自由 return 與改變訂單順序**不在**目前 simulator 的語意內，因此無法用它驗證；只有放回原位、
FIFO 的計算經過逐決策比對。挑最便宜的訂單會延後困難訂單，個別等待時間沒有衡量。
沒有多機、壅塞、線上到達或 deadline，不能外推到這些情境。

## 營運模式、資訊與決策 — 已完成

問題：營運需求、負載與可用資訊都可能不同時，最佳化與 learning 的價值在哪裡？
[協議與修訂](operations/PROTOCOL.md)、[完整報告](operations/REPORT.md)、圖表 `../generated/operating_modes.html`。
新增 [operating-day lifecycle](../docs/OPERATING_DAYS.md)；既有 Persistent Tasks 語意不變。

| Evidence under `artifacts/operations/` | Episodes |
| --- | ---: |
| `operating_modes/ddbd890b-e6c7-4303-9383-04fb4ab99caf` | 3,500 |
| `interactions/5774a0ef-7d08-4f2d-abd0-65a862bc9099` | 4,000 |
| `information_uniform/66c7afc9-3223-4a9f-a22d-0aae92a4d13d` | 1,700 |
| `information_hotspot/b10cf8e0-3ee3-4cf5-a7da-7d17ac6bb68a` | 3,200 |
| `information_family/0b4253dd-8c32-46d8-8969-ed5e0c70c4c7` | 3,000 |
| `rule_map_validation/db59c76d-ddf6-489b-88e2-557a6c1cff8f` | 43,200 |
| `rule_map_test/767ad893-4ae0-4367-acd0-4e6448edb8cf` | 43,200 |
| `oracle_horizon/73892f1e-97af-40c0-8186-4ab8d59e7404`（看到結果後的診斷） | 900 |

觀察（100 個 test cases 的配對比較）：

- 放開順序與放回位置，batch 快 45%（訂單不重複時 28%）；兩者都控制後，relocation 只再省 4 s。
- 最佳化的價值隨積壓增加；同一個 planner 在 batch 與 online 都最好，「不同模式需要不同演算法」沒有得到支持。
- Nearest 在小問題快 186 s，順序與放回放開後反而比 Emptiest 慢 71 s。
- 需求有規律時預測省 9–21%；計數與小型神經網路沒有差別；過時的預測比不預測慢 379 s。
- 36 種情境用同一條規則，平均只多花 .4%，不支持在這 12 種規則之間自適應切換。

限制：單車、單工作站、合成需求、100 張訂單；planner 不是最優解。Test cases 1000–1099 已使用；
後續若再選擇設定，需要新的 untouched cases。Owner 決定研究到此停止，接著討論影片敘事。

Review 後的整理（2026-12-24）：補齊 8 種決策組合的附錄、收斂 RL 與自適應的論述；新增 `/operations.html`
並排回放與 `scripts/export-video-data.py`（[數據包說明](operations/VIDEO_DATA.md)）。先前的回收比例混用 H=8 與 H=16，
已由同口徑診斷 `matched_horizon/93d5de7a-0deb-4e4c-bd0f-91f387e3f011`（修訂 E，1,500 episodes）取代：
預測拿回「已知後 8 筆」效益的 83–85%（熱門）與 44–47%（關聯）；結論不變。
