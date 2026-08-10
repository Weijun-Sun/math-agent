---
name: discrete-set-relation-order-structures
description: Solve discrete mathematics problems about sets, cardinality, power sets, functions, binary relations, equivalence relations, partial orders, Hasse diagrams, chains, antichains, Sperner/Dilworth, and lattices. Use when a problem asks for set identities, inclusion proofs, relation properties, closures, partitions, mappings, posets, extremal order arguments, quotient structures, or lattice/Boolean algebra reasoning.
---

# D06 集合、关系与序结构

## 1. 使用原则

D06 的题不要按“定义题”处理。很多高难题只是把结构藏在集合、关系、函数、偏序里：

- 集合题要降到 membership logic。
- 幂集计数要降到 per-element state patterns。
- 关系题要转成 directed graph / Boolean matrix。
- 等价关系要转成 partition / quotient。
- 偏序题要转成 Hasse / rank / chain-antichain。
- 格题要转成 meet/join 或 Boolean algebra。

先判断主结构，再读取一个或多个 reference。不要一次加载全部。

## 2. Reference 路由

```text
set identity / inclusion / De Morgan / symmetric difference
  -> references/集合运算.md

cardinality / power set / ordered tuples of subsets / membership-pattern counting
  -> references/基数与幂集.md

set family / partition / cover / refinement / incidence counting
  -> references/集合族与划分.md

function / mapping / composition / inverse / injective / surjective / finite iteration
  -> references/函数映射.md

binary relation properties / matrix / directed graph checks
  -> references/关系性质.md

relation composition / inverse relation / relation powers
  -> references/关系复合与逆.md

reflexive/symmetric/transitive/equivalence closure / reachability
  -> references/关系闭包.md

equivalence relation / equivalence class / quotient / state minimization
  -> references/等价关系.md

partial order / Hasse / maximal/minimal / lub/glb
  -> references/偏序与Hasse.md

chain / antichain / Sperner / Dilworth / Mirsky
  -> references/链反链与Sperner_Dilworth.md

lattice / meet / join / distributive / Boolean algebra / duality
  -> references/格.md
```

## 3. 高难题分叉

遇到“所有子集”“ordered triple of subsets”“not necessarily distinct”：

```text
use membership pattern counting;
if OR conditions appear, use inclusion-exclusion on branches.
```

遇到“关系最小扩张”“闭包”“可达”：

```text
use closure semantics:
  reflexive -> add identity
  symmetric -> add inverse edges
  transitive -> reachability
  equivalence -> connected components
```

遇到“等价状态”“同类”“不可区分”：

```text
find invariant or run partition refinement;
then output equivalence classes and quotient.
```

遇到“极大元、极小元、最大元、最小元”：

```text
route to poset definitions;
do not confuse maximal with greatest.
```

遇到“互不包含集合族”“最大不可比较族”：

```text
route to Sperner/LYM/symmetric chain decomposition.
```

遇到“最少链覆盖/最少单调组”：

```text
route to Dilworth:
  antichain lower bound + chain cover construction.
```

遇到 `∧,∨,0,1,complement,duality`：

```text
route to lattice/Boolean algebra;
translate to set/logic/order language before manipulating.
```

## 4. 证明证书要求

Agent 解 D06 题时，最终答案必须能被审计：

- Set equality：给双包含或逐元素 iff。
- Cardinality：说明 bijection、independent choices、是否有 inclusion-exclusion。
- Relation property：每个失败性质给 pair/triple 反例；每个成立性质给任意元素证明。
- Closure：证明 containment、property、minimality 三段。
- Equivalence classes：说明 classes nonempty、disjoint、cover，或给 invariant level sets。
- Poset/Hasse：只列 cover relations；极值按 maximal/greatest 等定义证明。
- Sperner/Dilworth：给 lower bound object 和 matching construction/theorem。
- Lattice：证明 meet/join 是 glb/lub；反例要给缺失 pair 或违反恒等式的一组三元素。

## 5. 常见错路拦截

- `A⊆B` 和 `A∈B` 混淆。
- `f^{-1}` 是 inverse function 还是 preimage 没分清。
- Relation composition 顺序反了。
- Transitive closure 只补一轮 `R^2`。
- Equivalence closure 没把 connected component 内所有 pair 加全。
- Maximal 当成 greatest。
- Antichain 当成 disjoint family。
- Hasse 图画了传递边。
- Boolean algebra 的 duality 没同时交换 `0/1`。

## 6. 最小加载建议

普通题只读一个 reference。以下组合常见：

```text
power set + subset constraints:
  集合运算.md + 基数与幂集.md

relation -> equivalence classes:
  关系性质.md + 等价关系.md

relation closure:
  关系复合与逆.md + 关系闭包.md

poset extremal:
  偏序与Hasse.md + 链反链与Sperner_Dilworth.md

Boolean lattice:
  集合运算.md + 格.md
```
