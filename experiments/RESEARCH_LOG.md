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
