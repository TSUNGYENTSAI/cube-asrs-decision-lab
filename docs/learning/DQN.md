# DQN Learning Note — 從 Behavior Cloning 到 Value-based RL

2026-11-25｜概念複習筆記。所有數值皆為教學示例，並非 ASRS benchmark 結果。DQN 尚未在本專案實作或驗證；本文不是實驗計畫或架構規格。

## 1. 從已知答案到決策價值

既有 Behavior Cloning (BC) 以 Nearest 的動作作為 label，學習
$L_{\mathrm{BC}}=-\log\pi_\theta(a_{\mathrm{teacher}}\mid s)$。
同一個 MLP 若改為輸出九個 Q-values，則可學習每個合法 Relocation
Destination 的預期累積回報，而非模仿 Teacher 的選擇。

| 概念 | 意義 |
| --- | --- |
| Reward $r_t$ | 環境給予的單步回饋，例如負的模擬執行時間 |
| Return $G_t$ | 從當前決策起累積的未來回饋 |
| $Q^\pi(s,a)$ | 在 $s$ 選 $a$，之後遵循 $\pi$ 的期望 Return |
| $V^\pi(s)$ | 在 $s$ 遵循 $\pi$ 的期望 Return |
| Advantage $A^\pi(s,a)$ | $Q^\pi(s,a)-V^\pi(s)$：相對於目前策略好多少 |

$V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)$。
例如 Q-values 為 -30、-20、-40，對應機率 50%、30%、20%，
則 V = -29，Advantage 分別為 -1、+9、-11。

DQN 學習 optimal action-value 的近似 $Q^*(s,a)$，透過合法動作的
argmax 推導策略，而非直接訓練一個輸出機率的 Actor。

## 2. Sequential Decision 與 Discount

現在的 Relocation 會改變 Inventory State，但不會直接決定所有後續行為。
後續依然有其他決策；Q-value 是對這些未來結果的期望，而不是單次
trajectory 的結果。

| | Action A | Action B |
| --- | ---: | ---: |
| 當前任務時間 | 10 | 15 |
| 下一任務時間 | 25 | 8 |
| 總時間 | 35 | 23 |

若 $r=-\Delta t$，則 $G_A=-10-25\gamma$，
$G_B=-15-8\gamma$。$\gamma=0$ 偏好 A，$\gamma=1$ 偏好 B。

- Expectation：處理未來可能存在多種行為與結果。
- Discount：決定遠期 Reward 的相對重要性，不直接解決因果歸屬。
- Credit Assignment：估計先前決策對未來結果的貢獻。

過去的影響應由目前 State（必要時加上 History）描述；Return 從當前
決策開始，不需納入不可改變的過去成本。已知的 Future Requests
可以是 Observation，但不是事後取得的 Return。

對固定有限 100-task episode 的總完成時間目標，$\gamma=1$ 是
自然的候選：每秒成本等重。這不保證學習穩定；若 episode 未完成，
也不能把較少的負時間當成成功，須另定失敗／截斷語意。

## 3. Bellman Equation：DP、Monte Carlo 與 TD

Bellman expectation equation 把長期問題拆成立即回饋與剩餘價值：

$$
V^\pi(s)=\mathbb E_\pi[r+\gamma V^\pi(s')]
$$

| 方法 | Value target | 所需資訊 |
| --- | --- | --- |
| Dynamic Programming | 對所有轉移做 expected backup | 已知轉移與 Reward 模型 |
| Monte Carlo | $G_t$ | 完整實際 episode |
| TD(0) | $r+\gamma V(s')$ | 一步經驗及下一狀態的估計 |

**同一個數值例子：** 固定策略下，80% 進入 S1（Reward=-10、V=-20），
20% 進入 S2（Reward=-30、V=-50）；$\gamma=1$。

DP 直接計算 $0.8(-30)+0.2(-80)=-40$。
TD 不必知道機率，只觀察單次轉移的 target -30 或 -80，再更新：

$$
V(s)\leftarrow V(s)+\alpha[r+\gamma V(s')-V(s)]
$$

若後續 Value 固定、樣本獨立且使用 $\alpha=1/n$，此例即為樣本平均，
會收斂到 -40；固定 learning rate 則可能持續波動。一般 DP 也可能
需要多次迭代，而不是一次就解出完整 Value Function。

### Bootstrapping 為什麼有用？

固定路徑 S0 → S1 → S2 → End，每次 reward=-10，terminal value=0。
初始 V 全部為 0，依路徑順序以 $\alpha=1,\gamma=1$ 執行 TD：

| 更新輪次 | V(S0) | V(S1) | V(S2) | V(End) |
| --- | ---: | ---: | ---: | ---: |
| 初始 | 0 | 0 | 0 | 0 |
| 1 | -10 | -10 | -10 | 0 |
| 2 | -20 | -20 | -10 | 0 |
| 3 | -30 | -20 | -10 | 0 |

實際 Reward 和 terminal 邊界提供學習依據，Value 逐步向前傳播。
這個簡化 tabular 例子不能證明 neural TD 一定收斂。

DP 與 TD 的差異不在於是否使用神經網路或 deterministic simulator。
知道 simulator 如何執行，不代表能有效列舉所有 Inventory States。
直接使用環境的 step 回饋學習 Q 的 DQN 屬 model-free 方法；若額外
利用環境模型進行規劃或預測，則可能是 model-based 方法。

## 4. Q-learning：Behavior Policy 與 Target Policy

假設下一個 State 有以下 Q-values：

| Action | Q | Behavior probability |
| --- | ---: | ---: |
| A | -30 | 10% |
| B | -20 | 80% |
| C | -40 | 10% |

Behavior Policy 負責探索，可能選 C；Target Policy 則是目前 Q
估計下的 greedy policy，選 B（不是保證真正最佳的動作）。

若上一個 transition 的 reward=-10，$\gamma=1$：

- SARSA (on-policy)：使用實際選到的下一個 action C，
  target = -10 - 40 = -50。
- Q-learning (off-policy)：使用目前最高 Q 的 B，
  target = -10 - 20 = -30。

Bellman optimality backup：

$$
Q(s,a)\leftarrow Q(s,a)+\alpha
\left[r+\gamma\max_{a'\in\mathcal A(s')}Q(s',a')-Q(s,a)\right]
$$

注意負時間的 Reward 仍是最大化 Q，而不是最小化 Q。
探索 policy 可以與學習的 target policy 不同，這是舊經驗可重用的基礎。

## 5. DQN = Q-learning + Neural Function Approximation

ASRS 的九個動作可用一個 MLP 同時預測九個 Q-values。相比 Q-table，
共享參數可跨相似 Observation 學習；但更新一個 State 也可能改變
其他 State 的估計。這帶來新的穩定性問題。

### Experience Replay

儲存 $(s,a,r,s',\mathrm{terminal})$，隨機抽取 minibatch。
假設歷史 transition 的 reward=-10；昨天對下一 State 的最高 Q
估計為 -100，今天改為 -80。同一筆資料的 TD target 從 -110
變成 -90（$\gamma=1$）。

舊資料仍有效的前提是環境、Reward 與 State/Observation 語意相容。
它記錄真實 transition，不是舊模型的固定 label。
重用經驗提高 sample efficiency、降低相鄰樣本的相關性，並允許
新 Value 估計向舊 transition 傳播。但缺少 action/state coverage
仍會限制學習，Q 數值更準也不保證 greedy policy 的實際績效更好。

### Target Network：為什麼需要第二個網路？

若 prediction 和 target 同時使用 online weights $\theta$，
即使 target 在單次 backward 中 detach，下一次 optimizer update
仍可能讓 target 移動，造成震盪或不穩定。

DQN 使用同架構、不同參數的兩個 Q-networks：

| | Online network | Target network |
| --- | --- | --- |
| 參數 | $\theta$ | $\theta^-$ |
| 任務 | 預測目前 $Q(s,a)$ | 建立下一 State 的 target |
| 更新 | Gradient descent | 延遲同步／平滑更新 |
| Backprop | 有 | 無 |

對非 terminal transition：

$$
y=r+\gamma\max_{a'\in\mathcal A(s')}Q_{\theta^-}(s',a')
$$

對真正 terminal transition：$y=r$。

$$
L(\theta)=\mathbb E[(Q_\theta(s,a)-y)^2]
$$

實務上也常用 Huber loss。Target 需停止梯度，僅更新 online network。

教學例：online Q=-120，reward=-10，target network 的下一狀態
最高 Q=-100，$\gamma=1$。則 y=-110，平方誤差=100。
此次更新讓 online prediction 朝 -110 移動，而 target weights 固定。

- Hard update：每隔 N 次更新，$\theta^-\leftarrow\theta$。
- Soft update：$\theta^-\leftarrow(1-\tau)\theta^-+\tau\theta$。

同步太快可能失去穩定效果，太慢則可能使用過時的估計。Target Network
不是收斂保證；function approximation、bootstrapping 與 off-policy
learning 的組合仍可能不穩定。Max operator 也可能造成 overestimation，
這是 Double DQN 等延伸方法所處理的問題之一。

### 一次 DQN training loop（概念 pseudocode）

    initialize online Q and copy weights to target Q
    initialize replay buffer
    while training:
        observe s and legal actions
        choose a using epsilon-greedy over legal actions
        step environment -> reward, next state, outcome
        store transition, including next legal mask and terminal flag
        sample a minibatch from replay
        build detached targets using target Q and next legal masks
        minimize prediction error for the sampled actions
        periodically synchronize target network

終止時不做下一步 max；截斷不能無條件視為自然 terminal。
合法動作 mask 必須同時用於 exploration、greedy inference、
以及下一狀態的 target max。

## 6. DQN vs Policy Gradient vs Actor-Critic

| | DQN | REINFORCE | Actor-Critic（常見 PPO） |
| --- | --- | --- | --- |
| 學習 | Action value Q | Policy $\pi$ | Policy 與 value |
| Actor output | 無獨立 Actor | 動作分布 | 動作分布 |
| Loss | TD regression | $-G_t\log\pi(a_t\mid s_t)$ | Advantage-weighted policy objective + value loss |
| 經驗 | off-policy replay | 通常 on-policy | PPO 通常使用近期 rollout |
| 典型風險 | Moving target、overestimation | Gradient variance | Value 誤差、policy 更新穩定性 |

離散且少量的動作可直接取最大 Q；連續控制若使用 Q，尋找最大值
本身可能成為最佳化問題。顯式 Actor 可以直接參數化動作或其分布。
這不是絕對分類：也有 off-policy Actor-Critic（如 SAC）。

Critic 可用 MC return 做 regression，或用 TD error
$\delta=r+\gamma V(s')-V(s)$ 估計 advantage 並輔助 Actor 更新。
DQN 的 target network 不是 Actor-Critic 的 Critic：兩個 DQN 網路
都是 Q-function，沒有獨立的 policy network。

## 7. 與本專案的關係

既有 [BC 研究紀錄](../../experiments/RESEARCH_LOG.md) 已建立
encoder → model → masked action → closed-loop evaluation 的 baseline。
[Training environment](../TRAINING_ENVIRONMENT.md) 提供
decision context、合法動作、elapsed time、結果與 deterministic replay。

DQN 是適合目前九個離散 Relocation Actions 的候選方法，不表示它已被選為
下一階段或優於 REINFORCE/PPO。若未來實作，應另定 Observation
（包含可用的未來需求資訊）、Reward、terminal/truncation、replay、
預算及評估契約。固定 Return-to-Source、比較相同初始條件下完整
episode completion time 與成功率；不可把低 TD loss 當成策略勝出的證據。
目前文件所描述的 context 不提供 future workload，RL reward 語意也尚未定案。

## 8. 複習問題（先不看上文）

1. 為什麼 BC 的 label 固定，但 DQN 對同一筆 transition 的 target 會改變？
2. 為什麼 $\gamma=1$ 不表示目前的 action 決定了所有未來行為？
3. DP 和 TD 的 expected/sample backup 有何不同？TD 的真實訊號來自哪裡？
4. 同一個 transition 下，SARSA 與 Q-learning 為什麼可能有不同 target？
5. Q-learning 為什麼可以從較舊的 behavior policy 經驗學習？有什麼前提？
6. 為什麼 target detach 還不夠？Hard update 與 soft update 的取捨是什麼？
7. 若下一個 State 的最高 Q 對應非法 Stack，應如何建立 target？
8. DQN 的兩個 Q-networks 與 Actor-Critic 的兩個角色有何不同？
9. 為什麼 DQN 比較適合直接列舉的小型離散 action space？
10. 如果 ASRS 的 TD loss 下降，但總完成時間變長，能宣稱策略改善嗎？

## 延伸閱讀

- Sutton & Barto, *Reinforcement Learning: An Introduction*, 2nd ed.,
  chapters 4–6 (DP, MC, TD), 9–10 (function approximation).
  [Book](http://incompleteideas.net/book/the-book-2nd.html)
- Mnih et al., *Human-level control through deep reinforcement learning* (2015).
  [DOI](https://doi.org/10.1038/nature14236)
