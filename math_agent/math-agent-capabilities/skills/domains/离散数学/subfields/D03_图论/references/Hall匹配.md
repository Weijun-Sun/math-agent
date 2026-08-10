# Hall 婚姻定理与匹配

## 1. Hall 定理

对 bipartite graph `G=(X∪Y,E)`，存在饱和 `X` 的 matching 当且仅当

```text
|N(S)|>=|S| 对每个 S⊆X.
```

题库 ID `6942` 要求证明这一定理。必要性直接：matching 将 `S` 注入 `N(S)`；充分性可用 induction、augmenting paths 或 max-flow/min-cut。

## 2. Agent 证明模板

### Induction

- 若每个非空真子集都有严格 Hall inequality，任选一条边后删除两端，验证剩余仍满足 Hall。
- 若某非空真子集 `S` 取等号，先匹配 `S` 到 `N(S)`，再在 quotient remainder 上匹配。

### Max-flow

source 到 `X`、`Y` 到 sink 容量 1，原边容量 1。任意 cut 容量至少 `|X|` 等价于 Hall；integrality 给 matching。

## 3. Deficiency

定义

```text
def(X)=max_{S⊆X}(|S|-|N(S)|).
```

最大 matching 饱和的 `X` 顶点数为 `|X|-def(X)`。Hall 是 deficiency 0 的特例。找反例时应输出使 deficiency 最大的 subset，而非只说“Hall 不满足”。

## 4. Systems of Distinct Representatives

给集合族 `A_1,...,A_m`，令左侧顶点代表集合、右侧代表可选元素，边表示包含。存在 distinct representatives 当且仅当任意 `k` 个集合的 union 至少含 `k` 个元素。

函数分配、课程选择、任务指派和排列禁位都可转 SDR/matching。

## 5. 舞会配对（ID 6962）

`2n` 人组成一般认识图，最小度至少 `n`。它不是天然 bipartite，不能直接套 Hall。更直接路线：Dirac theorem 给 Hamilton cycle，沿 cycle 取交替边得到 perfect matching。

若人为把人复制成左右两侧会得到 directed assignment，但可能匹配一个人与自身副本或产生 2-cycle，必须额外处理；不要伪造 Hall 证明。

## 6. 每日胜队选择（ID 6923）

建 bipartite graph：左侧是 `2n-1` 个 days，右侧是 teams；某队在该日获胜则连边。目标是饱和所有 days 的 matching。

验证 Hall：对 `k` 个 days，若 `k<=n`，单日已有 `n>=k` 个不同 winners。若 `k>n`，设这 `k` 日的 winners union 大小为 `r<k`；外部 `2n-r` 队之间的比赛不能发生在所选日，只能放在剩余 `2n-1-k` 日，但每支外部队需与另外 `2n-r-1` 支外部队交手，要求 `2n-r-1<=2n-1-k`，即 `r>=k`，矛盾。

## 7. Matching 算法与对偶

- unweighted bipartite：augmenting paths/Hopcroft-Karp。
- weighted assignment：Hungarian/min-cost flow。
- min vertex cover：从 maximum matching 的 alternating reachability 构造（König）。
- general graph：Tutte theorem/Edmonds blossom。

## 8. 高难启发

- Hall 条件指数多个 subset，证明时用 symmetry、submodularity、interval structure 或最小坏集。
- regular bipartite graph 有 perfect matching，可由 Hall 用边计数证明。
- `k` edge-disjoint perfect matchings：regular bipartite graph 可逐次分解。
- list coloring 的某些情形可建 matching，但邻接约束可能超出一次指派。

## 9. 常见错误

- 只检查单点 neighborhoods，不检查所有 subsets。
- 在一般图上直接使用 Hall。
- matching 边数够但共享端点。
- “每个人至少认识 n 人”未经二分就声称满足 Hall。
- noncrossing/geometric/顺序限制未加入图模型。

## 10. Agent Router

```text
二部指派存在性 -> Hall
最大匹配大小 -> augmenting paths/deficiency
集合族不同代表 -> SDR Hall form
weighted assignment -> Hungarian/min-cost flow
一般图 perfect matching -> Tutte/blossom
高最小度一般图 -> Hamilton cycle may imply matching
```

## 11. 验证协议

- candidate matching 检查端点唯一。
- Hall proof 明确任意 `S`，不能只做平均。
- flow 结果检查 integral and capacity constraints。
- 判不存在时给 deficiency witness `S`。
