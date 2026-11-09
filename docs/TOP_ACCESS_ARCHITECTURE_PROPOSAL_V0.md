# M1 Architecture — Single-target Top-access Retrieval Experiment

**狀態（2026-11-07）：**PR #1 Architecture 與 PR #2 UX 已 Merge。Owner 已授權 stacked A → B → C；實作、自動測試與真實 3D 證據見 [Engineering Handoff](M1_IMPLEMENTATION_HANDOFF.md)。獨立 Review、owner 驗收與 implementation Merge 尚待決定。

## 1. 現行規格與授權

本文是 M1 的唯一技術規格入口。保留原檔路徑以維持既有引用；檔名中的 PROPOSAL 不代表下列已採納 defaults 仍待選型。

Owner 已明確同意「三組預設及 M1 Implementation Go」：

1. **Fixture `m1-grid27-v1`：**§2 exact B00–B26 mapping、3×3×4、R0=(1,0)、W0=(1,-1) 與專用 dock edge。
2. **Motion `m1-motion-v1` 與 policies：**§§4–5 的 X-then-Y、synthetic timing、Grip completion custody、WS Release terminal、Nearest / Emptiest exact keys 與逐次驗證。
3. **Implementation stack：**Python + salabim explicit yield、TypeScript + Three.js + Vite、薄 localhost FastAPI、immutable completed/terminal artifacts。

最新執行順序：從已核准 `main` 實作 A，再以通過測試的 A checkpoint 實作 B，最後以 A/B 實作 C；保留三張獨立 Draft PR，不等待中間 Merge。子 Issues 為 A #5、B #6、C #7；[Tracking Issue #3](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/3) 保持開啟。

Codex 執行與提供證據；ChatGPT Review；owner 做最終產品、驗收與 Merge 決策。不自動 Merge，不把 self-checks 當成 owner 驗收。

最小完整 M1：**固定 scene → 任意 bin / seeded Random Target → Nearest 或 Emptiest → target 交 WS → 結果與同一 run 的真實 3D replay → 27-target paired comparison**。A 的 headless correctness 不能單獨代表 M1 完成。

### 1.1 文件與 UX precedence

- 本文 §§2–9 定義技術語意與 C1–C9；[Engineering Handoff](M1_IMPLEMENTATION_HANDOFF.md) 定義交付分工並連結 GitHub Issues，不能另改 domain 規格。
- [PR #2](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/2) 的 M1 UX revision 已在 `b6d3bdb` 完成一版，已完成 [UI/UX scope Review](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/2#pullrequestreview-5813143623)，無阻擋設計修改；已 Merge。維持單一工作區；SVG mock 是 **Concept / Not Implemented**。此狀態不阻擋 A；B 使用此已對齊並 Review 的 UX baseline；實質 UX 修改仍需 Review。Merge 權仍在 owner。
- 本文所有手算為 acceptance oracle；實作 evidence 另列於 handoff，不把手算當實測。自動驗證與設計核准均不等同 owner 驗收。

## 2. 固定場景、Trial 與 Experiment

### 2.1 已採納 fixture

命名 `m1-grid27-v1`。座標 x 向右、y 向後、z 向上；距離以 synthetic cell / bin pitch 為單位。每 stack 容量 4，所有 bins 可放進任一非 source 的有空位 stack。沒有特殊 eligibility、壞格、surface obstacles、補貨或 SKU。

| Stack ID / numeric rank | (x,y) | 初始 bottom → top bins | Height / free |
| --- | --- | --- | --- |
| S0 / 0 | (0,0) | B00, B01, B02, B03 | 4 / 0 |
| S1 / 1 | (1,0) | B04, B05, B06, B07 | 4 / 0 |
| S2 / 2 | (2,0) | B08, B09, B10, B11 | 4 / 0 |
| S3 / 3 | (0,1) | B12, B13, B14, B15 | 4 / 0 |
| S4 / 4 | (1,1) | B16, B17, B18 | 3 / 1 |
| S5 / 5 | (2,1) | B19, B20, B21 | 3 / 1 |
| S6 / 6 | (0,2) | B22, B23 | 2 / 2 |
| S7 / 7 | (1,2) | B24, B25 | 2 / 2 |
| S8 / 8 | (2,2) | B26 | 1 / 3 |

- Robot R0：初始在 S1=(1,0)，空載、gripper fully raised、無 active operation。
- WS W0：grid 外側 dock node (1,-1)，**只透過 (1,0)↔(1,-1) 這一條邊連接**；capacity 1，初始空。robot 可沿此抽象延伸軌道到 dock，再向 WS 降下 target。
- Grid 九個 stack 都保留容量 4；dock 不是第十個 stack，也不能拿來放 blockers。delivery node 的一格容量不計入 grid 的 36。
- Bin IDs / stack order、robot start、dock、timing parameters 全部保存於 fixture 與 digest；只固定 height 或 bin count 不足以控制比較。
- 標準 trial 只允許選這個 initial scene 內的 bin。播放中的搬運後狀態不是下次 trial 的起點。

### 2.2 九個空位為何足夠，何時不成立

對 source height h（1≤h≤4），target 上方 b≤h−1。若 grid 總空位 F，source 自己的空位為 4−h，因此 **其他 stacks 的空位 = F−(4−h)**。若 F≥3，則其他空位至少 h−1≥b。每個 blocker 都可搬出 source，且兩個 policies 只選非 source 的合法 stack，不會增加 target 的 blockers。

因此在本模型限制下，N≤33 足以提供任意 target 的搬移空間；27 bins 有 F=9。這是容量存在性的推導，還依賴：所有 bins 起初在 grid、同質 eligibility、top plane 全連通、單 robot、無其他 concurrent claims。它不是對新增障礙、禁放 stack 或其他 fidelity 的一般保證。

fixture 的 original-depth 分組是 **d=0:9、d=1:8、d=2:6、d=3:4**（共 27 bins）。每 trial 只移走 target 原來上方的 bins，一個 blocker 恰搬一次，所以成功 trial 的 blocker moves 應等於 original depth；窮舉一個 policy 的總 blocker moves 應為 **32**。這是 invariant／算術 oracle，不是兩種 policy 的優劣結果。

### 2.3 身分與 reset

- **Scenario**：完整 immutable initial scene + model parameters。
- **Trial**：選定 target、policy、scenario 的一次任務；**Run** 是該 trial 的一次執行與唯一 `run_id`。重跑同配置仍有新 run ID，可有相同 normalized evidence digest。
- **Experiment**：配對的 runs 與 target list；54 個 runs 是 27 個相同初始世界的 target-pairs，不是同一世界連續取走 54 個 bins。
- 每 run 建立全新 world / clock / recorder；reset 不是倒放或模擬 bin return，不消耗 simulated time。舊 run artifacts 永不改寫。

## 3. 最小架構、權責與技術決策

```mermaid
flowchart LR
    UI[3D selection / evaluation controls] --> I[Resolve fixture and target IDs]
    I --> R[Trial / experiment runner]
    R --> D[Domain validator and single writer]
    C[DES clock] -->|due phase completion| D
    D --> W[(World: stacks / robot / WS / active op)]
    W --> O[Read-only decision observation]
    O --> P[Nearest or Emptiest]
    P -->|destination proposal| D
    D --> C
    D --> A[Run artifact: snapshots / decisions / intervals / outcome]
    A --> M[Paired metrics]
    A --> V[Read-only 3D replay]
    M -->|run ID and event reference| V
```

### 3.1 Domain 概念與 authority

| 概念 | 唯一 authority / 最小內容 |
| --- | --- |
| Stack | Domain 的 bottom-to-top membership；capacity、coordinate 來自 immutable fixture；depth 由 membership 推導 |
| Bin | Stable ID；恰一個 stack / robot / WS custody。M1 沒有 SKU、quantity、order allocation、compartment 或 surface custody |
| Robot | Domain 持有目前 node / active segment、cargo ≤1、gripper pose/state、active operation。single-cell 是 XY footprint，無 multi-cell / cantilever 規則 |
| Workstation | Domain 持有 capacity 1 / custody；receipt 就是終點，不是 service 開始 |
| Target request | 外部選中的 initial bin ID；不是挑哪個 SKU bin 的 policy，也沒有 order queue |
| Operation / phase | Domain 驗證、start / completion；DES 排 scheduled due event；typed purpose=`blocker` 或 `target`；記參與 bin、source、destination |
| Reservation / locks | Domain 管目的 capacity claim、source lock 與單一 robot operation exclusivity；屬單次 transfer，不建 general resource manager |
| Decision | Domain 提供合法 alternatives，policy 回 proposal；不可更改 world 或 clock |
| Evidence / view | recorder 保存 effects 與 snapshots；UI、metrics 為唯讀 projection，不能成為第二個 state writer |

stack / robot / WS membership 是 custody 的 authority；bin-location lookup 只能由其重建或同一 transaction 更新。每個 phase completion 驗證 exactly-one membership；initial-state validator 拒絕超容量、重複 bin IDs、非法 robot/WS 起點、未知 target 或非正 duration。logical ownership 和連續 render pose 分開，但兩者由同一段 operation evidence 關聯，不得把 bin 畫兩次。

### 3.2 已採納 implementation baseline

- Python domain、policies、recorder 與 runner 在單程序內；salabim explicit-yield 提供唯一 DES clock / delays，domain 持有資源與 custody truth。
- TypeScript + Three.js + Vite 提供真實 3D、camera controls 與 mesh picking；少量 HTML controls，不預建大型 state framework。
- 薄 localhost FastAPI 只驗證 request、呼叫同一 headless runner、讀 artifacts；不新增另一套 simulation 或 metrics 計算。
- 使用 completed / terminal artifacts；不做 WebSocket、job queue、live simulation control、database 或通用 engine/plugin registry。
- 依賴版本、相容性與 license notices 由各 implementation PR 鎖定並提供驗證。此處記錄已採納選型，未宣稱整合成功。公開背景來源見 §13。

## 4. Operation / Timing Model

### 4.1 原創抽象幾何與固定成本

以下為已採納的 **synthetic model `m1-motion-v1`**，不取用任何商業機器人的尺寸、速度、效能或 CAD：

| 參數 | 採納值 / 意義 |
| --- | --- |
| XY pitch / bin vertical pitch | 各 1 normalized unit；z=0 為 stack 底部 |
| Stack bin geometry | 底層 index k=0；bin center z=k+0.5，grip point z=k+1 |
| Robot drive plane | z=4；grid top plane 可通行，stack 佔用不構成 surface 障礙 |
| Raised gripper grip point | z=5；carried bin center=4.5，保持在 robot 自己 XY footprint。假設可在滿 stack 上通行；不建機械 clearance / acceleration 模型 |
| WS shelf | bin bottom z=0，交接時 grip point z=1；robot 在 dock node 從上方交付；這是自訂抽象 WS interface |
| Empty / loaded XY | 均 1000 simulation ms / edge；未校準。兩者獨立記錄參數但本 fixture 相同 |
| Vertical motion | 空 gripper / loaded 各 1000 simulation ms / vertical pitch；記空／載狀態 |
| Grip / release | 各 1000 simulation ms；固定 action duration，不是 WS service time |
| Model clock | 整數 simulation milliseconds；開始 t=0；所有 physical phases duration>0；零距離 travel 不建立 event |
| Stops | 預設 simulated horizon 600000 ms、wall compute budget 30 s / trial；僅為錯誤保護，不代表效能需求；兩 policies 同值並寫 manifest |

不使用前端 easing 改變真實時間。若 renderer 要小型 rail gap / rounded box，只能是視覺幾何，不能改 distance / duration。姿態軸轉換屬 viewer：domain 固定 Z-up，Three.js scene/camera 也採 Z-up 或在單一 projection 邊界轉換，不能把 domain y 當高度。

### 4.2 路徑與 WS 入口

grid 內沿 four-neighbor edges，固定 **先 X 後 Y** 的 Manhattan shortest path；沒有 diagonals、跳躍或避障 heuristic。前往 WS 時先在 grid 走至 (1,0)，再走 dock edge；不能從 (0,-1) 或 (2,-1) 切到 dock。空車與載貨使用同一路徑規則。每個 XY edge 記起訖 node、start/end time，robot 只有在 gripper raised 且沒有 vertical phase 時才能移動。

這是 full connectivity、無 surface buffer 的單 robot model。新增 obstacles 或另一 robot 時必須另改合法路徑與 model version；本版不聲稱 stack locks 等同 vertex / opposite-edge collision safety。

### 4.3 Blocker transfer 的 phases 與 custody

**Start** 原子檢查前置條件、取得必要 claims / locks、寫 active phase；**phase completion** 原子更新 domain state。為了讓垂直動畫與實體拿取一致，grip / raise 分為兩個 phases：**Grip completion 就把 bin 從 stack 移到 robot；raise 期間已屬 robot custody。**

| Phase | Preconditions / start | Completion effect |
| --- | --- | --- |
| MoveXY(empty) 到 target source | robot 空載、gripper raised | 到 source；若已在 source，省略 move |
| Decide destination | 當前 source top 是 blocker；取當下候選 | policy proposal 經驗證後 reserve destination 一格；source lock 由本 transfer 持有 |
| LowerEmptyGripper | top bin 的 grip point z=h；robot 不能移動 | gripper 從 5 到 h，bin 仍在 source |
| Grip | bin 仍 top、空 robot、claim 有效 | 原子 source pop → robot cargo；gripper attached；source capacity 此時才空出 |
| RaiseLoaded | robot 持該 bin | grip point 從 h 到 5；允許之後 MoveXY(loaded) |
| MoveXY(loaded) 到 destination | 同一 transfer 的 cargo / claim | 到目的 node；途中 custody 始終是 robot |
| LowerLoaded | 目的目前 height=k，own claim 存在 | grip point 從 5 到 k+1；bin 仍屬 robot |
| Release | robot 到位、top placement 合法、height + other claims <4 | 原子 robot cargo → destination append；own capacity claim 轉 occupancy，不能雙算；移動計數 +1 |
| RetractEmptyGripper | robot 已空載 | grip point k+1 →5；release source/destination transfer locks；再回 source 執行下一 blocker 或 target |

計時：對 source height h 的 pickup，`2×(5−h)×vertical_cost + grip_cost`；對 destination height k 的 blocker placement，`2×(5−(k+1))×vertical_cost + release_cost`（包含空爪回收）。這使 handling 成本依當下堆疊高度不同。Target original depth 僅用來分組，不取代每次 operation 當下的 h/k。

M1 一次只有一個 transfer；source lock、destination claim 與 robot exclusivity 由簡單 domain checks 即可表達。destination 只會是非 target-source 的 stack；不能把 blocker 暫存在 WS、drive plane 或 robot 後就宣布完成。claim 必須在 Grip 前取得，且保持到 Release；不需要 return-capacity reservation。

### 4.4 Target delivery 與 terminal state

所有 blockers 已移走後，robot 回 source，reserve 空 WS，對 target 執行 LowerEmptyGripper → Grip → RaiseLoaded → MoveXY 至 WS → LowerLoaded 到 grip z=1 → Release。

**WS Release completion 的同一提交**：robot cargo 清空、WS custody=target、WS claim 轉實體 occupancy、釋放 source/WS transfer locks、trial outcome=`completed`、記 end time。到達 dock 但尚未 release 不算成功。沒有 service / quantity decrement / return / restore；也不等空爪升回安全高度才記完成。WS Release duration 是物理 handoff 的抽象成本，不是挑揀服務。

成功終態：**26 bins 在 grid、target 在 WS、robot 空載、沒有 active phase / 未消耗 claims**；gripper 可留在 WS 低位 open。WS occupancy 刻意保留，因 trial 已結束；下一 trial 是新 world，不會拿這個終態接下一單。blockers 留在已搬到的 stacks，不做 cleanup。

```mermaid
stateDiagram-v2
    [*] --> Initialized
    Initialized --> Digging: target has blockers
    Initialized --> TargetPickup: target is top
    Digging --> Digging: one legal blocker transfer
    Digging --> TargetPickup: source top is target
    TargetPickup --> Delivery: grip and raise completed
    Delivery --> Completed: release target into WS
    Digging --> Infeasible: no legal destination
    Initialized --> InvalidInput: bad fixture or target
    Digging --> Interrupted: horizon or execution error
    TargetPickup --> Interrupted: horizon or execution error
    Delivery --> Interrupted: horizon or execution error
```

### 4.5 排序、失敗與 invariants

- 同 timestamp：已排程 phase completions 依 operation sequence → success 判定 → horizon stop → 若未終止才開始下一 decision/phase。恰在 H 完成 WS release 可成功；H 前未完成的 phase 不能被補完。這是本專案 convention，不能依賴 DES library 未驗證的預設。
- policy proposal 帶 world revision。stale / 非候選 / full destination → rejected，不改 custody；baseline invalid proposal 令 run=`policy_error`，不 silent fallback、不無限 retry。
- 無合法 destination → `infeasible` + candidates/exclusions + failing snapshot；標準 27-bin fixture 理論上不應出現此結果，出現時先查模型或實作。
- simulated horizon → `censored`；wall budget → `timed_out`；queue drained 但未交付 → `stalled`；破壞 invariant → `model_error`；寫檔不完整 → `artifact_error`。保存最後可信 snapshot / active phase，不虛構 release 或 rollback。
- 每 bin exactly-one custody；height + outstanding incoming claims≤4；robot/WS cargo≤1；top-only pop；每 completed phase 恰一次；成功 run 無 pending claim；rejected action 的 world revision 不變。
- phase 中斷時保留開始狀態、elapsed phase 與插值 pose；若 Grip 已完成，bin 在 robot，不能退回 source。partial run 的未完成運動不可自動播至成功。

## 5. 兩個 Blocker-destination Policies 的完整定義

**只有目的 stack 選擇不同**。兩者共用 target、blocker top-first 次序、合法性、routing、timing、robot start、WS dock、stop conditions。沒有 bin-selection / return-placement / restore policies。

對 target 所在 source S，以及正在處理的 top blocker：候選 C 是所有 `stack != S` 且 `capacity − height − incoming_reserved > 0` 的可達 stacks。本 fixture 全 grid 可達；WS 永不在 C。source 上的空位不能拿來重新蓋住 target。

| Policy ID | 對每個候選的 ascending 排序 key | 語意 |
| --- | --- | --- |
| `nearest_stack_v1` | `(Manhattan(S,dest), numeric_stack_rank)` | 距離 **target source stack** 最近；不是距 robot 初始位置、WS 或 full handling cost |
| `emptiest_stack_v1` | `(-free_capacity(dest), Manhattan(S,dest), numeric_stack_rank)` | 最大剩餘容量；同容量先近，再 rank |

每次成功放下一個 blocker 後，**重新取 observation / candidates / free capacity 並排序**。不可預先固定把所有 blockers 放同一 stack。選中的 destination 在 reserve/start 與 Release 都重新驗證；policy 不直接修改 state、不自己 pop/push。

每個 decision 保存 source/blocker ID、world revision、所有候選的 distance/free capacity/rank、排除原因、ordered keys、chosen destination、validator result。policy explanation 與 validator reason 分開。

**手算區分案例（不是實測結果）：**target=B00，source=S0。第一個 blocker B03 的 Nearest 應選 S4（與 S6 同距 2，rank 較小）；Emptiest 應選 S8（3 格空位）。依本 fixture 逐次更新後，三個 blocker destinations 應分別為 Nearest `[S4,S6,S6]`、Emptiest `[S8,S6,S7]`。若兩個 implementations 沒有這個差異，應檢查是否忘記更新容量或 tie-break 錯誤。

**取捨與研究限度：**Nearest 只貪婪減少當次往返 XY；Emptiest 可能分散堆疊，但可能增加 XY 及垂直 lowering/retraction 時間。由於 trial reset，M1 不能用「未來更易取貨」替 Emptiest 背書，也不保證任一 policy 較快。兩者 successful blocker move count 相同是預期，不能為了產生差異而允許多餘或非法搬運。

批次 planner、stochastic optimization、future workload observation、fallback registry 都不建。evaluation 的 target list 是不同獨立 trials 的輸入，policy 只收到當前 trial 的 target 與 state。

## 6. Trial / Evaluation 設計與 metrics

### 6.1 Interactive Trial 與 Policy Evaluation

| 模式 | 輸入與執行 | 證據 |
| --- | --- | --- |
| Interactive Trial | 在 initial 3D scene 選 B00–B26，或 Random Target；選一個 policy，Run 一次 | 保存 resolved target、run ID、初始 scene hash、完整 trace；可將同 target 交另一 policy 比較 |
| Policy Evaluation（預設） | 按 numeric bin ID 列出 27 targets；對每 target 各執行 Nearest / Emptiest；每 run 完整 reset | 54 個 runs，27 組 pair；每個 result row 都可開啟原 run 的 3D replay |
| Seeded sample（僅可選內部便利工具；非 A/B/C 必要交付或可見 UI） | 從固定排序的 bin list 以有放回抽樣產生 k 個 target IDs；兩 policies 共用同一份 resolved list | 保存 seed、generator/version、k、target list 與 occurrence index；重複 target 是重複展示，非新獨立證據 |

Random Target 可用固定 Python RNG implementation/version + seed + draw index 解出 target；**resolved target ID 才是 replay / comparison 的必要輸入**。不能讓兩個 policies 各自抽樣，也不能只保存 seed。M1 operation durations 與 policies 都 deterministic，沒有外生 arrivals / service draws，故不建立 workload generator framework。

每個 pair 的 key 包含 scenario/initial-state hash、target ID、sample occurrence、motion model/config、robot start、WS dock、stop conditions；policy 是唯一 treatment。先驗證共同條件再做差值。aggregate 按 target key 排列，不依 runs 完成順序。序列執行已足夠，沒有 parallel workers。

### 6.2 指標與分母

| Metric | 定義與預期 |
| --- | --- |
| Single Retrieval Completion Time | `t_WS_ReleaseComplete − t_trial_start`；t_trial_start=0，resolved target 已固定、robot 尚未開始移動。包括到 source、全部 blocker tours、target delivery 與 handoff；不含人類點選時間、HTTP、policy wall compute、render 或 reset |
| Blocker transfers | 每次 blocker 在非 source stack Release 成功 +1；未完成 transfer 不計成功搬運，另記 partial phase。成功 trial 等於 original depth |
| Robot XY distance | 全部完成 edge 距離總和，分 empty / loaded；含初始到 source、每次放完 blocker 回 source、最後 dock edge。失敗途中 distance 另列 observed partial，不冒充完整結果 |
| Vertical handling time | LowerEmptyGripper、RaiseLoaded、LowerLoaded、RetractEmptyGripper 的 simulation durations（包含 target 在 WS 的 lowering）；empty / loaded 分列，包含 blocker 放完的空爪回收；終端 WS 後不回收 |
| Grip / release time | 獨立列固定接合／釋放成本，避免藏在 WS service 或遺漏。UI 的「Lift / Lower 總時間」旁說明是否包含這項；推薦分列並另給 handling subtotal |
| Success / failure | attempted、completed、infeasible、policy_error、model_error、stalled、censored、timed_out、artifact_error 分類；不可 silently skip |
| Per-depth comparison | 用 **initial** blockers d=0..3 分組，列 targets 數、paired success 數、每 policy 時間摘要與 paired difference `Emptiest−Nearest` |

無等待、無並行的成功 trial 應滿足：`completion_time = empty_XY_time + loaded_XY_time + vertical_motion_time + grip_release_time`。wall-clock compute 另列 diagnostic，不加入此式。

只對兩側都成功且 artifact valid 的 pairs 計 completion-time 差值，並同時列其分母及未納入 pairs 的 outcome。未成功的時間是未完成／受截尾，不以 0 或 horizon 偽裝完成時間。experiment 必須保留所有 54 個 execution slots 的 result，某一 trial 失敗後仍以 fresh state 嘗試其他 targets；這不是同一 trial 內跳過非法操作。

### 6.3 可聲稱與不可聲稱

對固定 scene 的 27-bin 窮舉是該 scene 上 finite-population comparison，沒有 sampling error 需要假裝用 confidence interval 修飾。可報 per-target 與 per-depth mean / min / max、配對差值；不能推論其他 layout、occupancy、硬體或需求分布。deterministic 重跑不增加研究樣本。

**M1 不顯示 workstation throughput、orders/hour、continuous mission rate 或 inverse-mean-time KPI。**每 trial reset，缺 service / return / 長期 state evolution；總 elapsed 是獨立 trials 的計算，不是連續生產時間。end-state 可在 replay 檢視，但「分散後對下一單更有利」尚未驗證，不額外建立 accessibility dashboard。

## 7. Run Evidence 與 Replay Contract

### 7.1 最小可落地 artifact

推薦一個 run 資料夾：`manifest.json`、`records.jsonl`、`summary.json`。這是建議序列化格式，A 實作時 version/pin；不是已存在檔案。必需 evidence 語意如下，B/C 共用 A 的版本。snapshot 直接嵌在小型 boundary records，避免先建 checkpoint index / database。experiment 另有 target list、pair mapping 與 summary，可直接指到 run artifacts。

| 契約 | 必需資訊 |
| --- | --- |
| Manifest | schema/model/timing/policy versions、source commit/dependency versions、run ID、scenario ID + full config、initial-state hash、target ID/original source/depth、policy config、resolved random selection provenance、robot/WS start、stops、units |
| Record envelope | run ID、strictly increasing seq、simulation t、kind、operation/phase/decision/entity IDs、cause reference、pre/post world revision |
| Boundary state | ordered stacks、robot node/cargo/gripper state、WS custody、active phase、claims/locks、terminal state；所有 bin custody 可重建 |
| Decision | observation revision、source/blocker、候選 distance/free capacity/rank、excluded reasons、sorted keys、proposal、validation result |
| Active interval | phase type、purpose、planned start/due、actual completion 若已發生、XY endpoints / vertical grip endpoints、bin pose endpoints、gripper attachment、cargo/bin ID、前後 snapshot references |
| Outcome / summary | completed 或 typed stop、stop t、最後可信 seq、pending phase、artifact validity、metrics definition/units、每個 metric 的相關 operation/event references |

每個 accepted phase start / completion 與 decision / rejection / terminal 都保存記錄；全 state snapshots 足以重建這個小世界。沒有必要一開始做通用 event-sourcing reducers、snapshot 壓縮或 schema migration。代價是儲存量 O(records×state size)，本次沒有量測；若真實 artifact 大小或 seek 成本成問題，再有證據地減量。

權威仍是 domain 執行中的 world，不是檔案系統。recorder 只能記錄 committed state；寫入失敗不把 run 標有效成功。保存 completed artifact 後才提供 result/replay；partial artifact 需標最後可信 seq。

### 7.2 邊界與中途的 3D state

`state_at(t, seq)` 是最後已提交 boundary snapshot，加上當時 active interval 的唯讀 pose；若同 t 有多筆記錄，step 用 seq 區分。未指定 seq 時取該時刻最後記錄。**renderer 不另跑政策、路徑、抓取合法性或 duration 計算。**

- LowerEmptyGripper：只有 gripper 往下；bin 仍在 stack。
- Grip completion：stack membership 減一、robot cargo 增一；bin 仍在原本幾何位置，但 attached 到 gripper，沒有瞬移。
- RaiseLoaded / loaded XY / LowerLoaded：同一 bin mesh 按記錄 interval 移動，logical custody 始終 robot。
- Release completion：bin 在已記錄目的位置、custody 換成 destination stack 或 WS；空 gripper 是否回收由後續 interval 決定，WS terminal 不自動補 interval。
- 以 uniform interpolation 播放 synthetic constant-speed phases；播放倍率只影響 wall-clock，不能改 simulated t、metrics、run hash。

缺 seq、未知 schema、snapshot hash/phase continuity 不符就停止在最後可信狀態，不去重跑 simulator 補資料。partial run 到 stop t 就停，不能用 planned due 冒充已完成。

### 7.3 Replay / rerun / reset 的不同意思

Play/Pause/Step/Seek/Reset Replay 都讀同一 run；Reset Replay 回該 artifact 起點。Run / Compare 會從 immutable fixture 建立新 run。修改 target 或 policy 只影響新 run；觀看終態再按 Run 也不能偷偷從終態起跑。

normalized evidence digest 忽略 run ID / wall timestamps 等 execution metadata，但保留 initial state、policy、decisions、operations、simulation times、outcomes。headless 與 UI 呼叫相同 runner 時應相同；replay 與 server boundary state 必須一致。

## 8. 真實 3D Viewer 與最小交付流程

### 8.1 M1 必須呈現的內容

1. 原創 3D grid frame、27 個可辨識 bins、single-cell robot、gripper / cargo、edge WS；rotate / zoom / pan。
2. 可點選埋藏 bin。推薦 **layer cutaway**：使用者選一個可見 z-layer，隱藏其上層與遮擋 frame，讓該層 bin 可被 ray pick；選取後顯示 bin ID / source / original depth。隱藏只是視圖，不會移走 blockers。
3. Run 時可看到到 source、抓取、提起、XY 搬運、放下、回收空爪，再到 WS 交接。當前 blocker / target / destination 與 decision 可以被選取；失敗也能 replay。
4. 在 comparison row 點某 policy 的 run，載入同一 artifact；timeline / inspector 顯示 candidate capacities、distance、tie-break、當前 custody / phase。
5. 原始 depth 分組結果與每 target pair；尚未有結果時顯示「待執行」，不放假數值。

選中 lower layer 時，cutaway 不可讓 hidden occluder 仍先被 picking 命中；camera drag 也不能誤判 click target。播放時 cutaway 若隱藏 moving bin，應以高亮 cargo overlay 或暫時顯示該 bin 維持可檢視性，且不另建第二個 mesh representation 當作第二個實體。

### 8.2 Minimal transport contract

建議僅兩個執行入口與一個 artifact 讀取入口：single trial（fixture + resolved target + policy）、evaluation（fixture + resolved target list + two policies）、read run by ID。具體 HTTP paths 是可逆實作選擇；boundary semantics 固定如下：

- server validates fixture/target/policy IDs，呼叫相同 headless runner；不接受 browser 傳來「已移動 bins」作為 truth。
- evaluation 序列執行 fresh runs；回傳 result/pair index，全部 artifact 皆可讀。localhost 一次只接一個 execution request，UI disabled/服務回 busy 即可，不建排程 queue。
- 這個小 scope 先 request/response；沒有長駐訂閱、live simulation control、auth、遠端共享或 deployment。若測得 54 trials 等待不可接受，再討論進度 transport，不先開框架。

### 8.3 現在能固定 vs 等待 UI Review

| 已固定的 implementation contract | 可等待第一次 UI Review / 可逆實作選擇 |
| --- | --- |
| stable bin/stack/run/decision IDs；固定 initial scene 與 per-trial reset | panel 位置、色彩、camera presets、cutaway 控制樣式 |
| Grip/Release custody、phase timing、WS receipt terminal；domain Z-up | renderer mesh 美術、細微 spacing、highlight 動畫 |
| Nearest/Emptiest exact keys；每步重驗容量 | policy 說明文字、候選表顯示密度 |
| manifest / snapshot / interval / failure / pair references | precise transport paths、檔案下載 UI、圖表或 table 的版型 |
| 同一 artifact 驅動 replay、metric row 可指向 run/decision | timeline styling、鍵盤捷徑、inspection 預設欄位 |
| 3D、手動與 Random Target、基本比較都是 M1 必需 | 不等待完整三模式 dashboard、layout editor 或精緻 CAD |

UI Review 要驗證能選到四種 original depths、能理解 robot 正在取哪個 bin、能從比較找到該 run 的 decision；它不應重新決定 custody、policy 或計時數據。若 prototype 暴露缺少的必要 evidence，再精確修契約。

## 9. Acceptance 與手算 Oracle

### 9.1 必要反例與測試

| ID | 驗收情境 | 預期，並非目前測試結果 |
| --- | --- | --- |
| C1 Top target | B03 / 任一 d=0 | 0 blocker transfers；兩 policies 同 trace（除 policy metadata/decision absence）與 completion time；Target Release 到 WS 才成功 |
| C2 Buried three | B00；d=3 | blockers 必須 B03→B02→B01；§5 的 destination sequences；不得先拿 B00 |
| C3 Capacity boundary | 另用文件規格的 synthetic F=3 / N=33 變體；與 F<3 且 source 四層的不足案例 | 足夠時所有合法選擇保留容量；不足時 typed infeasible，不把 source/WS 當 buffer；不是擴張產品 fixture editor |
| C4 Revalidate / tie-break | S4/S6 同距；S6/S7 同 free capacity；一次 placement 後再決策 | exact numeric rank；Emptiest 先距離再 rank；不能沿用舊 free capacity |
| C5 Custody / terminal | Grip 前後、WS 到站未 release、WS Release 後、phase 中途 horizon | 無重複/消失 bin；success 恰 26 grid +1 WS；robot 空載；censored 保留真實 cargo，不虛構歸位 |
| C6 Claims / invalid action | 對同一最後空位發第二個 claim，隔離 robot busy 條件；non-top Grip、full stack Release、重複 completion | reject / model error 且不重複 mutation；不需要為了此測試加入 multi-robot scheduler |
| C7 Pair isolation | 27 targets ×2，改 run order，再重跑 | 54 slots 都存在；每 run 相同 initial hash；每 policy depth counts=9/8/6/4、successful blocker總數=32；沒有跨 trial 殘留 |
| C8 Evidence / 3D | headless vs UI；seek 到 Grip / Release 前後及 mid-raise；broken seq/hash | state/pose 邊界一致；viewer 不呼叫 policy；broken artifact 明確拒絕；cargo 只畫一次 |
| C9 Real user flow | 3D cutaway 選 bottom bin、Random Target、雙 policy evaluation、點 row replay、reset replay | 真實執行結果，resolved target 相同；reset 不改原 run；可旋轉／選取埋藏 bin，非預錄固定動畫 |

C3 的測試變體採 F=3：height `[4,4,4;4,4,4;3,3,3]`，source S0、target bottom；不足變體 F=2：`[4,4,4;4,4,4;4,3,3]`。以全新 synthetic IDs 依同一 row-major 規則建立；不使用任何現場資料。它們是 domain acceptance fixtures，不要求增加 UI sensitivity study。

### 9.2 一個完整 timing 手算

使用 §2 fixture、§4 預設成本、target B00：

- 四次 pickup 的 source heights 是 4,3,2,1，pickup 總時間 `2×(1+2+3+4)+4=24 s`。
- Nearest 三個 destination pre-heights 是 3,2,3，placement 含空爪回收為 `2×(1+2+1)+3=11 s`；Emptiest 是 1,2,2，為 `2×(3+2+2)+3=17 s`。
- 初始 S1→S0 為 1 edge；每 blocker 放完都回 S0；S0→WS 經 S1 為 2 edges。Nearest XY=`1+2×(2+2+2)+2=15`；Emptiest XY=`1+2×(4+2+3)+2=21`。
- WS lower 為 4 s，Release 為 1 s，共 5 s，之後不算 retract。
- 因此本模型的 **analytical acceptance oracle** 為 Nearest `55 s`、Emptiest `67 s`。

這些數字是本文規格的手算預期，**不是 simulator 實測或實驗結果**，不放到 UI 當既有 KPI。實作若不同，要用 trace 對帳找出規格或實作問題，不能硬改 metric 迎合數字。也不能由 B00 一個 case 推論所有 targets 的排名。

### 9.3 Manual demo 與證據

實作後 reviewer 應能：開啟 `m1-grid27-v1` → cutaway 選 B00 → Nearest Run → 確認三次 blocker 決策 → 在 Grip / Raise / WS Release 逐步播放 → 同 target 跑 Emptiest → 對照兩個真實 run → 跑 27-target evaluation → 按 depth 分組 → 任一 row 跳原 run。再用 synthetic failure fixture 檢查 no-destination outcome 與 partial trace。

Implementation PR 應附實際執行命令、pinned versions/commit、測試結果、fixture/hash、sample success/failure artifacts、3D 截圖或短 GIF 與文字 trace。概念圖或手算不可替代這些 evidence。

## 10. 一個 M1，三個交付 PR

| 交付 | 責任與驗收 | 依賴 |
| --- | --- | --- |
| A — Domain / DES | C1–C6、single-trial runner、per-run metrics、versioned artifacts、B00 timing ledger；提供 B/C 可用的真實 evidence | PR #1 經 Review 與 owner 授權 Merge 後，由 `main` 開分支 |
| B — 3D / Replay | C8、C9 的單 trial 流程；薄 trial/artifact bridge、真實 3D selection、Random Target、read-only replay | A 通過獨立測試；已 Merge 的 PR #2 UX baseline |
| C — Experiment / UX Integration | C7、C9 的 Compare All → result row → 同一 run；54 slots、27 pairs、depth summaries、整合驗收 | A/B 通過獨立測試；呼叫 A runner 與 B viewer |

交付細節、責任邊界、C1–C9 coverage 與三份交付契約見 [Engineering Handoff](M1_IMPLEMENTATION_HANDOFF.md)。每張 PR 提供獨立證據；Tracking Issue #3 只在 A+B+C 全部交付並覆蓋 C1–C9 後關閉。A 或 B 不得使用 `Closes #3` 提早關閉整個 M1。

後續僅保留方向：M2 研究 WS service / return / 連續 requests；M3 研究多 robot / resource claims 與最低碰撞安全。Grid/WS scaling、traffic、其他 policies 依證據另行決策。這些不屬於 A/B/C。

## 11. Implementation Issues

下列交付契約對應已建立的 Issues A #5、B #6、C #7：

- [A — Domain / DES](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/5)
- [B — 3D / Replay](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/6)
- [C — Experiment / UX Integration](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/7)

Issues 已建立並連結至 Tracking #3。以獨立 Draft PR 提供各自 evidence；實作可依 owner 授權 stacked 推進，正式 Merge 逐張由 owner 決定。

## 12. 現行決策摘要

| ID | 狀態與決策 |
| --- | --- |
| D1 Milestone | 已確認：一個完整 M1；A/B/C 三張交付 PR，非三個產品里程碑 |
| D2 Scene | 已採納：§2 exact fixture、R0/W0、per-trial reset |
| D3 Operation/time | 已採納：§4 phases、costs、Grip custody、WS Release terminal、stop ordering |
| D4 Feasibility/policies | 已採納：§5 exact keys、source exclusion、claims、逐次 revalidation、no fallback |
| D5 Trial boundary | 已確認：receipt 結束；無 SKU/service/return/restore，下一 trial 重建 world |
| D6 Stack | 已採納：Python/salabim、TS/Three.js/Vite、FastAPI；同一 runner |
| D7 Evidence | M1 contract：§7 snapshots/intervals、terminal partial evidence、同一 artifact 的 metrics/replay；A 固定 serialization version |
| D8 UI | 已確認：真實 3D 與 buried selection；PR #2 M1 revision 已完成 scope Review，已 Merge；排版為可逆選擇 |
| D9 Evaluation | 已確認：27 independent target pairs、54 runs、original-depth 分組；無 continuous throughput |

尚待完成的是 implementation Review、owner 驗收與各張 implementation Merge 決策，沒有另一輪 fixture / motion / stack 選型前置作業。若實作發現契約不足，提出具體 evidence 與最小修訂；不能在程式裡默改 timing、policy 或驗收定義。

## 13. Clean-room、驗證狀態與 review 方法

27-bin IDs、dock、gripper model 與 timing constants 是本專案原創 synthetic model。只使用本專案材料與適當授權的公開來源；不得引入 former-employer code/documents、未批准報告、CAD、customer data 或 performance metrics。

### 13.1 Public references

- [Ocado Robot](https://ocadointelligentautomation.com/systems/robot)、[Ocado Grid](https://ocadointelligentautomation.com/systems/grid)：只確認公開的 single-cell / top-grid 概念背景；不取其幾何、速度、吞吐、控制或 route implementation。本文的 dock、custody、phase durations 不是 Ocado 規格。
- [salabim Overview](https://www.salabim.org/manual/Overview.html)：DES / process mode 的選型依據；執行證據見 handoff。
- [Three.js Raycaster](https://threejs.org/docs/pages/Raycaster.html)、[OrbitControls](https://threejs.org/docs/pages/OrbitControls.html)：3D picking / camera 能力參考；不複製 example code、模型或資產。
- [FastAPI First Steps](https://fastapi.tiangolo.com/tutorial/first-steps/)：薄 HTTP bridge 的能力參考；沒有採用 cloud 或平台功能。

實作時記錄依賴版本並核對 license/notice；公開可讀不等同可任意複製。

### 13.2 驗證狀態

A/B/C 已提供實際自動驗證、完整 artifacts 與 3D 截圖，索引見 [Engineering Handoff](M1_IMPLEMENTATION_HANDOFF.md)。文件檢查、概念圖與 Codex self-checks 不替代獨立 Review 或 owner runtime acceptance。
