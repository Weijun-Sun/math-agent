# Burnside

## 1. 这个方法解决什么

处理 Burnside lemma、Cauchy-Frobenius、Polya 前置计数、colorings up to rotation/reflection、necklaces、bracelets、多边形染色、棋盘在对称群下的本质不同方案。题目出现 “up to symmetry”“rotations/reflections considered same”“number of orbits” 时优先调用。

## 2. Burnside lemma

有限群 `G` 作用在有限集合 `X` 上，orbits 数为：

```text
number of orbits = (1/|G|) * sum_{g∈G} |Fix(g)|
```

其中：

```text
Fix(g)={x∈X:g·x=x}
```

核心：平均每个 symmetry 固定的对象数。

## 3. 标准解题协议

1. 定义 `G`：例如 rotations `C_n` 或 rotations+reflections `D_n`。
2. 定义 `X`：所有合法 configurations，不要忘记限制。
3. 对每类 group elements 求 `|Fix(g)|`。
4. 按元素数量乘 fixed count。
5. 求平均。

输出格式：

```text
orbits = 1/|G| * (class1_count*fix1 + class2_count*fix2 + ...)
```

## 4. 无限制 coloring 的 fixed count

若 `g` 作为 positions 上的置换，有 `c(g)` 个 cycles，q 种颜色，且无颜色数量限制：

```text
|Fix(g)| = q^{c(g)}
```

因为同一 cycle 上所有位置必须同色。

## 5. Rotation on n beads

`C_n` 中 rotation by r positions 的 cycle count：

```text
c(r)=gcd(n,r)
```

所以 q-color necklaces 数：

```text
(1/n) * sum_{r=0}^{n-1} q^{gcd(n,r)}
```

也可按 `d=gcd(n,r)` 或 rotation order 分组。

## 6. Dihedral bracelet fixed counts

`D_n` 大小 `2n`。

Rotations 同上。

Reflections：

若 n odd：

```text
each reflection has 1 fixed vertex and (n-1)/2 swapped pairs
cycle count = (n+1)/2
fixed colorings = q^{(n+1)/2}
there are n reflections
```

若 n even，有两类 reflections：

```text
axis through opposite vertices:
  2 fixed vertices + (n-2)/2 swapped pairs
  cycle count = n/2 + 1
  number = n/2

axis through opposite edges:
  n/2 swapped pairs
  cycle count = n/2
  number = n/2
```

bracelets 数：

```text
(rotation fixed sum + reflection fixed sum)/(2n)
```

## 7. 带颜色数量限制

不能直接用 `q^{cycles}`。要对 cycles 分配颜色并满足权重。

如果颜色为 red/blue，要求正好 k 个 red，被 `g` 固定的 coloring 数为：

```text
coefficient of x^k in product_{cycles C} (1+x^{|C|})
```

多颜色固定数量：

```text
product_{cycles C} (x_1^{|C|}+...+x_q^{|C|})
```

取指定 monomial coefficient。

## 8. 合法性限制

若 `X` 不是所有 colorings，而是满足 adjacency、no two adjacent、row/column constraints 等合法配置，则 `Fix(g)` 要在合法配置中数：

```text
Fix_X(g)= {x∈X: g·x=x}
```

不能先数所有固定 coloring 再随便扣。限制必须和 symmetry 一起处理。

## 9. 高难启发

- Burnside 的难点通常不是公式，而是 fixed count。
- 先求 group element 在 positions 上的 cycle decomposition。
- 按 conjugacy/type 分组：同类型元素 fixed count 一样。
- 如果 reflection 类型分奇偶，单独处理。
- 如果 rotation by r，周期结构由 gcd 控制。
- 如果对象是边、对角线、子集、路径，不要用顶点 cycles，要求 induced action 在对应对象集合上的 cycles。

## 10. 输出证书

```text
Let G act on X.
For identity: Fix count = ...
For rotations of type ...: cycle count = ..., fixed count = ...
For reflections of type ...: fixed count = ...
By Burnside, number of orbits = average fixed count.
```

## 11. 常见错误

- 平均 orbit sizes，而不是 fixed counts。
- 直接除以 `|G|`。
- 忘记 identity contribution。
- Dihedral reflection fixed count 忘记 n odd/even。
- Rotation cycle count 写成 `n/r`，正确是 `gcd(n,r)`。
- 带颜色数量限制时误用 `q^{cycle count}`。
- Action 在边/子集上却用了顶点 cycle count。

## 12. Agent Router

```text
necklace rotations only -> C_n Burnside
bracelet rotations+reflections -> D_n Burnside
fixed color counts unrestricted -> q^{cycles}
fixed color counts constrained -> generating function coefficient
specific object's orbit size -> orbit-stabilizer, not Burnside
induced objects -> compute induced cycle decomposition first
```

## 13. Burnside 解题的完整检查清单

Burnside 题最容易“公式对、对象错”。完整检查：

```text
1. What is X?
   all colorings? valid colorings? subsets? edge sets? necklaces with fixed beads?

2. What is G?
   rotations only C_n?
   rotations+reflections D_n?
   full S_n?
   subgroup preserving extra structure?

3. Does G preserve X?
   If a valid object under g may become invalid, then G is too large or X/action is wrong.

4. For each g, what is the induced permutation on the actual degrees of freedom?
   vertices? cells? edges? unordered pairs? positions with labels?

5. Count Fix_X(g), not Fix_all(g), if restrictions exist.

6. Average over all g∈G.
```

这六步必须在输出里至少隐含可见。

## 14. 固定点计数的四种模式

### 14.1 自由染色

同一 cycle 一种颜色：

```text
q^{c(g)}
```

### 14.2 固定颜色数量

每个 cycle 整体染成一种颜色，cycle 长度贡献权重。用 coefficient：

```text
[x_1^{a_1}...x_q^{a_q}] product_{cycles C}(x_1^{|C|}+...+x_q^{|C|})
```

### 14.3 子集选择

若配置是 positions 的 subset，被 g 固定的 subset 必须是 cycles 的 union：

```text
number fixed subsets = 2^{c(g)}
```

若要求 subset size k：

```text
[x^k] product_{cycles C}(1+x^{|C|})
```

### 14.4 合法性约束

例如 no adjacent same color、row/column constraints、graph independent sets。做法：

```text
collapse positions along cycles of g
translate original constraints onto quotient variables
count assignments satisfying quotient constraints
```

这一步可能需要图论/DP，不可直接 `q^c`。

## 15. Rotation/reflection 固定数的推导而不是背公式

Rotation by k：

```text
i -> i+k mod n
```

cycle length 是最小 t 使 `tk≡0 mod n`，即 `n/gcd(n,k)`；cycle count `gcd(n,k)`。

Reflection：

实际画轴：

- n odd：一顶点固定，其余成对。
- n even：轴过对顶点或对边，两个类型。

如果作用在 edges 而不是 vertices，reflection fixed structure 会变，必须重新算 induced cycles。

## 16. Burnside 与 Polya 的衔接

若题目只是 q 色无权，Burnside 足够。若题目问按颜色数量、权重、多项式分布统计，使用 cycle index substitution：

```text
Z_G(z_1,z_2,...)
substitute z_i = x_1^i+...+x_q^i
```

然后取系数。Agent 不必展开完整 Polya 理论，但应知道这是带权 Burnside。

## 17. 反向构造：由 Burnside 答案验证整数性

Burnside 平均结果必须是整数。若算出非整数，优先检查：

- 漏了 identity。
- group size 错。
- reflection 分类错。
- fixed count 用了顶点 cycles 但对象是边/cells。
- restrictions 下 fixed count 没重新算。

这比继续化简表达式更有用。

## 18. 常见高难错例

- “Two arrangements differing by rotation or symmetry are distinct”：这表示不要 Burnside，直接普通计数。
- “up to rotation” 不包括 reflection。
- “bracelet” 通常包括 reflection。
- 正方形棋盘的 symmetry group 是 `D_4`，但若棋盘上有方向箭头/标记边，group 可能降为子群。
- 彩色多边形如果颜色也允许被 permuted，那是 wreath/product action，不是普通 position action。

## 19. 输出审计

最终答案前写一行：

```text
Burnside average uses fixed valid configurations under each group element.
```

然后检查每个 fixed count：

- identity fixed count 应等于 `|X|`。
- fixed count 不能超过 `|X|`。
- 同一 conjugacy/type fixed count 应相同。
- 平均结果为整数。
