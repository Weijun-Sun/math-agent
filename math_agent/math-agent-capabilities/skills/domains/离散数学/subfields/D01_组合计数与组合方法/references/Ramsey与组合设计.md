# Ramsey 理论与组合设计

## 1. Ramsey 理论的识别

Ramsey 型问题要求：无论怎样对边、集合或整数染色，都必然存在一个内部结构完全同色或满足统一关系的子集。先把对象转成图、超图或颜色关系，再确定目标是 clique、independent set、单色算术结构还是单色子配置。

二色图 Ramsey 数 `R(s,t)` 的含义是：任意 `R(s,t)` 个顶点的红蓝边染色，都含红 `K_s` 或蓝 `K_t`。

## 2. 基本证明工具

### 邻域递推

任取一个顶点 `v`。若其红邻点至少 `R(s-1,t)` 个，红邻域中有红 `K_{s-1}` 或蓝 `K_t`；若蓝邻点至少 `R(s,t-1)` 个，同理。因此

```text
R(s,t) <= R(s-1,t) + R(s,t-1).
```

这是二次鸽巢和归纳的结合。证明时必须明确邻域中的边颜色继承自原图。

### 反例构造与下界

要证明 Ramsey 数不小于 `L`，需要构造 `L-1` 个顶点的染色，既没有红 `K_s` 也没有蓝 `K_t`。常用循环图、随机染色、分块染色和有限域构造。

### 高阶与 Schur 型

对整数染色，先将“同色的 `x,y,z` 满足 `x+y=z`”改写成颜色类上的加法结构，再用有限状态、递归分割或已知 Ramsey 定理。不能把任意整数题只按余数分组后就声称结论成立。

## 3. 组合设计基本对象

设计通常由点集 `V` 和区块族 `B` 组成，要求每个点或点对出现次数均匀。`(v,k,λ)`-BIBD 中：

```text
每个 block 含 k 个点；
每个点对恰出现在 λ 个 block 中；
r(k-1)=λ(v-1);
bk=vr.
```

其中 `v=|V|`、`b=|B|`、`r` 是每点出现次数。先用这两个参数方程做整除性和可行性检查，再讨论构造。

## 4. 设计构造方法

- 循环差集：在有限群中平移一个基块，使点对差值均匀出现。
- 有限域构造：用线性方程、仿射子空间或 projective geometry 生成 blocks。
- Latin square：每行、每列每个符号恰出现一次，可转成正交数组或设计。
- Incidence matrix：用行列和及 `MM^T` 的结构证明参数关系、Fisher inequality 或非存在性。
- 递归扩展：从小设计增加点/块，并验证每类点对的出现次数。

## 5. 高难题路由

1. 先检查参数 `v,k,λ` 是否满足必要整数条件。
2. 若问题问“必然存在单色结构”，进入 Ramsey/染色路由。
3. 若问题问均匀点对、区块或比赛安排，进入 BIBD/Latin square 路由。
4. 若要求显式规则，优先有限域、差集或循环构造。
5. 若要求不可能，使用参数矛盾、Fisher inequality、双重计数或奇偶性。

## 6. 常见错误

- Ramsey 的“存在一个 clique”误写成“所有边同色”。
- 二色邻域递推的 `s-1`、`t-1` 下标写错。
- BIBD 中把 `r`（每点出现次数）和 `b`（区块数）混淆。
- 只验证每个点出现次数，忘记验证每个点对出现 `λ` 次。
- 参数方程整数但不代表设计一定存在；必要条件不是充分条件。
- 设计的区块是否有序、点是否有标号没有先说明。

## 7. Router

```text
任意染色必有单色子结构 -> Ramsey / 邻域递推
整数染色和式结构 -> Schur/van der Waerden 型方法
点对均匀出现 -> BIBD 参数方程
行列符号均匀 -> Latin square/orthogonal array
要求显式设计 -> finite field/difference set/cyclic construction
要求非存在 -> incidence matrix/双重计数/参数矛盾
```

## 8. 题库驱动的高阶路由

### Schur theorem（ID 6681、6939）

把 `1,...,N` 的 `r`-染色转为 complete graph 的边染色：可令边 `{i,j}` 的颜色取决于 `|i-j|` 的颜色。由 Ramsey 得到单色三角形 `i<j<k`，其三条差满足

```text
(j-i)+(k-j)=k-i,
```

从而得到同色 `x+y=z`。证明存在 `S(r)` 可走 Ramsey existence；求精确最小值还需 lower-bound coloring，不能只给 existence upper bound。

### 熟人/非熟人子集（ID 9416）

把熟人关系建简单图，目标“两两不是熟人”是 independent set。若题目给 degree 或局部熟人数约束，先用 greedy/Caro-Wei/Turan 型 independent-set bound；只有在关系是任意二色边染色且无度数信息时才走纯 Ramsey。

### 差集与循环设计（ID 1318 相关构造标签）

若对象差值需要恰好覆盖某些 residue，先选 base block `D`，检查有序差 multiset 中每个非零群元素出现 `lambda` 次，再平移生成全部 blocks。只检查差值“出现过”不够，必须检查 multiplicity。

## 9. Ramsey 与设计的决策边界

```text
任意染色保证一个单色子对象 -> Ramsey
给定 degree/edge count 求大独立集 -> extremal graph theory
每个点对出现相同次数 -> block design
差值均匀覆盖群元素 -> difference set
每行列符号一次 -> Latin square
只问存在但参数很大 -> probabilistic lower bound / recursive upper bound
```

## 10. Agent 验证协议

- Ramsey upper bound：逐层检查邻域大小和归纳基例。
- Ramsey lower bound：程序检查候选 coloring 不含目标 clique。
- BIBD：核验 `bk=vr`、`r(k-1)=lambda(v-1)`，并逐点对计数。
- Latin square：逐行、逐列检查每个 symbol 恰一次；正交性检查 ordered pairs 恰一次。
- difference set：检查所有非零差的 multiplicity，而非普通 set equality。

## 11. 组合设计标签的再判定

### Full town（ID 492）

把 dish 视为顶点、resident 会做的两道菜视为边。“每一对菜恰有一位居民”说明居民集合正好是 complete graph `K_d` 的边集：

```text
pop(F_d)=C(d,2),
pop(F_17)=136.
```

这不是 BIBD 参数求解，而是 pair design 退化为完整 2-subset system。Agent 应优先识别“每个无序对恰出现一次”。

### 均匀棋盘放置（ID 909）

每行每列 25 个 king 是 row/column margin，王之间不能共享顶点是局部 forbidden pattern。主模型应是 0-1 matrix with fixed margins + hard-core constraints，可利用周期构造和 transfer/tiling；不能因抽取标签含“组合设计”就直接套 BIBD。

### Domino 极值（ID 1606）

“每个格恰邻接一个被 domino 覆盖的格”是 local domination/tiling constraint。先用 covered/uncovered cell 的边界双计数给上界，再找周期达界构造。该题主路由是 extremal tiling，组合设计只提供均匀构造思路。

因此 Router 应以题目 hard constraints 为准，`subfield_candidates` 只作候选，不作最终方法结论。
