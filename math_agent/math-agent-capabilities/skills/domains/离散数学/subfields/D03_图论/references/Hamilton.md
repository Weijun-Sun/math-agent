# Hamilton Path 与 Hamilton Cycle

## 1. 核心边界

Hamilton path 访问每个顶点恰一次；Hamilton cycle 还要求闭合。一般图判定 Hamiltonicity 是 NP-complete，因此不存在类似 Euler 偶度判据的简单充要条件。Agent 应区分 necessary conditions、sufficient theorems 与 exact search。

## 2. 必要条件

若 `G` 有 Hamilton cycle，则：

- `G` connected 且无 bridge；
- `G` 2-vertex-connected（`n>=3`）；
- 对任意 `S⊆V`，`c(G-S)<=|S|`；
- 每个顶点度至少 2。

这些条件都不充分。发现违反可立即判否，全部满足不能直接判是。

## 3. Dirac 与 Ore

Dirac theorem（ID `6662`）：若 simple graph `n>=3` 且

```text
delta(G)>=n/2,
```

则有 Hamilton cycle。

Ore theorem（ID `5256`、`6934`）：若每对不相邻顶点 `u,v` 满足

```text
deg(u)+deg(v)>=n,
```

则有 Hamilton cycle。Dirac 是 Ore 的直接推论。

这些是充分条件；条件失败不代表图非 Hamiltonian。

## 4. Closure 方法

Bondy-Chvátal closure：反复给度数和至少 `n` 的不相邻顶点加边。`G` Hamiltonian 当且仅当 closure Hamiltonian。若 closure 变成 complete graph，即可判 Hamiltonian。

闭包加边保留的是 Hamiltonicity 等价，不是所有 path/cycle 数量。

## 5. 最长路径证明模板

取最长 path `P=v_1...v_k`：两端邻点都在 `P` 上。利用 degree-sum 条件寻找指标 `i`，使 `v_1v_(i+1)` 和 `v_iv_k` 同时存在，从而闭合成包含 `P` 全部顶点的 cycle；若 cycle 未覆盖全图，connected 条件可将外部顶点接入并延长，矛盾。

该模板是 Dirac/Ore 证明的核心启发。

## 6. 状态图与 Gray cycle（ID 9423）

把所有 permutations 作为 vertices，允许 prefix reversal 时连边。题目要求循环列出所有 permutations，等价于在 flip graph 中构造 Hamilton cycle。方法通常是递归 Gray code：从 `n-1` 的循环扩展为按第 `n` 个元素位置分块的循环，并验证块间翻转兼容。

这类题需要显式 construction，不能只引用 Dirac/Ore，因为 state graph 的度数条件未必适合。

## 7. Exact 与参数算法

- subset DP：`dp[S][v]` 表示从固定起点访问 `S` 并终止于 `v`，时间 `O(n^2 2^n)`。
- backtracking：优先低度顶点、forced edges、connectivity pruning。
- bipartite Hamilton：两侧大小必须相等（cycle）或差至多 1（path）。
- tournament：每个 tournament 有 Hamilton path；strong tournament 有 Hamilton cycle（Camion theorem）。

## 8. 高难启发

- Pósa rotation-extension：从最长 path 生成多端点，结合 expansion 推出 cycle。
- Toughness：Hamiltonian graph 必为 1-tough；可作为否定证书。
- Degree sequence：Chvátal condition 比 Dirac 更精细。
- 稠密图计数：closure/degree conditions 后研究 Hamilton cycles 数量。

## 9. 常见错误

- Ore/Dirac 条件不满足就判无 Hamilton cycle。
- 把 Eulerian 与 Hamiltonian 混淆。
- 找到 Hamilton path 就声称有 cycle，未检查末首边。
- subset DP 允许重复顶点或忘记固定起点去除旋转重复。
- 最长 path 闭成 cycle 后未处理图外顶点。

## 10. Agent Router

```text
高 minimum degree -> Dirac/Ore/closure
需要否定 -> cut components/bridge/degree/toughness
小 n exact -> subset DP/backtracking
状态空间循环枚举 -> Hamilton cycle/Gray code construction
tournament -> Hamilton path/Camion
expander-like graph -> Posa rotation-extension
```

## 11. 验证协议

- candidate path/cycle 检查每个顶点恰一次。
- cycle 检查 closing edge。
- 定理调用核对 simple、`n>=3`、degree 条件等全部前提。
- 否定证书实际删除 `S` 并计算 `c(G-S)`。
