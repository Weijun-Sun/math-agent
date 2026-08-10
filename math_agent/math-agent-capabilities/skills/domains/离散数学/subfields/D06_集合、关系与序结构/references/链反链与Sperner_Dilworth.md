# 链反链与Sperner_Dilworth

## 1. 这个方法解决什么

处理 chain、antichain、width、height、Sperner theorem、LYM inequality、Dilworth theorem、Mirsky theorem、chain decomposition、antichain decomposition、互不包含集合族、偏序极值。题目出现“任意两个集合互不包含”“最大不可比较族”“最少链覆盖”“最长链”时调用。

## 2. 基本概念

```text
chain:
  subset of poset in which every two elements are comparable

antichain:
  subset in which no two distinct elements are comparable

height:
  maximum size of a chain

width:
  maximum size of an antichain
```

在 subset poset 中，antichain 不是 disjoint family。两个集合可以相交，只要互不包含。

## 3. Sperner theorem

Boolean lattice `P([n])` 中，若 `F` 是 antichain，则：

```text
|F| ≤ C(n, floor(n/2)).
```

最大例子是所有大小为 `floor(n/2)` 的子集，或所有大小为 `ceil(n/2)` 的子集。

Agent 识别信号：

```text
family of subsets
no one contains another
pairwise incomparable under inclusion
maximum possible size
```

## 4. LYM inequality

若 `F⊆P([n])` 是 antichain：

```text
sum_{A∈F} 1/C(n,|A|) ≤ 1.
```

证明思路：随机排列 `[n]`，每个集合 `A` 对应事件 “A 是排列的前 |A| 个元素集合”。Antichain 保证这些事件互斥。

使用场景：

- 集合大小不全在同一层。
- 需要带权上界。
- 需要证明最大 antichain 在中间层。

## 5. Symmetric chain decomposition

`P([n])` 可分解为 `C(n,floor(n/2))` 条 symmetric chains，每条链从某个大小 `r` 的集合一直升到大小 `n-r` 的集合。

应用：

```text
any antichain meets each chain at most once
therefore |F| ≤ number of chains = C(n,floor(n/2))
```

这是 Sperner 最干净的 proof certificate 之一。若 agent 要给结构性证明，优先用这个。

## 6. Dilworth theorem

有限 poset 中：

```text
width = minimum number of chains needed to cover all elements.
```

证明最优链覆盖时的标准套路：

1. 找大小为 `w` 的 antichain，给出 lower bound：一条 chain 最多覆盖 antichain 中一个元素。
2. 构造 `w` 条 chains 覆盖所有元素，给出 upper bound。
3. 两边相等，得到最优。

## 7. Mirsky theorem

有限 poset 中：

```text
height = minimum number of antichains needed to cover all elements.
```

常用 rank/level 分层构造 antichain cover。若每条 maximal chain 长度为 h，则至少需要 h 个 antichains；若能按 rank 分成 h 层，每层是 antichain，则达到最优。

## 8. Product poset 与序列问题

很多序列题可以转成 product poset：

```text
i<j and a_i<a_j
```

形成 increasing chain；无长 chain 会限制 antichain decomposition。Erdos-Szekeres、Dilworth 都可作为底层思想。

二维点 `(x,y)` 的 product order：

```text
(x1,y1)≤(x2,y2) iff x1≤x2 and y1≤y2
```

chain 是双坐标同向递增，antichain 是不能同时比较。

## 9. Divisor poset 中的链反链

若元素是某个整数的因子，`a≤b iff a|b`。写成 exponent vector：

```text
a = p1^{e1}...pk^{ek}
b = p1^{f1}...pk^{fk}
a|b iff e_i≤f_i for all i
```

rank 常取 `e1+...+ek`。同一 rank 层通常是 antichain。最大 rank 层常是最大 antichain，但需要 unimodality 或引用 Peck/Sperner 性质；普通竞赛题多可用对称链或注入证明。

## 10. 高难启发

- “互不包含”第一反应 Sperner，不是容斥。
- “最少分成若干链/单调组”第一反应 Dilworth。
- “最少分成若干反链/层”第一反应 Mirsky。
- 若要证明 upper bound，找 chain decomposition；若要证明 lower bound，找 antichain。
- 若要证明 antichain 上界，而 poset 不是 Boolean lattice，尝试构造 rank-preserving injection 到中间层，或用 Lubell counting。
- 若题目混合 graph matching，Dilworth 可通过 bipartite matching 证明和构造最小链覆盖。

## 11. 输出证书

Sperner：

```text
Identify poset as P([n]) under inclusion.
Show the given family is an antichain.
Apply Sperner/LYM to get upper bound C(n,floor n/2).
Construct all floor(n/2)-subsets to attain it.
```

Dilworth：

```text
Exhibit antichain A of size w.
Construct w chains covering the poset.
Conclude width=w and the chain cover is minimum.
```

## 12. 常见错误

- Antichain 被误认为 pairwise disjoint。
- 只给 antichain lower bound，没有构造 chain cover。
- 只给 chain cover upper bound，没有证明 lower bound。
- Sperner 用错到非 Boolean lattice。
- Middle layer 取错：最大为 `C(n,floor(n/2))`。
- Chain cover 覆盖的是 poset 元素，不是底层集合 `[n]`。

## 13. Agent Router

```text
subsets no containment -> Sperner / LYM / symmetric chains
minimum chain cover -> Dilworth
minimum antichain layering -> Mirsky
sequence monotonic structure -> product poset
divisibility antichain -> exponent vectors/rank layers
need constructive optimum -> lower-bound object + matching cover construction
```
