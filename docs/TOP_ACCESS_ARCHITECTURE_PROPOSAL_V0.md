# Top-access Architecture Proposal v0 — 供 Owner / ChatGPT Review

**日期：**2026-11-07（Asia/Taipei）

**狀態：**Proposed / Not Approved；Architecture Exploration & Proposal Only。

**Review surface：**[既有 Draft PR #1](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/1)，branch `design/top-access-discovery-20261107`。

**交付範圍：**本文件、可編輯 Mermaid、第一個 implementation Issue 的文件內草稿；沒有實作、套件安裝、runtime scaffold、已建立的 implementation Issue 或 merge。

## 1. 結論、事實與決策狀態

建議採用 **單程序、單一 domain state writer、離線 run artifact + replay**。先用一個小型 deterministic top-access research slice 驗證取貨、移走 blockers、port service、動態歸位的語意，再直接接一個能選 policy、執行真實 run、檢視同一份紀錄的 product slice。兩者合稱第一個可用里程碑；research slice 單獨完成，不代表使用者體驗已交付。

不先做通用 simulator 平台，也不讓 robot animation 定義 domain。推薦 Python；salabim 是 DES 首選候選，但本次不定案、不安裝。UI 技術與實際序列化欄位要待第一次 UI Review；實體身分、因果順序、狀態權責和 outcome 語意可先形成共同設計基線。

### 1.1 已查證的 repository 事實

依序讀取 [AGENTS.md](../AGENTS.md)、[CODEX_DESIGN_BRIEF.md](CODEX_DESIGN_BRIEF.md)、PR branch 的 [TOP_ACCESS_ARCHITECTURE_DISCOVERY_V0.md](TOP_ACCESS_ARCHITECTURE_DISCOVERY_V0.md)。本次開始時 PR head 為 `bbba27203cd16d366b0c5f06d90d986201376dc7`，base 為 `main`；PR 為 open / draft。branch 僅有 `AGENTS.md`、`README.md` 與上述兩份 brief，沒有 simulator、UI、測試、依賴宣告或驗證結果。開始檢查時 PR discussion、inline comments、reviews 均為空。

舊 brief 的 visual-first 與新 brief 的 research-first 都是設計輸入；新 brief 明確未核准取代舊順序。README 的較早 PR 流程敘述不構成本次阻擋：owner 已明確要求更新同一個 Draft PR，AGENTS 與兩份 brief 也允許此文件 review 流程。

### 1.2 要求、假設與建議分開

| 類型 | 內容 |
| --- | --- |
| 已確認限制 | Clean-room；synthetic inputs；proposal only；沿用 PR #1；owner 保留 Go / Hold / Merge；policy 不得寫入 truth；replay 必須對應原 run |
| 最新提出的研究方向 | 比較 bin selection、blocker destination、target return、restore 對可行性、服務與未來 accessibility 的交互影響；尚待 owner 接受為 v0 主軸 |
| 本提案工作假設 | 一 grid、一 robot、一 port、robot/port 各容納一 bin；FIFO 單一 active order；每單一 SKU、一件且由一 bin 完整供應；均質 stack eligibility；有限 workload |
| 本提案建議 | 兩個相接 slice；狀態在離散 operation completion 原子轉移；completed trace viewer；先 deterministic heuristics；不先做 N-robot traffic |
| 未驗證 | salabim 適配成本、trace 大小、UI 可讀性、實際效能、policy 優劣與外部有效性；下列案例都是待實作驗收設計 |

## 2. Visual-first 與 Research-first 的明確調和

| 候選順序 | 好處 | 成本 / 風險 | 判斷 |
| --- | --- | --- | --- |
| A. 原 visual-first：1/N robot → bins → stacks → experiments | 很早看到移動；直接回應舊版期待 | 首先投入 routing/conflict，尚無 inventory 問題；移動事件可能不夠表達 custody / inventory | 若 owner 堅持 N-robot 為首要，仍可選；不是本次推薦 |
| B. 純 research-first：完整 headless lab → UI | 易先檢驗 domain 與批次結果 | 容易長成不可檢視的平台，UI 需求晚期才揭露；失去可見進展 | 範圍過大，不推薦 |
| C. 小 research slice R1 → 緊接 product slice P1，UX 同期 review | 先證明操作有意義，迅速讓同一 run 可見；減少假動畫和 speculative API | 第一個 research checkpoint 尚無 frontend；需要 owner 接受延後 N-robot | **推薦，待 owner 決定** |

**具體改變：**把「一 robot 的 bins / blockers / return」提前到 R1；把「真實一 robot 移動 + replay」放入緊接的 P1；把 N-robot 與碰撞語意延到資源／交通研究。舊版要求的可見性保留為第一個可用里程碑的完成條件；並未聲稱原本的 N-robot-first 要求已滿足。

R1 完成後，下一個交付就是 P1，而不是擴展 policies、批次 framework 或 solver。UI 概念 review 可與 R1 並行，但概念互動與數字必須標記 **Concept / Not Implemented**。本次不製作 executable prototype。

若 owner 選 A，替代範圍必須重新核准：例如以單一共享 transit resource 序列化 N robots，可誠實展示資源等待，但不能稱作空間碰撞模擬；若必須同時在格點上移動，則需 vertex / opposite-edge exclusion、等待與 deadlock outcome，這會擴大第一里程碑。不得偷偷加入 full MAPF 以補齊差異。

## 3. 最小架構與候選方案

### 3.1 系統形狀

| 方案 | 優點 | 代價 / 捨棄原因 |
| --- | --- | --- |
| UI 或 DES process 各自持有 bins / resources | 初始畫面或 process 容易寫 | 真實位置可能有多份；headless 與 replay 易分歧；不採用 |
| **單一 domain state + 明確 transition + DES driver** | 易檢查 custody、預約與完成；可換時間排程而保留語意 | 必須明訂 adapter 與 domain 的權責；推薦 |
| 完整 event-sourced aggregate / CQRS 系統 | 天然 audit、可重建、多 consumer | command bus、schema migration、aggregate 協調尚無需求；不採用 |
| 多 service / database / job queue | 可擴展批次與多人使用 | 現在沒有對應需求；會先承擔一致性與部署成本；延後 |

以下是邏輯責任，不是必須建立的 Python packages、classes 或 network services。初期可以在少數檔案中完成。

```mermaid
flowchart LR
    S[Scenario + frozen workload] --> R[Run driver / DES clock]
    R --> D[Domain validator + transition executor]
    D --> W[(Authoritative world state)]
    W --> O[Read-only observation + legal candidates]
    O --> P[Policy]
    P -->|proposal only| D
    D -->|committed effects / decisions / outcomes| A[Run artifact]
    W -->|initial / boundary snapshots| A
    A --> M[Metric projection]
    A --> V[Replay projection]
    V --> U[Viewer / inspector]
    E[Experiment runner] -->|one immutable run config each| R
    U -->|new run request, new identity| R
```

- **Scenario/workload producer：**建立配置、initial state、有限外生 arrivals / demand / service draws；run 開始後不可原地修改。
- **Domain：**唯一可修改 bins、inventory、orders、operations、資源占用與 reservation 的權威。驗證 initial state 與每個 transition。
- **DES driver：**安排 arrival、operation completion 與 decision wake-up；持有 scheduler queue 和 simulation clock。時間推進不代表業務完成。
- **Policy：**只回傳 proposal；不讀 DES queue、不改 world、不碰未到達需求。
- **Run recorder：**記錄已提交 effects 與 decision evidence；不是另一個 state writer。紀錄失敗時不能回報有效成功 run。
- **Experiment runner：**組合配置、逐次啟動獨立 run、檢查可比性；第一版是單程序序列執行，沒有分散式 orchestration。
- **Replay / metrics：**唯讀衍生表示。viewer 可持有 projection、選取與播放時間；不能反向修正原 run。

### 3.2 State ownership 與 domain 概念

```mermaid
flowchart TB
    D[Domain: single writer] --> G[Grid / ordered stacks]
    D --> B[Bin identity + inventory + custody]
    D --> Q[Order demand + allocation + fulfillment]
    D --> X[Operations + reservations]
    D --> RP[Robot / Port resources]
    G -. ordered membership agrees with custody .-> B
    Q -. allocates quantity, not location .-> B
    X -. owns capacity claims and locks .-> RP
    X -. reserves free capacity, not a physical bin .-> G
    B -. exactly one: stack / robot / port .-> RP
    P[Policy proposal] -->|validate| D
    C[DES clock] -->|due completion| D
```

| 概念 / 事實 | 作者與唯一權威 | 必須保留的意思；不可混用 |
| --- | --- | --- |
| Grid / Stack | scenario 宣告幾何與容量；domain 持有執行中 bottom-to-top bin 序列 | `stack_id` 穩定；座標不等於 identity；depth 為可推導值，top depth = 0；不用泛用 slot 混稱庫格與 bin 內 compartment |
| Bin | scenario 建立 stable `bin_id`；domain 管 custody / inventory | 實體 bin 與 SKU 不同；bin 可清空仍存在；初期不建 compartment 模型 |
| SKU / quantity | scenario / workload 指定需求；domain 在服務完成時扣量 | 單位為整數件；available = on_hand − allocated；allocation 是承諾，不是扣庫存或搬運 |
| Order / request | 外生 arrival 才成為可見 order；domain 管進度 | arrived、allocated、fulfilled、infeasible、censored 等語意；fulfillment 與 return completion 分開 |
| Robot | domain | 位置或 travel segment、最多一 bin、idle / handling / traveling；機器人 custody 在 travel 期間不變 |
| Port | domain | 一個實體 bin 的接收／service 位置；service 可結束但 bin 仍占 port，直到 pickup 完成 |
| Operation | driver 提請、domain 接受與更新 | 有 purpose、參與實體、開始／預定完成／實際完成、status；task 是多個 operations 的目的，不是第二份 truth |
| Reservation / lock | domain 原子授予；owner 為 operation 或 retrieval journey | capacity claim、bin quantity allocation、robot/stack exclusive lock 分別記錄；每一個都有釋放時機 |
| Scenario / Run / Experiment | scenario 作者、run driver、experiment runner 分別管理 | scenario 是輸入；run 是一次執行；experiment 是一組具比較設計的 runs；不能把三者共用一個「simulation id」 |
| Event / projection | domain 產生 effect；recorder 保存；viewer 推導 | event 表示已發生事實或明確 diagnostic；projection 的 render position 不是實際 custody |

可在 memory 以索引加速查找，但 index 必須由相同 transition 更新或重建；不能同時允許 stack list 與 bin.location 分別被修改。推薦將有序 stack membership 作為 stack custody 的權威表示，robot / port 各持 custody membership；bin location lookup 是其唯一可重建索引。每次提交驗證所有 bin 恰有一個 membership。

## 4. 合法操作、時間與失敗語意

### 4.1 時間契約與 lifecycle

**推薦：**operation start 原子完成前置驗證、取得 reservations / locks、標記 active；實體 custody 與 inventory effects 在 completion 原子提交。travel 在 start 記錄起訖與時間區間，在 completion 更新 robot 已到達位置。lift / lower 的途中以 active operation 表達，不再增加一套半吊掛物理模型。

這是明示的抽象：lift 完成前 bin 仍屬原 stack，但 stack 被鎖，不能再被取走；完成後 bin 一次移到 robot。畫面可以插值，不能因此提早更改 bin membership。初期所有實體 operation duration > 0，避免零時間操作循環。

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Rejected: invalid / stale
    Proposed --> Waiting: temporarily unavailable
    Proposed --> Active: validate and acquire atomically
    Waiting --> Proposed: relevant state change
    Active --> Completed: due time and valid completion
    Active --> Interrupted: horizon / execution error
    Completed --> [*]
    Rejected --> [*]
    Interrupted --> [*]
```

`Waiting` 是尚未開始的 intent，不得先占一半 resources 再等待另一半。初期沒有 active-operation cancel / rollback 功能。若預約不再有效或 invariant 壞掉，屬 model error，停止並保存現況；不能倒放已完成移動或扣庫存。未來真實設備故障／恢復策略需要另立語意，不能假設自動回原位。

### 4.2 最小 operations 與 effects

| Operation / decision | Start 必要條件與 claims | Completion 的原子 effect / release |
| --- | --- | --- |
| Allocate order | 已到達、需求未滿；選中 bin 可用數量足夠 | 即時 domain transition：建立 order-bin quantity allocation；不扣 on_hand；第一版一單一 bin |
| Empty travel | robot 無 bin、無其他 active op；已知起訖 | robot 到達目的地；釋放本段 busy claim；沒有格點占用推論 |
| Lift top bin | robot 在 source 且空載；bin 為 top；取得 stack / robot lock；移動目的地已有 capacity claim | stack pop → robot custody；source lock 釋放；目的 capacity claim 延續至放置 |
| Loaded travel | robot 持有指定 bin、目的 claim 仍有效 | robot 到達；bin 始終在 robot；claim 不因 travel 結束而釋放 |
| Lower to stack | robot 到達；持有 bin；目的 stack lock；`height + other_reserved < capacity`，自己的 claim 可轉占用 | robot → stack append；消耗自己的 capacity claim；解除 stack / robot operation lock |
| Deliver to port | robot 到達、port claim 有效且沒有另一 bin | robot → port；port claim 轉 occupancy；robot 可 idle；port 尚未空出 |
| Service | port 有 allocated bin、order allocation 有效、service resource 可用 | 扣 on_hand、扣 allocation、增 fulfillment 同一提交；order 可 fulfilled；port 仍持 bin |
| Pickup from port | robot 在 port 且空載、service 已完成、return capacity 已保障 | port → robot；此時才釋放 port occupancy；之後 travel / lower |
| Restore blocker | 明確 restore proposal；該 bin 現在仍 top、原 stack 合法且有容量 | 以相同 lift/travel/lower 執行，purpose=`restore`；不是回復 snapshot |

每個完成的 sub-operation 都釋放自身 robot operation lock；bin custody 與跨段 destination claim 則保持到明訂的轉移點。後續操作仍必須匹配該 bin / journey，不能因 operation lock 釋放就把載貨 robot 當空車。service completion 只釋放 service claim，不釋放 port custody。

journey 的目標是 `relocate blockers → retrieve → service → return → optional restore`；不要把整個 journey 當成單一原子 transaction。它的每個已完成物理 effect 都是後續 policy 的真實輸入。

**目的地與歸位保障：**blocker lift 前先 reserve 一個 destination capacity；claim 由這次 move 持有直到 lower。target lift 前先 reserve port；target lift completion 同時把 source 新空出的一格轉成 journey-owned return capacity，作為可回原 stack 的最低保障。return policy 可以選其他 stack，但要先原子取得新目的 capacity 才釋放舊 claim；選回 source 則轉用自己的 claim。這會限制其他 jobs 使用那一格，是明示的 v0 feasibility 偏好，不可把其結果當作無預留策略的效能。將來比較不保留 return capacity 要另列 model variant。

第一版 FIFO dispatcher 一次只執行一個 journey；外生 arrivals 仍可排隊。robot 在 port service 時可 idle，dispatcher 的序列化限制不是 robot「忙碌」。R1 不模擬服務期間搶做下一單，因此不能由此估算多 robot 吞吐。

### 4.3 成功、等待、拒絕與終止

| 情況 | 明確結果 | 不可混淆 |
| --- | --- | --- |
| proposal 不是候選、數量錯誤、違反 top/capacity | `decision_rejected` + reason + state reference；state 不變 | 不是已發生的移動，也不是自動換 policy 成功 |
| observation revision 過期 | `stale_decision`；重取 observation，再決策 | 不是實體 infeasibility |
| resource 暫忙，已知有 future release | `waiting`，記 wait cause；release 後重新驗證 | 不可立即把 order 判定無解 |
| 無合法 blocker destination，且無會改變容量的既定進行中事件 | `infeasible` + failing state + admissible-action scope | 只表示目前模型與動作集合下不可繼續，不宣稱一般 BRP 無解 |
| policy crash / invalid proposal | run `policy_error`，保留 rejected decision | v0 不 silent fallback，避免混淆比較對象 |
| invariants / recorder 出錯 | run `model_error` / `artifact_error`，artifact 標 partial / invalid | 不納入有效 policy performance 平均值 |
| simulation horizon 到達 | run `censored`；未 fulfilled order 標 censored；active op 保留 interrupted context | 不是 failure，也不能當完成時間 |
| wall-clock budget 到達 | run `timed_out`；標 compute budget，區分 simulated horizon | wall time 不加入 simulation cycle time |
| scheduler 空但還有未完成業務／未釋放工作 | `stalled`；保留 pending intents / claims | queue empty 不等於成功 |
| 無未來 arrival、所有 orders fulfilled、所有 bins 在合法 stacks、robot/port 無 cargo、所有選定 restore 已結束、無 active ops / claims | run `completed` | order 在 service 結束 fulfilled，不代表 run 已 completed |

R1 遇永久 infeasible 採 fail-fast 並保存當前 state；其他尚未處理 orders 記 `not_evaluated_after_stop`，不要冒稱也無解。後續實驗若要 skip/continue，須把停止規則列入比較條件。終止 snapshot 保存未釋放 claims 及 owner，作為停止當下證據；run teardown 丟棄整個 isolated world，不以虛構 completion 清空。正常 completion 與 start rejection 必須沒有洩漏 claims。

### 4.4 最少 invariants 與易錯反例

1. 所有 bins 恰好一個 stack / robot / port custody；robot/port capacity 不超量；stack membership 沒有重複。
2. 只可 pop top；lower 不超 capacity；height 加尚未轉為 occupancy 的 incoming claims 不超 capacity。claim 轉占用必須同一提交，不能雙算。
3. `on_hand >= allocated >= 0`；無補貨的 R1：initial inventory = remaining on_hand + fulfilled quantity；每單 fulfillment 不超需求。allocation 的建立／取消不改此守恆式。
4. operation start、completion、reservation 的 owner 與版本吻合；重複 completion 不得再次扣庫存或移 bin，應回報 model error。
5. domain revision 只隨成功提交遞增；rejected proposal 不改 world；event seq 則可因 diagnostics 增加。
6. 所有 t 單調非遞減；同時事件有唯一 seq；viewer step 不能重跑 policy。

## 5. Policy：決策自由與 domain feasibility 分開

### 5.1 最小 conceptual contract

`DecisionRequest` 的意義是：run / decision identity、decision kind、simulation time、world revision、當下可見 observation、候選及其約束、觸發原因。`DecisionProposal` 回傳選項、policy identity/version/config、可選的 explanation 與 policy RNG reference。domain 獨立 revalidate，再產生 accepted / rejected / waiting evidence。這不是已定案的 JSON / Python API。

- observation 含已到達 orders、可見 inventory / allocations、stack depths、resource 狀態、已知 model constants；不含 future arrivals、未來 service draws 或 scheduler queue。
- phase I 假設全域庫存可見；若未來研究部分可觀測性，需明確改 model，而不是偷偷藏欄位。
- policy explanation 不是 validator reason；policy score 不是可行性證明。
- 候選排序固定，平手以 stable ID；避免 hash iteration order 變成 policy。
- v0 保存所有候選與排除理由，因小 scenario 可負擔。日後候選太多才改摘要／外部 evidence reference，且要明講失去哪些 audit 能力。

| Decision kind | domain 提供 / 驗證 | 最小 baseline；何時擴充 |
| --- | --- | --- |
| Bin selection | 足量、未被不相容 allocation 占用的 bins；depth / location 可見；另標 retrieval feasibility 是 proved / unknown / blocked | R1 stable-ID 與 shallowest-first 兩個 deterministic 選項；完整 retrieval path 的成功不由「eligible」保證 |
| Blocker destination | 非 source、非目前正在挖取 target 的 stack；可放且有容量、claims 相容 | nearest legal（Manhattan），tie by stack ID；逐個 blocker 重新決策 |
| Return placement | 可接受 target 的 stacks，包括自身保留的 source 空間 | nearest legal；在 service 後依當下 state 選，不把原 stack 寫死 |
| Restore | 明確的 displaced-bin 記錄，當下可取／可放條件 | R1 `never_restore`，記錄未 restore 是 policy；後續才加入立即或延後 restore |

**Immediate legality 不等於 whole-plan feasibility。**均質 stack、單 robot、單 active retrieval 的 R1，可用 target 外其他 stacks 的 unreserved spare capacity 是否至少為 blocker 數作為足夠空間檢查；它只對這組限制成立。若加入 eligibility、其他 concurrent jobs、restore deadline，就不能沿用為一般可行性證明。即使通過檢查，每一步仍驗證；若不通過可回報此模型下的容量不足。SKU eligible bins 應保留各自的這個檢查結果，選擇集合與排除原因都要可查。R1 的 selectable bin 集合排除已證明 blocked 的 bins；若為空便記 infeasible。後續模型若只能判為 unknown，是否允許探索必須成為顯式設定，不能把 unknown 偽裝成 proved。

### 5.2 候選策略的取捨

| 方案 | 能力 / 代價 | 建議 |
| --- | --- | --- |
| Online，一次一個 decision | 反映當前 state、易解釋；可能局部貪婪、累積差的擺放 | R1 主線 |
| 一次提交整段 batch plan | 可看跨 move trade-off；需要 declared planning horizon，可能過期 | 後續 adapter；不是第一個 slice |
| 全 plan dry validation | 可在 copied state 找出中途非法步；不能保證未來 resource/workload 不變 | 靜態 batch 可用；仍每一步 revalidate |
| 只逐步 validation | 成本低、能處理動態環境；partial plan 執行後可能無路可走 | R1 適用；保存已執行 prefix，禁止偷偷 rollback |
| Deterministic heuristic | 可重現、容易定位語意問題；不代表有效最優 | 首先使用 |
| Stochastic / external solver | 能研究 search quality / time budget；須獨立 RNG、timeout、版本與 license | 先有比較證據流程才接 |

batch planner 只能看到宣告過的資訊；用完整 future target sequence 的 solver 必須標為 offline oracle baseline，不可與 online policy 當成同資訊條件。partial plan 記 plan ID、起始 revision、已接受 prefix 和首個失敗；可重新規劃但不能抹除代價。v0 stale retry 僅在新 revision 觸發；重複 invalid proposal 直接 policy_error，避免無限零時間循環。未來若要 fallback，記原 policy、原因、實際執行 fallback 與次數，將 composite policy 視為不同 treatment。

## 6. DES 與物理 fidelity：候選比較，不在本次定案

### 6.1 Clock / scheduler 選項

| 選項 | 從第一 slice 的價值 | 成本 / 風險 | 建議 |
| --- | --- | --- | --- |
| salabim | 對 arrivals、操作延遲、資源等待提供 process / resource / monitoring 機制；符合偏好 | 若讓 Component / Resource 隱藏 domain truth，會重複持有狀態；framework 預設順序與 RNG 需驗證 | **首選候選**；owner Go 後以 R1 契約驗收；此時不承諾版本／模式 |
| 最小自製 event queue | 一 robot 時足夠透明；少依賴；可直接定義 tie-break | 容易逐漸自建 scheduler、timeout、resource queue、監控框架 | 可行替代；若 salabim 無法簡潔保持權責再選，不同時維護兩個 engine |
| SimPy | 同樣可用 process DES；官方說明清楚揭示同時事件仍循序處理 | 仍有 domain 與 scheduler 的整合工作；目前沒有推翻 salabim 偏好的證據 | 備選，無需先做三套 benchmark |
| 固定 tick loop / UI animation loop | 容易呈現逐格動畫 | tick resolution 影響 timing、浪費 idle ticks；之後換 DES 要重寫等待與完成語意 | 不建議作 domain clock；UI animation 可獨立使用 |

公開文件可確認 salabim 提供 DES、resources、queues、monitoring，且存在 yield / yieldless 模式；yieldless 有 greenlet 相依。這些是工具能力，不是本專案已達成的能力。[salabim Overview](https://www.salabim.org/manual/Overview.html) salabim resource 有 requester / claimer 與釋放語意，但不會替本專案驗證 bin custody 或 inventory。[salabim Resource](https://www.salabim.org/manual/Resource.html)

建議把 domain resource ledger 當權威，scheduler 的任何 resource token 都是由同一 domain grant/release 驅動的執行鏡像；不得讓 framework 自行授予後又由 domain 獨立做第二次分配。R1 可只用 DES 的 clock / activation，資源仲裁仍在 domain。若將來要使用 framework queue，必須保留 grant → atomic domain start 的單一路徑。這個邊界不要求先建抽象 engine plugin。

換 scheduler 的成本包含：operation wake-up、同時事件順序、stop conditions、clock adapter、回歸 traces；不是零成本。可保留的是 domain invariants、decision meanings、event causality 與 run artifact 語意。不要先做「tick demo，之後自然換成 DES」的假設。

### 6.2 可重現的時間順序

建議以 manifest 宣告的整數 simulation time unit（R1 可用 synthetic milliseconds）表示，duration 由固定規則量化、所有 physical durations 至少 1 unit；它不是硬體校準值。固定每個 timestamp 的順序：

1. 已排程 operation completions，按建立時的 stable operation sequence。
2. 外生 arrivals，按凍結 workload 的 sequence。
3. horizon stop（若 t = H）：保存狀態，不再開始新 operation。
4. 若未到 horizon，依 stable pending order / decision sequence 重新評估可開始的工作。

t = H 的 completions 計入 horizon 內 fulfillment；t = H 的 arrivals 不納入 `[0,H)` arrival cohort，並記為 out-of-window。新操作 duration > 0，不會在相同 timestamp 反覆產生 completion。event `seq` 記錄最終總順序，`revision` 記 domain mutation 次序，兩者不必相等。

這是 **本提案選擇**，不是聲稱 salabim 的預設恰好如此。adapter 必須明確實現／驗收，否則需修訂並 version timing convention。SimPy 官方文件也說明「同時」events 仍依順序處理，不能把 timestamp 相同當作原子並行。[SimPy Time and Scheduling](https://simpy.readthedocs.io/en/latest/topical_guides/time_and_scheduling.html)

### 6.3 Travel abstraction 的承諾與損失

R1 使用 stack / port 座標，固定 empty / loaded travel cost，示例 `Manhattan distance × declared cost + fixed handling durations`。robot 從已記錄起點到終點、每段有時間區間；一 robot 不存在 inter-robot collision。這保留政策的相對搬運距離與忙碌時間，捨棄 acceleration、轉彎、lift depth 物理成本、traffic 和路徑容量。

可見畫面只能顯示抽象 transport segment；不能稱它是 collision-free route。若幾何允許任意方向畫線，需在 inspector 標示「抽象搬運，未模擬路徑占用」。未來選擇：

- **資源研究：**多 robots、多 ports，但以全域 transit mutex 保守序列化；比較其等待而非真實交通吞吐。
- **交通研究：**明訂 route、vertex / edge reservations、head-on exclusion、wait/deadlock outcome，再加入 segment evidence。需要新 model version 與獨立驗收，不能直接與無交通模型合併平均。

保留 operation endpoint / duration / resource references 即可；不現在建立可插拔 motion engine、space-time graph 或 optimizer registry。

## 7. Run、Experiment 與證據契約

### 7.1 最小 run artifact

推薦先以一個可攜資料夾保存 manifest、initial state、按序 records、summary；JSON / JSONL 是便於人工 review 的候選，不是現在凍結的 schema。小案例在重要邊界保存完整 snapshot，後續再考慮壓縮或索引。沒有 database / cloud storage requirement。

| 概念 | 現在需同意的資訊 | 實際 schema 留待實作／UI review |
| --- | --- | --- |
| Run manifest | schema/model/timing convention version、run ID、scenario ID + config digest、原始 config、fidelity flags、policy IDs/config/versions、workload artifact + digest、initial-state digest、seed namespaces、停止規則、source commit、dependency versions、time units | 檔名、JSON key、hash canonicalization 的精確格式；不能只存 seed 而不存輸入 |
| Exogenous records | arrival ID/time、order demand、service draw 以 stable request/service identity 關聯 | workload file layout、generator UI；R1 可直接列固定值，不需要先做 generator framework |
| Decision evidence | ID/kind、time/revision、觸發原因、observation reference、feasible candidates / exclusions、proposal、validation result、policy identity | panel 排列、摘要文字、候選資料的 paged representation |
| Event/effect | run ID、seq、t、kind、cause / decision / operation / entity IDs、pre/post revision、typed state effect 或 boundary snapshot reference | event enum 拼法與壓縮方式；禁止只存敘述文字來重建狀態 |
| Operation timing | planned endpoints、start/due/actual completion、purpose、resource claims、結果 | renderer interpolation / camera / motion curve |
| Outcome | run outcome、stop reason/time、最後可信 seq、pending work、fulfilled/infeasible/censored/not-evaluated counts、artifact integrity | UI 色彩、錯誤提示與列表 |
| Metric record | definition/version、value + unit、denominator、observation window、scope/entity IDs、相關 event / order / decision refs | charts、聚合與 drill-down 呈現 |

已完成的 run artifact 不因 UI 改 policy 而改寫；新 config 產生新 run ID，並可帶 parent/source run reference。run identity 不是 config hash：相同 config 的重複執行仍是不同 run，但可有相同 normalized evidence digest。wall-clock 開始時間／執行耗時不得進入 deterministic state digest。

`event_schema_version` 與 `model_version` 分開：前者是資料讀法，後者是物理／業務假設。v0 不做通用 migration framework；reader 明確拒絕不支援的版本，保留原 artifact 與相容 reader version。

### 7.2 共同比較條件與 randomness

1. 同一 scenario initial state、外生 workload 檔、service-time draws、horizon/stop rule、model/timing version 構成 paired comparison 的共同條件；policy config 是 treatment。
2. 先固定 arrivals / demands / service draws，再執行各 policy。service draws 以 stable order/service identity 查取，不能用「第幾次呼叫 RNG」配對。R1 每單恰一 service，identity 足夠；若未來允許 splitting/retry，要定義 draw mapping，不可沿用錯誤配對。
3. 分開 workload RNG 與 policy RNG；namespace、seed、generator/version 與 realized workload 一起保存。policy 多抽一次 search randomness 不得改下一筆 arrival。
4. 線上 policy 看不到 future workload，即使 recorder 有完整檔案；benchmark runner / recorder 的可見性不等於 observation 的可見性。
5. 後續採多 workload realizations，每一 realization 內各 treatment 配對，報 per-pair 差值、樣本數、分散與不確定性；policy 本身隨機時另列 policy replicates，不當成獨立 workload samples。
6. 重複同一 deterministic fixture 僅驗證重現性；不是 statistical replication。相同 seed 也不保證相同 realized input。

run 間記憶體與 RNG 必須隔離。初期 sequential batch 足夠；有測量顯示 runtime 成瓶頸後才考慮 process parallelism，aggregate 順序按 run ID 而非完成先後。現在不建立 worker queue / distributed execution。

### 7.3 Outcome 與 metrics 的精確分母

R1 有限 workload，不宣稱 steady-state 或 long-run 優勢。無補貨時 inventory 會耗盡；長期比較之前需明訂補貨、循環需求或其他 inventory boundary，再做 warm-up / measurement window 設計。

| 指標 | 提議定義 | 注意事項 |
| --- | --- | --- |
| Fulfillment throughput | `[0,H]` service completions 的 fulfilled order 數 / H；H > 0 | 比較必須共同 H；短 fixture 的 completed orders / makespan 另列，不能混為同一 throughput |
| Cycle time | service-complete time − arrival time | 報 completed-only 分布及完成數；同時列 censored / infeasible 比例，避免只看倖存者 |
| Journey / run makespan | journey return/selected restore 結束；run 最後業務結束，各自明確命名 | fulfillment 可早於 return；有待歸位不能說 run 成功 |
| Blocker / restore moves | purpose 相符且成功完成的 stack-to-stack transfer 次數 | lift + travel + lower 算一次；失敗或途中中止另報，不把 target return 算 blocker |
| Infeasible rate | infeasible orders / in-window arrived orders | 同列 fulfilled、pending/censored、not-evaluated；fail-fast 後剩餘單不當 infeasible |
| Resource utilization | 各 robot/port 明確 busy intervals 與觀察窗交集長度 / resource available time | port occupancy 與 service utilization 分開；reservation / dispatcher serialization 不自動算 physical busy |
| Travel / handling / service / waiting | operation durations、order 等待區間與原因分開加總 | 不把重疊的 order wait 與 robot idle 加成一個系統時間 |
| State quality | 在指定 snapshot 計 target depth、需求權重下 accessible inventory 等 | demand weights 來源與觀察窗要宣告；使用未來需求做事後分析不可回流給線上 policy |

cohort reconciliation：`arrived_in_window = fulfilled + infeasible + censored/pending + not_evaluated_after_stop`，每單僅一個 service outcome bucket；另外記 `return_pending`，fulfilled 與 return_pending 可同時為真但不再計第二個 order。engine/model errors 的 partial cohort 標無效，單列失敗 run 數；不能將失敗 run 悄悄從報告移除或把 throughput 設 0 混平均。

後續 experiment 才加入因子交互作用：例如 bin selection × blocker placement × return placement，固定其他模型條件，不先挑一個「最佳 policy」再宣稱全域最佳。restore policy 是另一個有成本的 treatment。完整 factorial 的必要性取決於問題與 budget，不是第一版必備 framework。

## 8. Replay / Inspection：重讀同一個 run

### 8.1 Trace 策略與取捨

| 候選 | 優點 | 代價 / 適用判斷 |
| --- | --- | --- |
| 重新以 seed 執行作 replay | 儲存少 | 版本、RNG 消費、policy timing 改變會播出另一 run；不採用 |
| 每個 event 完整 snapshot | 最容易重建和前後對照 | O(events × state size)；小型 R1 可接受，不能先宣稱能跑大規模 |
| 初始 snapshot + typed effects + boundary snapshots | 可追因果，大小較合理，支援 seek | 需驗證 reducer 與 revisions；**推薦語意**，R1 可多存 snapshots 簡化 |
| 純 effects、無 snapshots | 記錄較少 | seek 需從頭 fold，壞一段影響後續；目前沒有節省到此程度的需求 |

推薦 R1 在每個 decision、operation start/completion、terminal boundary 保存可檢視的 state；可讓 decision 引用最近相同 revision snapshot，避免無意義重複。所有影響 state 的 transition 都有 typed effect 或完整 post-state，不能有只有 prose 的隱藏 mutation。UI Review 決定是否需要更細時間游標；snapshot cadence 與檔案壓縮可之後調整，不改因果語意。

原始 event log 是 audit evidence，不要求 live simulator 透過 replay reducer 自己驅動；domain transition 與 reader fold 要用同一批 acceptance fixtures 驗證相同 state digest，防止兩份語意漂移。暫不提供從 snapshot 恢復運行、branching simulation 或 time-travel editing。

### 8.2 State-at-time 與動畫

`state_at(t, seq)` 為已提交 effects 的前綴；同一 timestamp 若不指定 seq，取該 timestamp 最後提交的 state。step 控制以 event seq 前進，不只是 t；decision 的 before/after 以 revision/snapshot 精確定位。拒絕的 decision 兩側可為相同 state。

在 travel interval 內，renderer 根據 recorded start/due times 與 endpoints 插值，顯示 robot `traveling`；bin custody 仍是 robot。lift interval bin 在 source 且 locked，畫面可顯示作業進度，不能說已取走。actual completion 與 planned due 不一致時，以紀錄為準；缺 completion 的 partial trace 不得自動把動畫播到成功。

seek 由最近 snapshot fold 至目標 seq；每個 record 帶 run ID、seq continuity 與 revision / digest checks。遇缺頁、重複 seq、未知版本、state hash 不符時停止在最後可信 state，標 artifact error；不要顯示似乎完整的結果。

### 8.3 Completed trace vs live stream

**推薦 P1：**UI 發起 run → 等待 completed 或 terminal partial artifact → 載入 replay。play/pause/step/reset 是播放控制；reset 回原 artifact 開頭，不重抽 workload、不重新計算 policy。另設「Run」才產生新 run。這保留「policy 選擇 → 真實執行 → inspection」而不承擔 live simulation 控制。

live stream 會增加背壓、斷線重接、snapshot catch-up、partial ordering、取消／pause simulation 的語意；目前沒有使用者必須即時干預的需求。若日後需要，用同一 `run_id + seq` 追加 evidence，先保存再分送；viewer 的網路速度不能影響 simulation clock。這是演進方向，不是現在要建的 streaming API。

```mermaid
sequenceDiagram
    participant U as User / UI
    participant R as Run driver
    participant D as Domain
    participant P as Policy
    participant A as Artifact
    participant V as Replay
    U->>R: synthetic preset + policy config
    R->>A: manifest + initial state
    R->>D: arrival / due completion
    D->>P: observation + candidates + revision
    P-->>D: proposal
    D->>D: validate / reserve / commit
    D->>A: decision + effects + boundary state
    D-->>R: next timed operation / outcome
    R->>A: terminal outcome + summary
    A-->>U: run identity + artifact
    U->>V: choose run / decision / seq
    A->>V: recorded evidence only
    V-->>U: state + reasons + timeline
```

## 9. 哪些契約可以先固定，哪些要等 UI Review

「固定」在此表示 **本輪可請 owner 採納的 semantic baseline**；所有內容目前仍為 Proposed，不是已發布 API。

| 分類 | 可先形成 baseline | 仍需等待／原因 |
| --- | --- | --- |
| 身分與關係 | bin ≠ SKU；scenario ≠ experiment ≠ run；entity IDs 穩定；order → decision → operation → event 可追溯 | ID 格式、URI、路由與 API endpoint |
| State authority | domain 單一 writer；custody exactly-one；allocation / reservation / occupancy 分離；policy 唯讀 | memory layout、classes、modules、serialization shape |
| 時間與 outcome | simulation time ≠ wall time ≠ playback time；同時事件可排序；order fulfillment ≠ journey / run completion | timing convention 的推薦需 owner 確認；UI 不得為動畫便利改業務時機 |
| Evidence | manifest + frozen workload + decision alternatives + typed effects / snapshots + typed terminal reason | snapshot cadence、compression、傳輸分頁、run file container |
| UI handshake | 選一個 run 與一個 moment/decision；state-at-time、failure inspection、metric-to-event reference | 三模式導航、floating layout、3D/2.5D、camera、timeline 聚合、inspector 欄位優先序 |
| Policy boundary | observation / proposal / validation 分開，version + config + RNG 可查 | stochastic solver API、batch adapter protocol、plugin discovery 均不預建 |
| Experiment | 可比性條件、common exogenous inputs、outcome denominators | 比較頁圖表、參數表單、batch sizes、存取／分享 workflow |
| Tech | Python 偏好、renderer 不持 domain truth、offline artifact 足夠第一版 | DES 最終選擇、frontend framework、HTTP layer、renderer、格式與套件 pin |

**第一次 UI Review 只需確認四件事：**能否從 preset 與 policy 開始真實 run；能否分辨 run 與 experiment；能否點到同時刻某個 decision 的前後 state；能否看到沒有完成的失敗 run 及原因。若 UI 希望顯示新資訊，先判斷是否現有 evidence 可推導；只有缺少重要語意才修 domain。不得為右側 panel 直接另建一份「UI truth」。

前端候選：原生 TypeScript + SVG 最適合目前小型可選取 stack / bin 的 viewer；React + SVG 在 setup / compare 的狀態互動增加時再考慮；Canvas / WebGL / 3D 在實際 rendering density 或 UI Review 顯示必要時再選。這是成本判斷，未做 renderer benchmark。Python built-in animation 可快速看時間模型，但作為 lab setup/compare/replay 的核心會增加呈現耦合，故不是本提案的主 viewer。P1 可用極小 localhost request/response bridge 呼叫同一 headless runner；不現在指定 WebSocket、FastAPI 或 REST schema，也不引入 auth、database、deployment。

## 10. 兩個相接的 Vertical Slices 與驗收設計

### 10.1 R1：第一個可執行 research slice

**可展示行為：**選一個原創 synthetic preset 與 bin-selection policy，執行一個有限 run，輸出 manifest、合法 transitions、decision reasons、完整或失敗 outcome，以及可重建 state 的 artifact。它是有明確結束條件的小型研究 checkpoint，不是完成版 Lab，也還沒有交付 frontend。

**硬範圍：**一 grid，三個 stacks（capacity 3），一 robot，一 port；少量固定 arrivals；每單一 SKU 一件；單一 active journey；fixed positive durations；兩種 bin-selection heuristics；blocker / return 各一 baseline；`never_restore`。不做 replenishment、拆單、multi-bin pick、robot competition、batch solver、statistics dashboard。

原創核心 fixture 的 stacks 皆以 bottom → top 表示：A=`[T, X, Y]`，B=`[]`，C=`[]`；T 有所需 SKU 一件，其餘 bin 為非目標 SKU；robot 初始在 A，port 為另一已宣告座標。取 T 前必須先移 Y 再移 X；例如都合法搬至 B，T 才能 lift。service 完成後 T 清空仍存在，依 return policy 放回一個合法 stack，X/Y 因 `never_restore` 保持 relocation 後的位置。return 不能被當成「刪掉 bin」。這只是本專案原創例子，不是外部或歷史場景。

**手動 demo（未執行）：**選 fixture → 執行 → 讀 decision / operation chronology → 在 target lift 前確認 blockers 已移走 → 在 service completion 比對 quantity → 在 return completion 確認所有 bins custody → 用保存的 artifact 重建各 decision state。再選 no-destination fixture，應得到 terminal reason 與 failing state，而非成功摘要。

**必要 automated acceptance（待實作）：**下表 C1–C6；每 transition 的 custody/capacity/inventory invariants；reject 不改 state；重複 completion 拒絕；同一 config/frozen inputs 的 normalized trace digest 相同；replay state digest 與 live boundary state 相同；horizon 發生於 lift/travel/service 途中時不虛構 completion；破損 artifact 被辨識。這些測試針對行為與反例，不為抽象介面做鏡像測試。

### 10.2 P1：緊接的第一個可用 product slice

**可展示行為：**開啟 synthetic demo → 切換 R1 支援的 policy → 按 Run 執行真實 runner → 顯示 outcome / 少量結果 → 在同一 run 的場景與 timeline 檢視一個 decision。可再執行另一 policy，看兩個帶明確 run identity 的結果卡；尚不宣稱完整 experiment comparison。

最小畫面是一個 preset / policy 區、2D 或簡單 2.5D stack 與 robot 場景、decision inspector，以及 play/pause、step、reset。這些控制只作用於 recorded replay；不要為此新增 live pause protocol。場景上 robot movement 的 endpoints / duration 來自 R1 records。

**驗收：**UI 執行和 headless 同 config 產生相同 normalized state evidence；點 decision 可讀候選、被選項、validator reason、前後 custody；同 t 多事件可逐一 step；no-destination run 可被選取與 replay；reset 不改 run ID / workload；切換 policy 後舊 run 不被覆寫；實際執行畫面與重現步驟在 implementation PR 才附。mockup 無論多精緻都不算通過。

**明確非目標：**N-robot simultaneous traffic、layout editor、完整三模式導航、3D engine、batch dashboard、live streaming、authentication、deployment。第一次 UI Review 若證明某一項為必要，先修訂範圍而不默默擴張。

### 10.3 六個必要 counterexamples 的具體預期

下列是設計的 acceptance cases，**目前沒有 executable fixtures / tests，沒有 pass claim**。

| ID / 原 brief 需求 | 原創最小 setup | 預期 evidence / 禁止行為 | 所屬 |
| --- | --- | --- | --- |
| C1. Target at top | A=`[T]`，B/C 空 | blocker move count=0；完整 retrieve/service/return；inventory 守恆 | R1，P1 可展示 |
| C2. Two blockers | A=`[T,X,Y]`，B/C 空 | 先 Y 後 X；至少 2 blocker transfers；T 不可早取；所有 accepted moves 有 pre/post state | R1 主 demo |
| C3. Nearly full | capacity 3；A=`[T,X,Y]`，B=`[U,V]`，C=`[W,Z]` | 恰兩個空位，可各放一 blocker；任何超容量 proposal 都拒絕；若改為只一空位，明確容量不足 | R1 |
| C4. Same SKU in two bins | A=`[T,X,Y]`，B=`[Q]`，C 空；T/Q 同 SKU、各足量，stable ID 設 T 排先 | stable-ID 與 shallowest-first 可分別選 T / Q；記 alternatives、depth、allocations；不預宣稱哪個全局較好 | R1 policy switch；P1 inspect |
| C5. No destination | A=`[T,X,Y]`，B/C 均滿且無進行中 release | 無合法 blocker destination；不能 lift Y 至 robot 當永久 buffer；run infeasible + failing state；不 silent fallback | R1；P1 必須能看失敗 |
| C6. Competing destination | 某 stack 僅剩一格；兩個不同 owner 的 destination-capacity intents 在同 revision 提議占該格 | 第一次 reserve 後第二個必須 stale / waiting / conflict；不得同時授予；first lower 只消耗自身 claim | R1 的 validator-level adversarial case；**不是**已實作 N-robot 系統 |

C6 不需為了測試就加入多 robot scheduler：直接對 domain 的 destination-capacity grant 邊界提出兩個不同 owner 的相衝突 intents，驗證序列化再驗證與原子 claim；隔離其他前置條件，不能讓「同一 robot 已忙」成為測試通過的理由。後續 N-robot phase 才需實際 concurrent operations integration test。另需驗證：return alternate destination 的 claim swap 沒有洩漏；port service 完成後 port 仍占用；不合法的 non-top restore 被拒；policy 看不到 future workload。

## 11. Roadmap、依賴與 evidence gates

以下為相依交付概要，不是已建立 Issues，也不代表 implementation Go。

| 階段 | 使用者可見 demonstration / capability | Acceptance 與依賴 | Non-goals / 主要風險 |
| --- | --- | --- | --- |
| D0 本次 | 可 review 的完整架構、案例、決策與 Issue draft | owner / ChatGPT review 同一 PR；記 accepted / revised / held decisions | 無執行證據；不可把提案 merge/Go 自動等同所有後續 scope 核准 |
| R1 research slice | 單次 top-access run 與可讀 evidence | D0 明確 Go；C1–C6 與 invariants；deterministic replay equality | 無 frontend 完成宣稱；風險是太多 policy / scheduler 抽象，硬限 §10.1 |
| P1 product slice | 真實 Run、可見搬運、policy 選擇、failure / decision inspection | 直接依 R1；UI Review 決定最小 presentation；§10.2 驗收 | 無 N-robot、streaming、完整 lab；風險是把動畫當 truth；P1 完成才稱第一個可用里程碑 |
| E1 inventory-policy experiments | 同 inputs 的少量 policy combinations、結果比較、異常 run click-through | R1+P1；先固定 metric definitions / stop rule；加入 return / restore alternatives，驗證每個合法性；多 inputs 配對、分母與 dispersion | 不先做 solver/ML；風險為 depletion / censoring / 資訊條件偏差；long-run 前先定 inventory boundary |
| R2 resource scheduling | 少量 robots / ports 的 assignment 與等待可檢視 | E1 有具體問題；新增 contention / release / stalled scenarios，宣告 transit abstraction | 非真實 traffic prediction；風險為 claim ownership 與排程影響政策排序 |
| T3 traffic fidelity（候選） | conflict / waiting / route 可重播 | 確有研究需求；vertex、opposite-edge、deadlock、timeout evidence；新 model version | 不預建 full MAPF；跨 fidelity 的輸出不混比 |
| X4 optimizer / prediction / agents（候選） | 在明訂 observation/action/budget 下比較外部決策 | 先有可信 E1 與 adapter 合約；license/provenance、no future leakage、proposal revalidation | 不承諾聯合最優或商用預測；只有問題需要才啟動 |

每階段只以對應 evidence 判斷完成。R1 證明的是抽象模型內合法性與重現性；P1 證明可檢視的 end-to-end；E1 才開始支持政策差異的有限推論。任何階段都不自動證明商業設備 fidelity 或真實場域 throughput。

## 12. 第一個 Implementation Issue 完整草稿（僅文件，未建立）

### Title

`[R1] Deterministic top-access retrieval → service → return with inspectable run evidence`

### Problem / outcome

目前只有研究 brief，尚無可執行模型可以確認 blockers、custody、allocation、port service、歸位與失敗語意一致。需要一個最小 research slice，讓 reviewer 從固定 synthetic input 追到合法 transitions、明確 outcome 與可重建的原 run，作為緊接 P1 viewer 的基礎。本 Issue 完成不等於 frontend 或完整 Decision Lab 完成。

### Prerequisites / authorization

owner 明確接受 §2 的 R1→P1 順序與 §14 的第一輪 scope / timing 決策；選定一個 DES 候選及最小 artifact 表示。在獲 Go 後才建立這個 Issue 與獨立 implementation PR。本草稿不構成執行授權。

### In scope

- §10.1 的一 grid / 一 robot / 一 port / 三 stacks；FIFO 單 active journey；固定 finite arrivals、單 SKU 一件、單 bin fulfillment。
- 唯一 domain writer；top/capacity/custody/inventory constraints；allocation 與 reservation 的原子 grant/release。
- empty travel、lift、loaded travel、lower、port handoff、service、return；fixed positive durations 與 deterministic 同時事件順序。
- stable-ID / shallowest-first bin selection；nearest-legal blocker / return；never_restore；policy read-only observation 與 validator。
- 原創 synthetic C1–C6；正常、拒絕、infeasible、horizon / error outcomes；retained failing state。
- manifest、凍結 inputs、decision / operation evidence、boundary snapshots、summary；headless 執行及 read-only replay state reconstruction。

### Out of scope

UI / rendering（由直接相依 P1 交付）、N-robot scheduling、collision avoidance、3D、replenishment、拆單、general batching、external solver、stochastic optimizer、通用 plugin framework、database、cloud、live stream、完整 experiment statistics。不要為 phase II 留空的抽象層。

### Deliverables

1. 可重現的 headless entry point 與明確環境／操作說明；實作時提供實際命令，現在不捏造不存在的 CLI。
2. 窄範圍 domain、scheduler integration、baseline policy 和 recorder；只實作一套 engine。
3. 原創 fixture 與具意義的行為測試；合法與失敗 run 的 sample artifacts，清楚標示 synthetic。
4. 接給 P1 的資料意義說明與 example artifact；無需先公開永久 API。
5. implementation PR evidence：實際執行命令、runtime/dependency versions、commit、測試結果、selected trace、未驗證限制。

### Acceptance checklist（待實作）

- [ ] C1 無 blocker move；C2 先移兩個 top blockers 才可取 T；C3 尊重有限 spare capacity。
- [ ] C4 可辨識兩個同 SKU 實體 bins，policy 選擇與 allocation 可查；candidate enumeration 不洩漏 future arrivals。
- [ ] C5 保存明確 infeasible reason / state；C6 不授予衝突的最後一格 capacity。
- [ ] 每次提交都滿足 §4.4；return claim swap、port release、invalid action、duplicate completion 有反例驗證。
- [ ] order fulfilled、return complete、run completed 分開；queue drained 但未完成時不得成功。
- [ ] 同 frozen inputs / config / pinned runtime 的 deterministic repeats，去除 run ID / wall metadata 後 evidence digest 相同。
- [ ] replay reconstruction 在所有記錄邊界與 live state digest 相同；缺失／亂序／未知版本 artifact 明確拒絕。
- [ ] horizon 在 active operation 中時保留 pre-completion custody、partial operation、pending orders 和 typed outcome。
- [ ] 手動依 §10.1 重現 successful 與 no-destination run；所有數字能由 artifact 算回。
- [ ] 沒有外部／歷史機密材料；sample inputs 為本專案原創 synthetic，引用／套件來源可查。

### Tests / evidence plan

以 transition invariants 和六個 counterexamples 為主；增加同時 timestamp 的 completion / arrival / horizon 排序與保留容量生命週期回歸。用一個完整 successful trace 和一個 failing trace 做 reviewer walkthrough。這是功能正確性與可重現性 evidence，不是效能 benchmark，不為此建立大型測試平台。

### Risks / mitigation

- **語意超量：**固定一 SKU 一件、單 active journey，不順便實作多 bins / batching。
- **DES 與 domain 重複 ownership：**只允許 domain grant；不讓 framework resource 變成第二個 authority。
- **記錄失真：**每個改 state 的 transition 必須有可重建 effect / state，並對比 boundary digests。
- **歸位無空間：**採 §4.2 的 return-capacity guarantee，記入 model assumptions；不能無記錄地新增 buffer。
- **headless 無限擴張：**此 Issue 之後直接交付 P1，不先建立 batch runner、solver registry 或更多 fidelity。

### Reviewer decisions / done boundary

確認 R1 假設、時間／completion 語意、infeasible fail-fast、no fallback、DES 候選與最小 evidence format。若不同意，修訂文件而非在 implementation 中自行改研究對象。完成時請 reviewer 檢查 claim ↔ evidence 對照，owner 決定後續 scope；本 Issue 不授權 merge。

### Later Issue outline（僅相依概要）

`R1 → P1 recorded-run viewer → E1 policy comparison / return & restore alternatives → resource scheduling → optional traffic / external optimizers`。後段的 full Issue specifications 等前段 evidence 與 owner 決策，不先建立。

## 13. Traceability、學習成果與驗證限度

| 輸入要求 / 問題 | 提案位置 | 可驗證的最早階段 / 尚不能推論 |
| --- | --- | --- |
| 舊版 visual-first 與新版 research-first 衝突 | §2、§10–12 | owner 決策；P1 才有真實 frontend，N-robot 延後須明確接受 |
| Domain / custody / inventory / legal transitions | §3–4、C1–C6 | R1 可以驗模型一致性；不能驗工業設備真實性 |
| Bin selection / blockers / return / restore 邊界 | §5 | R1 驗前三者 baseline 與 never_restore；E1 才比較 restore strategies |
| DES / resource / failure 語意 | §4、§6 | R1 驗 timing / stop；R2 才驗實際多資源並行 |
| 同 inputs 的 experiment integrity | §7 | R1 驗重現性；E1 才估差值、不確定性與 interactions |
| Replay 是同一 run，含 alternatives / failed state | §8、§10 | R1 驗重建；P1 驗點選、播放與理解 |
| UI handshake / stable vs deferred contracts | §9 | 首次 UI Review；不能用概念圖宣稱 usability 已驗證 |
| 小型交付、無 framework / implementation | §10–12 | 本次 docs-only diff；所有 runtime acceptance 仍未執行 |

可學到的第一階段內容是 DES clock 與業務完成之別、state ownership、top-access 操作守恆、decision proposal 與 validation、可重現 artifact。UI 投影與實驗檢視在 P1 可驗；policy interaction、uncertainty、long-run state quality 與 resource scheduling 必須等待後續，不以單一玩具案例代替研究結論。

## 14. Owner / ChatGPT Decision Register

**目前全部未核准。**owner 回覆可引用 ID，紀錄 Accept / Revise / Hold 及適用版本；未回覆不能推定接受。ChatGPT review 是建議，owner 保留 Go / Merge。

| ID | 待決策 | 本提案建議 / 為什麼重要 |
| --- | --- | --- |
| D1 | v0 主軸與里程碑順序 | 接受 top-access inventory policy 研究與 R1→P1；P1 為第一個可用里程碑，明確延後 N-robot；解決兩 brief 衝突 |
| D2 | 第一 slice 範圍 | 一 robot/port、三 stacks、FIFO 一 active journey、單 SKU 一件；足夠走完 custody / inventory / return，保持小 |
| D3 | 時間與 transition semantics | start reserves、completion transfers；同時事件順序採 §6.2；不做 active cancel；影響所有 replay / metrics |
| D4 | Feasibility / failure | immediate candidate vs whole-plan 分開；no silent fallback；infeasible fail-fast；保留 return capacity；影響比較對象與停止分母 |
| D5 | Restore 與庫存邊界 | R1 never_restore；空 bin 保留；有限 inputs、無補貨，不做 long-run claim；E1 才選 restore / replenishment 設計 |
| D6 | DES 選擇 | salabim 首選候選，自製 queue / SimPy 為備選；Go 後選一套並驗 timing，不先做 engine framework |
| D7 | Evidence / replay 粒度 | completed/terminal trace；decision + operation boundary snapshots；typed effects；不做 replay 時重跑、live stream 或 resume |
| D8 | UI Review handshake | 同意 §9 的 semantic baseline；首次 review 確認 run→decision→state workflow；layout、3D、framework、精確 schema 待定 |
| D9 | 批次比較與後續 scope | 先 sequential / common frozen inputs；E1 才加 paired replicates、return / restore treatment；N-robot / traffic 需另有研究理由 |

若接受 D1–D8，下一步仍是 owner 明確 Go 才建立 R1 implementation Issue / PR；不是本輪直接開始。merge 也必須由 owner 授權。D9 的候選 roadmap 不代表所有階段獲准。

## 15. Clean-room、來源與本次檢查

本提案只使用本 repository 的上述文件、以下公開官方資料，以及本次原創抽象模型與 synthetic 例子。未讀取、摘錄、移植或上傳 former-employer code、歷史 audit、sanitized-but-unapproved reports、機密 schema、圖、數據或未公開效能。workspace 中其他專案／歷史材料不作為設計來源。

### 15.1 公開來源與用途（查閱日：2026-11-07）

| 來源 | 本文使用範圍 | 不能據此宣稱 |
| --- | --- | --- |
| [salabim official Overview](https://www.salabim.org/manual/Overview.html) | §6 的 DES 能力、yield/yieldless 差異與相依背景 | 本專案已選版、完成整合或效能良好 |
| [salabim official Resource](https://www.salabim.org/manual/Resource.html) | §6 的 framework resource lifecycle 對照 | framework 自動滿足本案 domain invariants |
| [salabim official repository](https://github.com/salabim/salabim) | README 聲明 MIT license；本次只參考文件，未複製 code/assets | 所有相依套件或未來 reuse 都已完成授權審核 |
| [SimPy official Time and Scheduling](https://simpy.readthedocs.io/en/latest/topical_guides/time_and_scheduling.html) | §6 的同時事件循序處理與穩定順序背景 | salabim 預設順序等於本提案 timing convention |

本文件沒有複製第三方程式、資料集或圖。未選用 brief 列出的 BRP / pre-marshalling / warehouse simulators 作 implementation source；需要時再按具體研究問題查證。未來依賴採用前記錄 exact version/source/license，保留 required notices；外部 benchmark 或 solver 必須另外查 provenance。MIT 聲明是公開文件觀察，不是所有未來用途的 blanket approval。

### 15.2 Review 方法與觀察

本次使用 `semantic-boundary-review` 檢查語意與權責，具體發現 brief 中 custody、allocation、reservation、fulfillment/run completion 需要分開定義，已落在 §3–4；使用 `engineering-scope-review` 檢查範圍，具體發現純 robot demo 不足以回答新研究問題，完整 headless lab 又會延後視覺體驗，因此推薦 §2 的兩個相接 slices。

這些是文件層級的任務觀察，**不是 runtime / benchmark evidence**。對後續使用這兩個 skills 的改善建議：持續要求「一個具體失敗反例 + 一個最小 consumer」對應每個新增契約，避免 semantic review 擴成 class hierarchy，也避免 scope review 把必需的 P1 無限延後；本輪沒有證據需要修改 skill 本身。

### 15.3 本次 evidence 與未驗證項目

本次檢查限於來源順序、repository / PR 狀態、proposal-only 範圍、文件連結、Mermaid 結構、反例與契約的一致性、diff whitespace 與同一 branch / PR 的提交。沒有執行 simulator、測試、效能比較、視覺 rendering 或 UI usability study；所有 acceptance checkboxes 均刻意保持未勾選。GitHub Mermaid 實際渲染與 UI 理解度仍需 reviewer 檢視。

**Review handoff：**請在 PR #1 review 本文件及 D1–D9；保留兩份 brief 作為輸入歷史，不把其中任何一份改標為 Approved。依 review 更新同一 branch；本次交付到 Draft PR 即止。
