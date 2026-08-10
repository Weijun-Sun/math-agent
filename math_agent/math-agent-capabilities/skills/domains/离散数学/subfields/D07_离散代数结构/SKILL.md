---
name: discrete-algebraic-structures
description: Solve discrete algebraic structure problems involving permutations, cycle decomposition, permutation parity, cyclic structures, group actions, orbit-stabilizer, Burnside counting, symmetric/dihedral groups, Boolean algebra, Boolean functions, and finite fields. Use when a discrete mathematics problem has algebraic symmetry, rotations/reflections, colorings up to symmetry, toggling states, GF(q), or finite algebraic operation tables.
---

# D07 离散代数结构

## 1. 总原则

D07 处理“离散对象上的代数结构”。不要把它和抽象代数大课完全混在一起：这里重点是能直接帮助离散数学题求解的结构工具。

核心翻译：

```text
permutation -> disjoint cycles / cycle type / sign / order
symmetry -> group action on configurations
count up to symmetry -> Burnside
rotation/reflection -> cyclic group or dihedral group
toggle/on-off states -> Boolean algebra or vector space over F_2
finite field -> polynomial quotient / Frobenius / multiplicative cyclic group
operation table -> closure, identity, inverse, associativity, finite structure check
```

## 2. Reference 路由

```text
permutation in one-line/two-line notation, order, powers
  -> references/置换分解与阶.md

even/odd permutation, inversions, transpositions, determinant sign
  -> references/置换奇偶性.md

cycle type, conjugacy in S_n, cycle index, repeated powers
  -> references/循环结构.md

abstract group action, fixed points, orbits
  -> references/群作用.md

orbit size, stabilizer size, counting equivalent configurations
  -> references/轨道稳定子.md

count colorings/arrangements under rotations/reflections
  -> references/Burnside.md

symmetric group S_n, dihedral group D_n, rotations/reflections
  -> references/二面体与对称群.md

Boolean identities, switching, bit vectors, toggling, XOR/AND/OR
  -> references/布尔代数.md

GF(q), finite field arithmetic, irreducible polynomial, primitive element
  -> references/有限域基础.md
```

## 3. 高难题分叉

遇到“arrangements considered same under rotation/reflection”：

```text
identify acting group -> compute fixed configurations for each group element -> Burnside
```

遇到“permutation repeated many times / smallest k with sigma^k=e”：

```text
decompose into disjoint cycles -> order is lcm of cycle lengths
```

遇到“sign / determinant / parity / reachable by swaps”：

```text
compute inversions or n-number_of_cycles mod 2
```

遇到“lights toggled / subsets with symmetric difference / parity state”：

```text
model as vector space over F_2; toggling = addition mod 2
```

遇到 “GF(p^m)”：

```text
represent as F_p[x]/(irreducible polynomial of degree m)
```

## 4. 输出证书要求

- Permutation：写清 notation、composition direction、disjoint cycle decomposition、order/sign。
- Group action：写清 group、set、action rule，并验证 identity/compatibility。
- Orbit-stabilizer：给 orbit、stabilizer、`|Orb(x)|=|G|/|Stab(x)|`。
- Burnside：按 conjugacy/classes 分组列 fixed count，再平均。
- Dihedral：分 n odd/even 处理 reflections。
- Boolean algebra：说明是 set model、logic model 还是 `F_2` vector model。
- Finite field：说明 modulus polynomial、reduce rule、非零乘法群阶。

## 5. 常见错路

- 置换复合方向没声明。
- one-line notation 被误读成 cycle notation。
- order 用 cycle lengths 求和而不是 lcm。
- parity 中把 cycle length `k` 的 sign 误写成 `(-1)^k`，正确是 `(-1)^{k-1}`。
- Burnside 平均的是 fixed points，不是 orbit sizes。
- Dihedral group 的 reflection fixed count 忘记 n 奇偶分裂。
- Boolean XOR 与普通 OR 混淆。
- 有限域中把 `F_p[x]/(f)` 当域前没有检查 `f` irreducible。

## 6. 深度使用协议

D07 不是“看到代数词就背定义”。按下面方式做题：

```text
1. Identify the algebraic object.
   permutation / group action / Boolean vector state / finite field / operation table

2. Identify what is being asked.
   exact value, orbit count, reachability, impossibility, construction, classification

3. Pick the right certificate.
   permutation -> cycle decomposition
   symmetry count -> Burnside fixed table
   one object's symmetry class -> stabilizer exact proof
   toggle reachability -> F_2 linear system or invariant
   finite field arithmetic -> quotient reduction

4. Audit the hidden assumptions.
   composition direction, whether reflection is allowed, whether colors are fixed, whether operation preserves valid configurations, whether polynomial is irreducible.
```

## 7. 与其他子领域的交叉路由

- 纯排列计数、错排、插空：优先 D01；若涉及 permutation order/sign/cycle type，再用 D07。
- 图的 automorphism、图染色 up to symmetry：D03 + D07 Burnside。
- 集合的 symmetric difference、开关状态：D06 集合运算 + D07 Boolean algebra。
- Lucas/有限域上的组合数：D04 数论 + D07 finite field。
- 抽象群论深题，如 Sylow/Galois/环理想：转抽象代数大类，不要塞在 D07。

## 8. 最终答案审计

任何 D07 解答最后至少检查一项：

```text
Permutation:
  cycles disjoint? order lcm? sign convention clear?

Group action:
  G, X, action all stated? G preserves X?

Burnside:
  identity included? fixed counts valid? average integer?

Orbit-stabilizer:
  stabilizer exact? orbit*stabilizer=|G|?

Boolean:
  XOR vs OR clear? F_2 equations verified?

Finite field:
  q prime power? irreducible modulus? reductions checked?
```
