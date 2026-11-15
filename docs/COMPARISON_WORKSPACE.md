# Experiment Workbench MVP

目前交付是 Workbench 的比較介面與兩種實驗模式；現行控制項不是長期產品邊界。保留藍色三欄版面、比較優先、固定可見的執行按鈕與按需 3D。未來的 Scenario、Factor、Treatment 與分析能力應在這個工作區延伸，不能把目前實作的策略選項與 1–500 Tasks 寫成永久限制。

## 目前模式與比較單位

| 模式 | 輸入與執行 | 結果語意 |
| --- | --- | --- |
| Independent Retrieval | 指定 Bin 或全部 27 Targets；每個 Target / Policy 都重新初始化 World | 工作站 Release 即完成，不歸還、不計最後 Retract。每個 Target 配對成本；27 個固定目標是描述性比較，不是隨機場域的獨立重複。 |
| Persistent Tasks | 1–500 個請求、起始 Seed、1–10 個 Seeds；Nearest／Emptiest，預設另加 Random；所有策略共用各 Seed 的有序 workload | 取箱、交付、歸還來源、最後收回；庫存和 Robot 狀態持續演化。主要比較單位為 Seed / Trajectory；Task 差值只供診斷。 |

Persistent Tasks 提供「加入 Random 合法選擇」與獨立 policy seed，預設加入 Random；Independent Retrieval 和五組受控矩陣仍使用原本雙策略。Random 每次從合法 stacks 均勻選擇，保存 seed 後可重現。Nearest／Emptiest 的有效配對分母和 Random − Nearest 的有效 n 分開計算；Random 失敗不會抹除 heuristic 配對，也不會補成零成本。所有策略均可在同一任務邊界開啟後端驗證的 3D replay。

## 共用操作與不同分析

- 左欄選 Experiment Mode，只顯示適用控制項。所選策略一次執行；透過原有 Independent Retrieval trials / evaluation 或 Persistent Tasks paired evaluator，沒有新模擬器或巨大通用 Runner。
- Independent 結果並排顯示取箱成本，各 Target 圖表不畫成連續累積曲線；右側不出現 Return 成本。
- Persistent 多 Seed 執行後預設進入 **Study Overview → Selected Trajectory → Task Inspector**。總覽顯示每 Seed 的配對總時間、有效分母、平均差及跨 Seed SD；單一有效 Seed 不估計變異。這些是描述統計，不是一般化的策略優劣或因果證明。
- Trajectory 分析顯示所選策略的累積成本曲線、各策略逐 Task 成本，以及 E − N／R − N 差值；差值長條圖明確保留 Emptiest − Nearest。預設從第一個 Task 依序閱讀，可明確選擇按差距排序；不把最大差距個案當主要研究結論。右側列出實際開始 stack、depth、blocker 與階段／動作成本，提醒兩邊庫存與 Robot 起始狀態可能已不同。
- 3D 明確開啟才載入。Independent Retrieval 讀原生 Artifact；Persistent Tasks 讀後端核對的暫時 Trace。播放限制在選取結果的實際邊界；完成與中斷停止分開顯示。切換策略維持同一個案。場景配置變更時重新建立 Viewer，釋放舊場景和 observer。
- 桌面不整頁捲動；長表與補充明細各自捲動。狹窄畫面用設定／明細按鈕開啟側欄。

## 輕量 Experiment Definition

本機可保存未執行草稿：Mode、Scenario、Target 範圍、Tasks、Seeds 、本次 Treatments 和獨立 Random policy seed。載入保存設定會複製到可修改草稿，不改寫原設定或舊結果；每次執行對輸入取獨立快照，完成後保存快照與原生結果 URL。實際 World、workload、停止條件、實作版本與指標仍以後端原生 Artifact / Specification 為準。

這是 localStorage 的最小設計保存，不是完整研究 Definition / Revision 管理；尚未有研究問題、任意 Factor Levels、指標選擇或完整版本關係。未來可逐步擴充，不建立資料庫、通用 plugin 或 job queue。Controlled sensitivity 增加薄的 matrix index，子 Study / Run 保留原生格式。

原生 Independent Retrieval 與 Persistent Tasks 結果保留各自 schema；前端只使用薄的顯示轉接。缺失成本不當成 0，非法或不完整配對不產生總體排名。目前結果使用 `?retrieval=` / `?targets=` 重開獨立取箱，`?comparison=` 重開持續任務 Study。不保留舊網址、頁面導向、歷史單策略連結或資料格式遷移。

## 遠端使用

Vite 監聽 `0.0.0.0` 並代理本機 API，供可信 VPN／受防火牆限制的個人網路使用。目前沒有登入保護，不應直接公開至 Internet。後端仍監聽 loopback。啟動與檢查見 [README](../README.md)。

## Controlled sensitivity factors

Persistent Tasks 左欄加入 Scenario / Demand，Tasks 支援 1–500；五組受控矩陣固定使用 100/500 tasks。Case ID、共同 draws、resolved workload、fixture/hash 與 factors 隨原生結果保存，草稿保存 case 選擇。矩陣透過同一配對 evaluator 執行各 case，先依所有 case 的實測 profile 設定共同保護上限。

Study Overview 的跨 Scenario 表顯示每請求 paired effect、條件式 95% seed-block bootstrap CI、有效 n 與相對共用 Reference 的敏感度。各 case 可進入原有 Seed → Trajectory → Task Inspector → 按需 3D；`?matrix=` 加上 `case` / `seed` 可重開。100/500 前綴比較完整每任務 metrics/inventory，不比較短 run 的 terminal digest 和長 run 的非終端 state。時間窗與相對百分比保存在矩陣 analysis。

歷史 eligibility / 成本不因後續 replay 不可用而改寫；replay 當下仍需核對子檔、執行結果與 digest。Reference 僅保存一組，跨 case 對照使用相同 seed block，不增加獨立樣本數。完整矩陣提供個別因素敏感度，不能推論完整 Occupancy × Demand 交互作用或 steady state。

初始化配置與載入引用的已保存結果期間，實驗設定與執行按鈕保持停用，完成後才開放操作，避免使用者修改的設定被尚未完成的載入覆寫。瀏覽器測試刻意延遲配置載入，驗證重開比較結果的這段流程。

實際執行 500-task 的測試使用獨立的 120 秒 response 等待時間，並標記為 slow test；其他流程維持原本的 timeout。這個等待包含 backend profiling，不能當成 training throughput 的衡量標準。
