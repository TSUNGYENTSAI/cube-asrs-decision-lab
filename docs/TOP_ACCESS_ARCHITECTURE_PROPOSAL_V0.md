# M1 Architecture Revision — Single-target Top-access Retrieval Experiment

## Owner Decision — M1 Implementation Go (2026-11-07)

**Decision status: APPROVED for M1 implementation scope and the three concrete defaults below.** Owner explicitly stated: 「同意三組預設及 M1 Implementation Go」. This section is the latest owner decision and **supersedes earlier “pending adoption / pending implementation Go” language elsewhere in this proposal**. It is **not** authorization to auto-merge Draft PR #1/#2, not acceptance of runtime results, and not approval for M2/M3 or scope expansion.

1. **Exact fixture:** `m1-grid27-v1`, 3×3×4, 27 stable B00–B26 bins and the exact nine stack memberships in §2; single robot R0=(1,0), single workstation W0=(1,-1) via exclusive dock edge.
2. **Operations and timing:** `m1-motion-v1`, four-neighbor X-then-Y, synthetic timing constants, vertical/Grip/Release phase semantics, **Grip completion transfers bin custody** and **WS Release completion ends the trial**, plus §5 exact Nearest/Emptiest sorting and per-step validation.
3. **Implementation stack:** Python + salabim (explicit yield), TypeScript + Three.js + Vite, thin localhost FastAPI bridge, and immutable completed/terminal run artifacts for replay.

**Execution authorization:** The single M1 implementation Issue may now be created, and Codex may implement the approved M1 only via a **separate implementation PR**, respecting `AGENTS.md`. Maintain design review/merge as a separate owner gate: **both design Draft PRs remain unmerged until explicit merge authorization**. Do not infer merge approval from implementation Go. Before proposing merge of implementation code, provide actual C1–C9 test results, B00 analytical-oracle reconciliation and real 3D replay evidence.

**UX alignment:** [Draft PR #2](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/2) is a visual/interaction reference, not an M1 backend contract. Replace its outdated multi-robot/large-grid/throughput mock semantics with the approved fixed 3×3×4 single-target workflow before treating it as a production UI spec.

---

**日期：**2026-11-07（Asia/Taipei）

**狀態：**Architecture revision for review；owner 已確認 M1 範圍，本文的具體 model / timing / technology 建議尚待採納。**沒有 implementation Go、Issue creation 或 merge 授權。**

**唯一 review surface：**[Draft PR #1](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/1)，branch `design/top-access-discovery-20261107`。沿用原檔路徑，讓已有連結仍指向最新提案。

## 1. Readiness 判斷與要求來源

**現在已足夠整理出一版可以交給實作者的 M1 架構文件，不需要再增加功能。**本版把操作時機、兩個 policy、trial reset、比較分母與 3D replay 的必要細節補成可驗收的建議基線。是否開始實作仍由 owner 明確 Go；「可開工的文件」不是「已授權開工」。

最小完整 M1 是：**固定 3×3×4 synthetic scene → 點選／Random Target → Nearest 或 Emptiest 搬移 blockers → Target 交給 WS → 結果比較與同一 run 的真實 3D replay**。headless correctness 是 M1 內部 checkpoint，不能單獨宣稱 M1 完成。

### 1.1 已確認與仍屬建議

| 類別 | 本版狀態 |
| --- | --- |
| Owner-confirmed scope | 3×3 grid、height ≤4、單 cell robot ×1、edge WS ×1；兩種 in-grid blocker policies；3D 任意 bin selection；target 轉入 WS custody 結束；每 trial 回到相同初始狀態 |
| Owner-confirmed exclusions | 無 Surface Staging、WS service、SKU / order quantity、return、restore、連續 orders、多機交通；沒有額外 custody buffer |
| Fixture baseline 建議 | 採 owner 提出的 27 bins / 75% occupancy 與 `[4,4,4;4,3,3;2,2,1]` 作第一個 fixture；本版補 stable IDs、robot start、WS dock。此前留言將高度分布列為候選，故不冒稱 exact fixture 已另行批准 |
| 本版明確推薦 | Manhattan-from-target-stack Nearest；Emptiest 依 free capacity、距離、ID；fixed four-neighbor XY path；depth-dependent gripper phases；54-run exhaustive paired evaluation；completed-trace 3D viewer |
| 尚未驗證 | 所有 runtime / UI / policy results；DES 與 frontend 整合、replay rendering、效能、實際操作理解度；下列數學推導不是執行測試 |

### 1.2 PR review / decision precedence

已依序閱讀 [AGENTS.md](../AGENTS.md)、[original brief](CODEX_DESIGN_BRIEF.md)、[discovery brief](TOP_ACCESS_ARCHITECTURE_DISCOVERY_V0.md)。本輪開始時 PR head 是 `595666d96880b51ff78dca715219194d0b45d1d6`，只有文件；有一份 COMMENT review、三則方向更新，沒有 inline review comments。

| PR 輸入（由早至晚） | 本次如何處理 |
| --- | --- |
| [ChatGPT architecture review](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/1#pullrequestreview-5812515578) | 保留 single writer / validation / recorded replay；3D 成為 M1 必需；垂直 phase 與 custody 一起定義。早期「WS 下一階段」已被後續 owner 範圍取代 |
| [Single-cell robot + digging comparison](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/1#issuecomment-6707836339) | 保留單 cell、3D selection、M1 必須比較；連續 throughput / reinsertion 建議已被最後留言取代 |
| [WS + surface alternatives](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/1#issuecomment-6707950090) | 保留 delivery-to-WS；Surface Staging、service / return / continuous-cycle 要求不進 M1 |
| [Latest owner scope refinement](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/1#issuecomment-6708015174) + 本次 owner 訊息 | 本版 M1 範圍基準：獨立 single-target trials、Nearest / Emptiest、同 fixture、WS receipt 結束、不宣稱 throughput |

本版**取代原 proposal 的 M1/R1/P1 scope、Issue 草稿與 D1–D9 建議**；原稿可由 Git history `595666d` 查閱。兩份 brief 保留歷史，不另把其中整份文件改標 Approved。後續 roadmap 不能把已排除的能力偷偷放回 M1。

## 2. 固定場景、Trial 與 Experiment

### 2.1 可實作的 fixture 建議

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

### 3.2 小型實作形狀與取捨（建議，待 Go）

| 選項 | 評估與本版決定 |
| --- | --- |
| 單程序 domain + DES + artifact | **採用建議**；少數責任模組即可，沒有 aggregate framework、CQRS、event bus 或 services 分拆 |
| Python + salabim | **建議選定作 M1 baseline**，使用 explicit-yield process 模式、關閉內建 animation；DES 負責 clock / delays，domain 管資源 truth。比 v0 的「候選未選」再收斂一步；不建立多引擎 adapter registry |
| 最小自製 queue / SimPy | 都可完成單 robot；自製 queue 易擴成基礎設施，SimPy 暫無推翻既有 salabim 偏好的具體需求。保留替代分析，M1 只實作一套 |
| TypeScript + Three.js + 輕量 build tooling | **推薦原生 TS、Three.js、Vite**；真實 scene、camera orbit、mesh picking，少量 HTML controls；不需要 React 或大型 state framework |
| SVG / 2D / salabim animation | 不能滿足已確認的 selectable / rotatable 3D milestone，故不作 M1 驗收替代 |
| Python localhost HTTP bridge | **推薦薄 FastAPI layer**，只作 request validation、呼叫相同 runner、取回 artifacts；headless runner 不依賴 HTTP。較手寫 HTTP parsing 多一依賴，但避免 transport plumbing |
| 完成後載入 artifact vs live streaming | **選 completed/terminal artifact**；每 trial 很小，先保證 replay 可重讀。不做 WebSocket、job queue、sim pause/resume 或 remote deployment |

salabim 官方說明提供 process DES，explicit-yield 與 yieldless 兩種模式；這支持上述候選可行性，不表示本專案已完成整合。[salabim Overview](https://www.salabim.org/manual/Overview.html) Three.js 官方有 mouse picking 的 [Raycaster](https://threejs.org/docs/pages/Raycaster.html) 與 orbit/zoom/pan 的 [OrbitControls](https://threejs.org/docs/pages/OrbitControls.html)；最小 HTTP path operations 可參考 [FastAPI 官方文件](https://fastapi.tiangolo.com/tutorial/first-steps/)。具體相容版本、依賴鎖定與 license notices 在獲 Go 後的實作 PR 記錄；本次未安裝、未 benchmark。

## 4. Operation / Timing Model

### 4.1 原創抽象幾何與固定成本

以下為待採納的 **synthetic model `m1-motion-v1`**，不取用任何商業機器人的尺寸、速度、效能或 CAD：

| 參數 | 建議值 / 意義 |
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

**Start** 原子檢查前置條件、取得必要 claims / locks、寫 active phase；**phase completion** 原子更新 domain state。為了讓垂直動畫與實體拿取一致，本版把舊「整個 lift 完成才 pop」細分為 grip / raise：**Grip completion 就把 bin 從 stack 移到 robot；raise 期間已屬 robot custody。**這是對 v0 timing 的明確修訂。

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
| Seeded sample（同一機制的小選項） | 從固定排序的 bin list 以有放回抽樣產生 k 個 target IDs；兩 policies 共用同一份 resolved list | 保存 seed、generator/version、k、target list 與 occurrence index；重複 target 是重複展示，非新獨立證據 |

Random Target 可用固定 Python RNG implementation/version + seed + draw index 解出 target；**resolved target ID 才是 replay / comparison 的必要輸入**。不能讓兩個 policies 各自抽樣，也不能只保存 seed。M1 operation durations 與 policies 都 deterministic，沒有外生 arrivals / service draws，故不建立舊版的 workload generator framework。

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

推薦一個 run 資料夾：`manifest.json`、`records.jsonl`、`summary.json`。這是本版建議格式，實作 Go 後 version/pin；不是已存在檔案。snapshot 直接嵌在小型 boundary records，避免先建 checkpoint index / database。experiment 另有 target list、pair mapping 與 summary，可直接指到 run artifacts。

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

| 現在可採納的 implementation contract | 可等待第一次 UI Review / 可逆實作選擇 |
| --- | --- |
| stable bin/stack/run/decision IDs；固定 initial scene 與 per-trial reset | panel 位置、色彩、camera presets、cutaway 控制樣式 |
| Grip/Release custody、phase timing、WS receipt terminal；domain Z-up | renderer mesh 美術、細微 spacing、highlight 動畫 |
| Nearest/Emptiest exact keys；每步重驗容量 | policy 說明文字、候選表顯示密度 |
| manifest / snapshot / interval / failure / pair references | precise transport paths、檔案下載 UI、圖表或 table 的版型 |
| 同一 artifact 驅動 replay、metric row 可指向 run/decision | timeline styling、鍵盤捷徑、inspection 預設欄位 |
| 3D、手動與 Random Target、基本比較都是 M1 必需 | 不等待完整三模式 dashboard、layout editor 或精緻 CAD |

UI Review 要驗證能選到四種 original depths、能理解 robot 正在取哪個 bin、能從比較找到該 run 的 decision；它不應重新決定 custody、policy 或計時數據。若 prototype 暴露缺少的必要 evidence，再精確修契約。

## 9. Acceptance 與手算 Oracle（全部待實作）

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

## 10. 一個 M1，三個內部 checkpoints

| Checkpoint | 交付與完成證據 | 範圍界線 |
| --- | --- | --- |
| A. Domain / timing correctness | C1–C6、手算 oracle、state snapshots、真實 successful / failed runs | 內部 gate；沒有 frontend 不能稱 M1 完成；不延伸到 SKU/service/return |
| B. Same-run 3D inspection | C8–C9 的 selection、vertical choreography、playback / failure inspection | 真實 3D 必須在 M1；不以 2D fallback 或 cosmetic animation 替代 |
| C. Paired policy evaluation | C7、27-target pairs、depth groups、metrics reconciliation、result→replay | 也屬 M1 必需，不延後至舊 E1；不擴成通用 experiment platform |

B 的 layout review 可在 A 進行時開始；C 的小型 runner 可使用 A 的同一入口。完成條件是 A+B+C 全部，不另創兩個互相拖延的產品里程碑。第一個 implementation Issue 包含完整 M1，可在同一 Issue 內逐 checkpoint review。

後續僅保留方向：M2 才研究 WS service / return / 連續 requests 的 closeout 與 inventory semantics；M3 才加多 robot / resource claims 與最低碰撞安全；再依證據決定 grid/WS scaling、traffic、其他 policies。Surface Staging 不列為預設下一步，也不在 M1 留空介面。

## 11. 第一個 Implementation Issue 草稿（未建立）

### Title

`[M1] 3×3×4 single-target-to-WS experiment with Nearest/Emptiest comparison and recorded 3D replay`

### Problem / intended outcome

目前 repository 只有設計文件。需要一個完整可操作的 single-retrieval experiment：從同一個原創 fixed scene 選 target，依兩種合法 blocker-destination policy 搬移、交付 WS，並以實際 run 證據比較時間／距離與重播決策。不能只交付 headless engine 或預設動畫。

### Prerequisites / authorization

Owner 接受本文的 M1 baseline（尤其 §2 fixture、§4 timing/WS interface、§5 policies、§3 technology recommendation）並明確 Go 後，才建立此 Issue 及 implementation PR。此文與 PR discussion 均不是 implementation / merge authorization。

### Scope

- `m1-grid27-v1`：九 stacks、capacity4、27 stable bins、一 robot、一 WS dock；fresh world per trial。
- §4 的 empty/loaded XY、gripper lower/raise、Grip/Release custody、terminal WS receipt，使用一套 salabim driver。
- §5 的 deterministic Nearest / Emptiest 與 domain revalidation；不含 target selection optimization。
- §6 的手選／seeded random target、27-target exhaustive paired evaluation、小型 sample target-list option；按 original depth 的 metrics table。
- §7 artifacts、terminal failures、deterministic replay；§8 真實 3D、cutaway picking、camera controls、timeline、candidate inspector、result-to-run drill-down。
- C1–C9 與手算 timing oracle；headless 與 UI 共用 runner。

### Out of scope

Surface buffer、WS service、SKU/quantity/order allocation、return/restore、連續 workload、live streaming、multi-robot、MAPF、charging、layout editor、sensitivity dashboard、solver/policy plugin framework、database、auth、cloud deployment、商業硬體效能驗證。

### Deliverables

1. 最少責任模組的 Python domain / driver / policies / recorder / evaluator，以及薄 localhost bridge；不預建通用 framework。
2. TypeScript / Three.js viewer，所有動作讀 artifact interval，無第二套 simulator truth。
3. 明確版本的 fixture、model config、run/experiment artifacts 與使用說明；實作時補實際可執行命令，現在沒有可宣稱的 CLI。
4. 小型 invariant / counterexample / integration tests；一個 successful 和一個 failure artifact；真正執行畫面與 reproducibility metadata。

### Acceptance checklist（全部尚未執行）

- [ ] 3D 中能選到任意 B00–B26（含 d=3），可旋轉／縮放／cutaway；Random Target 的 resolved ID 可重現。
- [ ] Nearest / Emptiest exact keys 與 §5 三次選擇一致；每步重算合法容量，no fallback。
- [ ] Top-only、capacity、claims、exactly-one custody 維持；Grip / WS Release 邊界與 §4 一致；成功 state=26 grid+1 WS、robot 空載。
- [ ] B00 的完整 trace 與 §9.2 手算 oracle 對帳；total time 能分解為 XY+vertical+grip/release。
- [ ] 27 targets ×2 產生 54 個 independent runs；initial hashes 一致；depth 9/8/6/4；每 policy successful blocker總數32；改執行順序不變。
- [ ] 所有結果列出 outcome；time comparison 只用 matched valid successes 並顯示分母；沒有 continuous throughput 或假 KPI。
- [ ] Headless/UI 相同 config 的 normalized evidence 一致；3D 每 phase 讀同一 artifact；播放／reset 不重跑政策；broken/partial trace 不偽裝完成。
- [ ] C1–C9 所需正反例通過；實際成功／失敗執行與 3D evidence 可重現。
- [ ] 文件與 dependency provenance 保持 clean-room；沒有來源不明的 CAD、code、data 或 vendor performance constants。

### Risks / handling

- 隱藏 bins 不可點：以 cutaway 和 picking filters 明確驗收，不把選擇退化成只能點 top bin。
- Vertical visual 與 custody 分歧：Grip/Release 作真正 state transition；intermediate pose 只取 interval，單一 bin mesh。
- 不公平比較：每 run fresh world，固定 exact bin placement/target/model/robot/WS；policy 為唯一 treatment。
- 指標缺少差異被誤認失敗：blocker count 相同是 invariant；看時間／距離，不追求兩 policy 一定有輸贏。
- scope 擴張：一 Issue 包含 A+B+C，明確排除 return/service/multi-robot；只做 27-bin 邊界內的資料與 UI。

### Tests / evidence / reviewer decisions

依 §9 驗收，保留 trace 可對帳的 model-level證據與實際 3D 使用證據。Reviewer 確認 §12 的 proposed defaults 是否採納；必要修訂留在文件，不在程式裡偷偷換 metric / timing。M1 完成後再評估 M2，不提前建立 later implementation Issues；merge 另需 owner 授權。

## 12. D1–D9 修訂與剩餘決策

「Owner confirmed」僅指範圍要求；不表示整份架構 approved。建議 reviewer 對下列 proposed defaults 一次審閱，不再開一輪擴張功能的 discovery。

| ID | 本輪狀態 / baseline | 殘餘決策與本版建議 |
| --- | --- | --- |
| D1 Milestone | **Owner confirmed：**M1 同時有 3D、end-to-end trial、兩 policy 比較 | 採 A/B/C 作內部 checkpoints；舊 R1→P1→E1 不再適用 |
| D2 Scene | **Owner confirmed：**3×3×4、1 robot、1 WS、single target reset | 採 §2 的27-bin mapping、R0=(1,0)、W0=(1,-1) 作 exact first fixture；候選 height 分布未假稱已正式批准 |
| D3 Operation/time | 範圍外推已移除；**本版 proposed：**phase completion 改 state | 採 Grip custody transfer、WS Release terminal、§4 的成本/geometry/stops；這組會影響研究結果，須明確隨 Go 採納或修訂 |
| D4 Feasibility/policies | **Owner confirmed：**合法 in-grid Nearest/Emptiest | 採 §5 exact keys、source exclusion、每步 reserve/revalidate、no fallback；不保留 return capacity |
| D5 Trial boundary | **Owner confirmed：**receipt 結束、無 service/return/restore | 不建立 SKU/order model；新 world reset，WS terminal occupancy 合法；不用 cleanup 假造連續流程 |
| D6 Stack | **本版 proposed implementation baseline** | Python+salabim explicit yield；TS+Three.js+Vite；薄 FastAPI；只一套 runner，不再要求多引擎探索 |
| D7 Evidence | 保留已獲正面 review 的 same-run / single-writer 邊界 | 採 full boundary snapshots + action intervals、completed/terminal artifact；不做 resume/event-sourcing framework |
| D8 UI | **Owner confirmed：**真實可選取/旋轉的3D；M1內比較 | cutaway 為實作建議；UI review 只收斂可讀性與 layout，不延後3D或改 domain 時機 |
| D9 Evaluation/roadmap | **Owner confirmed：**independent paired trials，非 continuous throughput | 採 27 targets 全枚舉、depth 分組、54 runs；不加大量統計/長期效能需求；後段僅簡短 roadmap |

**結論：**沒有需要再擴張研究範圍才能解決的架構阻礙。exact fixture、motion/WS timing、技術選擇已有明確推薦，足供一次 review 後 Go；它們仍是待採納的設計選擇。UI 美術與排版不需先完全凍結，但 same-run 3D acceptance 不能被省略。

## 13. Clean-room、驗證狀態與 review 方法

本輪只讀本 repository 的設計文件、PR review/comments 與公開官方來源。未使用 workspace 其他歷史專案、former-employer code/documents、sanitized-but-unapproved reports、CAD、customer data 或 performance metrics。27-bin IDs、dock、gripper model 與 timing constants 都是本專案原創 synthetic proposal。

### 13.1 Public references

- [Ocado Robot](https://ocadointelligentautomation.com/systems/robot)、[Ocado Grid](https://ocadointelligentautomation.com/systems/grid)：只確認公開的 single-cell / top-grid 概念背景；不取其幾何、速度、吞吐、控制或 route implementation。本文的 dock、custody、phase durations 不是 Ocado 規格。
- [salabim Overview](https://www.salabim.org/manual/Overview.html)：DES / process mode 的選型依據；尚未執行整合。
- [Three.js Raycaster](https://threejs.org/docs/pages/Raycaster.html)、[OrbitControls](https://threejs.org/docs/pages/OrbitControls.html)：3D picking / camera 能力參考；不複製 example code、模型或資產。
- [FastAPI First Steps](https://fastapi.tiangolo.com/tutorial/first-steps/)：薄 HTTP bridge 的能力參考；沒有採用 cloud 或平台功能。

查閱日 2026-11-07。未複製第三方 code/assets/data；實作依賴版本與 license/notice 核對是 Go 後採用套件時的工作，不把公開可讀當成可任意複製。

### 13.2 Skills feedback 與實際 evidence

沿用 `semantic-boundary-review`：本次具體發現「robot 到 dock」≠「WS 收到 target」，以及整段 lift 的 custody 邊界需要細分才能支援真實 3D；已用 Grip/Release phase 解決。沿用 `engineering-scope-review`：現有文件的 SKU/service/return 與延後比較不符最新 M1，已刪除，並將 headless gate、3D、比較收在同一里程碑。

對後續 skill 使用的改善建議是：維持「操作終點＋反例＋使用者可見證據」的對照，避免把 phase model 擴成機械數位分身，也不要因為叫 research slice 就延後產品驗收。這是本次文件 review 的觀察，不是 runtime / skill benchmark；沒有證據需要修改 skills 本身。

本次僅進行文件／來源／引用／範圍與算術一致性檢查。所有 executable fixtures、simulator tests、3D render、performance 和 policy measurements **均未執行**。待後續 implementation PR 提供真實 evidence；本輪止於同一 Draft PR 的 architecture revision。
