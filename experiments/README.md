# 實驗入口與紀錄

這裡保存研究設定與階段紀錄；`src/asrs/experiments/` 執行研究，
`notebooks/` 閱讀資料、顯示模型與分析結果。環境不持有實驗計畫。
目前研究問題、已觀察到的結果及限制見 [研究紀錄](RESEARCH_LOG.md)。

| 階段 | 問題與設定 | 執行／閱讀入口 |
| --- | --- | --- |
| 營運模式、資訊與決策 | [協議](operations/PROTOCOL.md)、[研究報告](operations/REPORT.md)、[影片素材](operations/VIDEO_MATERIALS.md)；`operations/*.json` | `python -m asrs.interfaces.operations --config ... --workers 8`；`notebooks/operating_modes.ipynb` |
| DQN K=0 與精確最優參考 | [協議與結果](neural/DQN_CURRENT_STATE.md)；[discounts](neural/dqn_discounts.json)、[objectives](neural/dqn_objectives.json)、[8 倍樣本](neural/dqn_extended.json) | `asrs-dqn --config ... --workers 8` |
| PPO fixed validation / extended budget | [40-case evaluation](neural/ppo_evaluation.json)、[200 iterations](neural/ppo_extended.json)，含 Nearest agreement 與 progress-only value 診斷 | `asrs-ppo-evaluate --config ... --training ...`；同一 PPO notebook |
| PPO K=0 training | [Role-based 256 維、完整 PPO 設計](neural/PPO_CURRENT_STATE.md)；[8-episode inspection](neural/ppo_inspection.json)、[20-iteration pilot](neural/ppo_pilot.json) | `asrs-ppo --config ...`；`notebooks/ppo_relocation.ipynb` |
| Context exploration | 觀察真實 early/middle/late relocation contexts | `notebooks/observation_exploration.ipynb` |
| Nearest BC | [Distance + Tiny MLP](neural/distance_bc.json)，確認訓練到推論的路徑 | `asrs-neural collect/train/evaluate` |
| Model / training budget | 固定 Linear、學習 Linear、MLP；[延長 Linear 預算](neural/model_comparison.json) | `notebooks/model_comparison.ipynb`；baseline 可用 `asrs-neural compare` |
| Representation / input order | [Distance vs Relative XY，排列與初始化控制](neural/representation.json) | `asrs-neural representations`；`notebooks/observation_representation.ipynb` |
| Parameter budgets | [兩個參數量級 × 兩種表示](neural/parameter_matched.json) | `asrs-neural parameters`；同一 representation notebook 第 5 節 |

從 repository root 執行：

```bash
uv sync --locked --extra neural --extra notebook --extra dev --extra web

uv run --locked --extra neural asrs-ppo --config experiments/neural/ppo_inspection.json
uv run --locked --extra neural asrs-ppo --config experiments/neural/ppo_pilot.json

uv run --locked --extra neural asrs-neural representations \
  --config experiments/neural/distance_bc.json \
  --study experiments/neural/representation.json \
  --dataset artifacts/neural/datasets/nearest.json

uv run --locked --extra neural asrs-neural parameters \
  --config experiments/neural/distance_bc.json \
  --study experiments/neural/parameter_matched.json \
  --dataset artifacts/neural/datasets/nearest.json
```

PPO evaluation 的 `--output` 預設 `artifacts/ppo/evaluation`；使用 `--iterations 0 20`
搭配可選的 `--bc-checkpoint`，或使用 `--iterations 200 --without-baselines` 指定 frozen checkpoints。
詳細指標與 calibration/scoring
規則見 [PPO study contract](neural/PPO_CURRENT_STATE.md)。

PPO 的 `--output` 預設 `artifacts/ppo/training`；相符且完整的本機 study 會重用，
修改實作後加 `--force`。Notebook 顯示原始 run/source，不將快取標成新執行。
以下 representation 命令的 `--output` 預設 `artifacts/observation-representation`。相符且完整的本機結果可重用；
載入結果仍是原執行時的證據。修改實作後加 `--force` 重跑。
`--baseline artifacts/observation-representation/<study-id>` 明確指定既有 baseline；
設定不相符會報錯。`parameters --force` 會重做額外 widths，既有 baseline 可用
`--baseline` 明確保留。執行參數配對時，輸出與 baseline 應放在本專案內。
Test / closed-loop 由 notebook 明確啟用；上述兩個命令只使用 train / validation。

## 新增一個研究階段

1. 在這份索引與研究紀錄新增問題、固定條件、改變的變數、預算與停止條件。
   預先寫下什麼結果會支持下一個決策，尚未執行就標示 proposed。
2. 將可重跑的設定放在這裡。研究特有的 encoder/model 留在實驗模組；
   已定案、需要正式 checkpoint 推論的元件才放入 `inference/`。
3. 使用同一個 environment、context、legal mask 與 episode evaluator。
   新研究的訓練與 artifact 操作寫在 Python 模組，notebook 負責解說與分析。
4. 每次執行產生新 run/study ID。保留 config、dataset digest、seed、encoder contract、
   runtime/source、metrics 與 checkpoint；缺少完整結果的目錄不算完成證據。
   改過程式就重新執行，或明確引用舊執行，不將舊曲線標成新結果。
5. 在研究紀錄補上證據路徑、觀察、限制與下一步。不要覆寫前一階段設定以替代新研究；
   小幅修正由 Git 留存，改變假設則新增清楚命名的設定與紀錄。

Git 保存程式、設定、無輸出的 notebook 與精簡研究紀錄。
完整資料集、權重、軌跡與圖表保留在本機忽略目錄。Notebook HTML 匯出統一放在
repo 外的 `../generated/`；需要分享完整證據時，
另行複製整個 study 及其引用的 dataset/runs。Clone 只會取得重跑入口，並不包含這些本機證據。

從 repository root 匯出 notebook HTML：

```bash
uv run --locked --extra notebook jupyter nbconvert --to html \
  notebooks/observation_representation.ipynb --output-dir ../generated
```

這個命令只匯出 notebook 現有內容；若需要執行後的結果，先在 notebook 執行，
或明確加上 `--execute`。生成 HTML 不放進 `notebooks/`。
