# PPO Learning Note — 從 Policy Gradient 到穩定的 Actor-Critic Training

2026-11-25｜概念複習筆記，接續 [DQN](DQN.md)。數值皆為教學示例，不是 ASRS 實驗證據。本文以常見的 clipped PPO + GAE 為主；不代表所有 PPO 實作均相同，也不是下一階段實作承諾。

## 1. 從 Value-based 到 Policy-based

DQN 預測各 Action 的 Q-value，再選擇最大合法 Q 的 Action。PPO 的 Actor 則直接輸出 Policy：給定 State，各合法 Action 的機率。Critic 估計目前 Policy 的 state value，而非直接選擇 Action。

| 元件 | 輸出（以九個 Relocation Actions 為例） |
| --- | --- |
| Actor $\pi_\theta(a\mid s)$ | 九個 logits，合法 mask 後形成 categorical distribution |
| Critic $V_\phi(s)$ | 一個 scalar，當前策略的預期剩餘 Return |

兩者可使用獨立網路，也可共享 encoder；這是 Architecture 選擇，不是 PPO 的定義。

基本的 Policy Gradient 使用 sampled action：

$$
L_{\rm actor}=-\hat A_t\log\pi_\theta(a_t\mid s_t)
$$

正 Advantage 使該樣本的 gradient 傾向提高所選 Action 的機率，負 Advantage 則相反。其他樣本、共享參數及其他 loss 仍會影響最終更新結果。沒有 teacher action label；訊號來自與環境互動的 Reward。

## 2. Advantage：相對於什麼？

$$
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s),\qquad
V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)
$$

Q 是指定第一個 Action、後續遵循目前 Policy 的期望 Return；V 是第一個 Action 也按照 Policy 選擇的期望 Return。Advantage 比較的是回報，不是 action probabilities 本身。

| Action | Q | Policy probability | Advantage |
| --- | ---: | ---: | ---: |
| A | -30 | 50% | -1 |
| B | -20 | 30% | +9 |
| C | -40 | 20% | -11 |

V = -29；依 Policy 加權的真實 Advantage 平均值為零。如果 B 的機率接近 100%，在固定 Q 的示意下，V 接近 -20，B 的 Advantage 接近零。這是因為比較基準提高了，不是 B 本身突然變差。在 sequential RL 中，Policy 改變也可能改變 Q。

實際上 PPO 通常不直接知道 Q。若 Critic 預測 V=-100，一次完整 episode 的實際剩餘 Return G=-80，則 Monte Carlo Advantage estimate 為 +20。這是 noisy sample，不等同真實 Advantage；後續動作、環境變異及 Critic 誤差都會影響它。

| | 簡單 State | 困難 State |
| --- | ---: | ---: |
| 預期剩餘時間 | 20 | 100 |
| 實際剩餘時間 | 25 | 80 |
| Advantage estimate | -5 | +20 |

假設 reward 為負時間，困難 State 的絕對 Return 雖較差，卻提供正向學習訊號。REINFORCE 可直接使用 $G_t$；減去 action-independent baseline 可在正確的 on-policy expectation 下維持原本 policy gradient，合適的 baseline 通常可降低 variance。它不是新的 optimization objective。相同 Advantage 並不保證相同參數更新幅度，因為 $\nabla_\theta\log\pi_\theta(a\mid s)$ 也取決於 State 與模型。

### 絕對改善、百分比改善與 Normalization

| | State A | State B |
| --- | ---: | ---: |
| 預期時間 | 1000 | 10 |
| 實際時間 | 900 | 5 |
| 節省時間 | 100 | 5 |
| 改善比例 | 10% | 50% |

若用 $\hat A/|V(s)|$，會重加權不同 States，甚至在 V 接近零時不穩定；不能把它視為單純數值正規化。ASRS 若目標是總完成時間，絕對時間改善才與原始 Reward 一致。

常見 PPO 做法是對同一批資料（或 minibatch，依實作）標準化：

$$
\hat A^{\rm norm}=\frac{\hat A-\mu_A}{\sigma_A+\varepsilon_{\rm num}}
$$

例如把秒換成毫秒，Raw Advantage 放大 1000 倍，但標準化後近似相同。這有助穩定 Actor 更新尺度；不代表整個 PPO（尤其 Critic loss）對 reward scale 不敏感。有限樣本下扣除平均也可能改變某些 Advantage 的符號及 clipping 行為，並非完全無副作用。Value target 應由未標準化的 Advantage 建立。

## 3. PPO 為何需要 Probability Ratio？

RL 的資料分布會隨 Policy 改變：

    Policy → Action → Inventory State → 下一輪經驗 → Policy

固定 Dataset 的 BC 不具備這個訓練迴圈。舊策略下取得的好結果，不保證大幅修改 Policy 後仍會出現。

Learning Rate 調節 parameter update 的步幅，但無法直接限制輸出分布改變多少。PPO 關注同一 State、同一 sampled Action 在新舊策略下的機率比：

$$
\rho_t(\theta)=\frac{\pi_\theta(a_t\mid s_t)}{\pi_{\rm old}(a_t\mid s_t)}
=\exp(\log\pi_\theta(a_t\mid s_t)-\log\pi_{\rm old}(a_t\mid s_t))
$$

這是 action-level importance ratio：在固定 State 下，若資料來自舊 Policy，且新策略的 action support 受到舊策略涵蓋，可用 ratio 重加權 action expectation。它沒有完整修正新舊 Policy 所造成的 state visitation distribution 差異，所以仍是局部 surrogate，而不是新 Policy 的真實績效保證。

原機率 30%，新機率 36% 時 ratio=1.2，表示相對增加 20%，而不是增加 20 個百分點。

## 4. Clipped Objective：只取消過度有利的更新誘因

$$
J^{\rm CLIP}(\theta)=\mathbb E_{\rm rollout}
\left[\min\left(\rho_t\hat A_t,
\operatorname{clip}(\rho_t,1-\epsilon,1+\epsilon)\hat A_t\right)\right]
$$

最大化 J，等同最小化 -J。以下假設 old probability=30%，epsilon=0.2，分別以 +9、-9 作為兩個獨立示例：

| 新機率 | Ratio | A=+9 原始 | A=+9 clipped objective | A=-9 原始 | A=-9 clipped objective |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10% | 0.333 | 3 | 3 | -3 | -7.2 |
| 24% | 0.8 | 7.2 | 7.2 | -7.2 | -7.2 |
| 30% | 1 | 9 | 9 | -9 | -9 |
| 36% | 1.2 | 10.8 | 10.8 | -10.8 | -10.8 |
| 50% | 1.667 | 15 | 10.8 | -15 | -15 |
| 90% | 3 | 27 | 10.8 | -27 | -27 |

- A > 0：提高機率有利，超過 ratio=1.2 不再增加此樣本的收益；降低太多仍有修正訊號。
- A < 0：降低機率有利，低於 ratio=0.8 不再增加此樣本的收益；提高太多仍有修正訊號。

若只使用 clip(ratio) × A，錯誤方向超過邊界也會失去 gradient。min 選擇較保守的 surrogate，保留錯誤方向的懲罰。

**Clipping 不是 hard constraint。** 其他樣本、entropy、共享 encoder 的 critic gradient、optimizer momentum 都可能使 ratio 超出區間。它只消除該樣本沿特定方向繼續改善 clipped surrogate 的誘因。

### 補充：KL Divergence

本次討論只簡要提及 KL；它衡量整個 action distribution 的差異：

$$
D_{\rm KL}(\pi_{\rm old}\Vert\pi_\theta)
=\sum_{a\in\mathcal A(s)}\pi_{\rm old}(a\mid s)
\log\frac{\pi_{\rm old}(a\mid s)}{\pi_\theta(a\mid s)}
$$

在同一 rollout 的 States 上監控平均 KL；可由完整離散分布計算，或以 sampled log probabilities 近似。若超過 target KL，部分實作會提早停止本輪 Actor 更新。這不是硬性 trust region，也不保證每個 State 的策略變化都小或績效單調改善。PPO 原論文也提出 KL penalty variant；clipped PPO 與 optional KL early stopping 不必同時存在。

## 5. 為什麼同一批 Rollout 可以使用多個 Epochs？

若每個 Epoch 都相對上一次增加 20%，可能從 30% → 36% → 43.2% → 51.84% → 62.208%。但這些更新沒有新的互動資料支持。

正確做法是：同一批 rollout 的 old log probability 永遠來自收集這批資料的 behavior policy。不可每次更新就重設分母。如此 ratio 衡量的是自 rollout 開始以來的累積改變，而非上一次 minibatch update 的改變。

| | Actor | Critic |
| --- | --- | --- |
| 同一批資料 | State、Action、old log prob、Advantage | State、Value target |
| 固定的資訊 | old log prob；通常固定 raw Advantage | 通常固定 Value target |
| 更新 | 當前 log probability | 當前 Value prediction |
| Loss | negative clipped surrogate（可加 entropy） | regression loss |

典型實作先收集資料、計算 Advantage 和 Value targets，再進行多輪 minibatch updates；不需要為 Actor 保留一個可執行的完整 old network，只需保存正確的 old log probabilities 等所需資訊。不同實作可能重新計算 Advantage，但不是此筆記的 baseline。

DQN 的 target network 用於穩定 TD regression target；PPO 的 old probabilities 用於 importance ratio。兩者都保留舊資訊，但功能不同。DQN 可以跨輪重用 off-policy replay，PPO 通常只重用近期 rollout，更新後再收集新經驗；不能直接把任意舊 replay 當作同一個 on-policy batch。

## 6. GAE：如何估計 Advantage？

One-step TD error：

$$
\delta_t=r_t+\gamma V(s_{t+1})-V(s_t)
$$

n-step Advantage estimate：

$$
\hat A_t^{(n)}=\sum_{k=0}^{n-1}\gamma^k r_{t+k}+\gamma^n V(s_{t+n})-V(s_t)
$$

它也等於前 n 個 TD errors 的 discounted sum。少步數依賴 Critic 的 bootstrap，可能有較大 bias；長步數使用更多實際 Reward，可能有較大 variance（後續 actions 與環境隨機性）。這是一般 trade-off，不是每個問題都嚴格單調。

GAE 對不同長度的 estimates 做加權，等價於：

$$
\hat A_t^{\rm GAE}=\sum_{l=0}^{T-t-1}(\gamma\lambda)^l\delta_{t+l}
$$

教學例，gamma=1，完整 episode：

| State | V | Reward | TD error |
| --- | ---: | ---: | ---: |
| S0 | -100 | -10 | +5 |
| S1 | -85 | -15 | +10 |
| S2 | -60 | -25 | -5 |
| S3 | -40 | -40 | 0 |
| Terminal | 0 | — | — |

對第一個 action：

| Lambda | 計算 | Advantage |
| --- | --- | ---: |
| 0 | 5 | 5 |
| 0.5 | 5 + 0.5 × 10 − 0.25 × 5 | 8.75 |
| 0.95 | 5 + 0.95 × 10 − 0.9025 × 5 | 9.9875 |
| 1 | 5 + 10 − 5 | 10 |

當 lambda=1，Critic 的中間預測相消，得到完整 Return -90 減去 V(S0)=-100，即 +10。若 rollout 提前截斷，lambda=1 仍有末端 bootstrap，不一定是純 Monte Carlo。

**Lambda 大表示依賴較長的實際 Reward 序列，不是更相信未來的 Critic 預測。** Lambda 小則更依賴近端 bootstrap。

- Gamma：未來 Reward 的折扣；若目標是有限 episode 總完成時間，可考慮 gamma=1。
- Lambda：估計器的時間尺度，調節 bias/variance；不是因果 credit 的真實權重。

曾討論 Adaptive Lambda：Critic 尚不準時較高 lambda、預測品質改善後較低 lambda，是可以研究的候選假設，並非必然最佳；Policy 持續改變，Critic 誤差也可能不單調。先固定 lambda 建 baseline，再由證據決定是否需要 schedule。

### 補充：GAE 同時如何提供 Critic target？

常見做法以 rollout 時的 value estimates 計算：

$$
y_t^V=V_{\rm old}(s_t)+\hat A_t^{\rm raw},\qquad
L_V=\mathbb E[(V_\phi(s_t)-y_t^V)^2]
$$

以上例 lambda=0.95，target=-90.0125。Actor 使用 Advantage（可 normalize），Critic regression 使用未標準化的 value target。兩者都 detach，在本輪 minibatch 更新中通常固定；不要用每次更新後的 V 再加上原 Advantage 形成 moving target。其他實作也可使用 MC return 或不同 value targets。

## 7. Entropy：避免探索過早消失

若初期剛好低估好的 Action，Policy 可能降低它的機率，使後續越少選到、越難修正錯誤。Entropy 衡量 categorical distribution 的分散程度：

$$
H(\pi(\cdot\mid s))=-\sum_{a\in\mathcal A(s)}\pi(a\mid s)\log\pi(a\mid s)
$$

三個合法 actions 的均勻分布 entropy 約 1.099 nats；[0.98, 0.01, 0.01] 約 0.112；deterministic distribution 為 0。

$$
L_{\rm actor}=-J^{\rm CLIP}-c_H\mathbb E[H(\pi)]
$$

最小化此 loss 同時改善 surrogate 並鼓勵分散。Entropy 不知道哪個 action 更好，也不保證探索所有重要 States。過大的 coefficient 可能抵銷有效的 exploitation。只有一個合法 Action 時 entropy=0，無需探索非法動作。合法 actions 的數量不同時，最大 entropy 也不同，解讀平均 entropy 應考慮此因素。

### 補充：Training 與 Inference

訓練常用 categorical sampling，保留 exploration；部署可用 argmax 或 sampling。固定 entropy coefficient、衰減 coefficient、動態調整都是可能設計，並非一定需要。

Argmax 不保證比 learned stochastic policy 的 closed-loop 表現更好：每一步選機率最高的 action 可能改變後續 inventory distribution。若兩種 inference mode 都是候選，應用相同測試 workloads 做成對評估，先定選擇規則，不能用 held-out test 反覆挑最佳設定。

## 8. 完整 PPO Training Loop

典型總 loss（最小化）：

$$
L=-J^{\rm CLIP}+c_V L_V-c_H\mathbb E[H]
$$

若 Actor/Critic 分開，分別更新其 loss；共享 encoder 則綜合 gradients。Value clipping、gradient norm clipping、learning-rate schedule、KL stopping 等均是額外的實作選擇，勿與 policy ratio clipping 混為一談。

    initialize actor and critic
    repeat:
        collect rollout with current masked categorical policy
        store observations, masks, actions, rewards, old log probs,
            old values, next values and boundary flags
        compute raw GAE backward, respecting episode boundaries
        set detached value targets = old values + raw GAE
        optionally normalize advantages for actor only
        for a bounded number of epochs:
            shuffle rollout into minibatches
            compute new log probs, ratio, clipped objective, entropy
            regress current critic values to fixed value targets
            update parameters
            optionally stop actor updates on excessive KL
        collect new rollout using updated policy

### 補充：Terminal vs Truncation

真正 terminal 時沒有剩餘回報，bootstrap value=0。單純 rollout 長度限制，或外部時間限制而任務語意仍可繼續，則一般應使用最後有效 next observation 的 V 做 bootstrap。GAE 的 trace 不能跨越 reset 接到下一個 episode 的 rewards。用兩個概念分開處理：是否允許 bootstrap，以及下一個 transition 是否屬於同一段 trajectory。

例如：

$$
\delta_t=r_t+\gamma b_t V(s_{t+1})-V(s_t),\qquad
\hat A_t=\delta_t+\gamma\lambda c_t\hat A_{t+1}
$$

b_t=0 表示真正 terminal；c_t=0 表示 trace 在此停止。rollout 尾端的 truncation 可以 b_t=1、c_t=0。不得用 reset 後的新 episode initial observation 取代終止前最後 observation。非法動作、no legal move、stall 或 wall-time interruption 要依環境及研究目標明確分類，不能把失敗當作正常完成，也不能一律視為可 bootstrap。

## 9. 回到 ASRS：尚待驗證的部分

既有 [training environment](../TRAINING_ENVIRONMENT.md) 提供決策邊界、合法 actions、elapsed time、終止原因及 replay。現行 [neural experiments](../NEURAL_EXPERIMENTS.md) 為 BC 路徑。PPO 是離散 relocation 的候選，不代表已實作或一定優於 DQN、REINFORCE 或 heuristics。

如以負 decision interval time 為 Reward，須核對 prefix/terminal tail、零決策 episode、失敗成本及有限 horizon 語意；不可讓 early failure 因少累積時間而被獎勵。維持固定 Return-to-Source、同一組初始場景/需求及同一 legal mask，並明確定義 actor 可用的 Observation；未授權的真實未來 workload 不得偷渡進推論。

實驗時先驗證 loss、ratio、mask、GAE、terminal 邏輯與回報加總，再看完整 episode performance。建議診斷指標：

| Metric | 能檢查什麼（不是績效保證） |
| --- | --- |
| Return / completion time / success | 真正目標及失敗情況 |
| KL / clip fraction | Policy 更新尺度 |
| Entropy / action coverage | 探索與機率集中程度 |
| Value loss / explained variance | Critic 的 target fitting；非真實 Q accuracy |
| Raw Advantage distribution | 訊號尺度與異常值 |

先固定最小可控 baseline，再比較 representation 或 hyperparameters；低 Actor/Critic loss 不代表系統績效提高。此處僅為理論對照與未來實作檢查，不是新增研究階段。

## 10. 自我複習（先不看答案）

1. Q 與 V 都是期望回報，Advantage 究竟比較什麼？為何不是機率差？
2. 相同 +20 Advantage 是否必然造成相同 gradient？為什麼？
3. 除以各 State 的 Value 和 batch normalization 有何差異？
4. 為什麼調小 Learning Rate 仍不能保證 Policy 變化小？
5. A=+9 或 -9 時，哪些 ratio 區間被 clip？為何外層需要 min？
6. 同一批 rollout 訓練四個 Epochs，old log probability 是否更新？
7. PPO 的 old policy 與 DQN 的 target network 目的有何不同？
8. Lambda=0 與 1 分別依賴多少實際 Reward？gamma 與 lambda 有何不同？
9. 若 Critic 不準，增大 lambda 的理由與代價是什麼？
10. GAE 如何建立 Critic target？為何不能用 normalized Advantage？
11. Entropy 能解決什麼？為何不能保證最佳策略？
12. 為何 truncation 不一定應設 V=0？部署 argmax 又有什麼風險？

## 延伸閱讀

- Schulman et al., *Proximal Policy Optimization Algorithms* (2017), [paper](https://arxiv.org/abs/1707.06347).
- Schulman et al., *High-Dimensional Continuous Control Using Generalized Advantage Estimation* (2015/2016), [paper](https://arxiv.org/abs/1506.02438).
- Sutton & Barto, *Reinforcement Learning: An Introduction*, 2nd ed., chapter 13, [book](http://incompleteideas.net/book/the-book-2nd.html).
