# CNF、DNF 与范式转换

## 1. 定义

- literal：变量或其 negation。
- clause：literals 的 disjunction。
- term：literals 的 conjunction。
- CNF：clauses 的 conjunction。
- DNF：terms 的 disjunction。
- principal/canonical DNF：所有使公式真的 minterms。
- principal CNF：所有使公式假的 maxterms。

CNF/DNF 不要求每个 clause/term 包含全部变量；“主范式”才要求完整 minterm/maxterm。

## 2. 等价转换流程

1. 消去 `↔`、`→`。
2. 用 De Morgan 和 double negation 转 NNF。
3. CNF：将 `∨` 对 `∧` 分配。
4. DNF：将 `∧` 对 `∨` 分配。
5. 用 absorption、tautological clause、重复 literal 化简。

直接 distribution 可能指数爆炸；大公式转 SAT 时使用 Tseitin。

## 3. 主析取范式（ID 5276）

`F=(p∧q)∨(¬p∧r)` 的真值行对应 minterms：

```text
(p∧q∧r) ∨ (p∧q∧¬r)
∨ (¬p∧q∧r) ∨ (¬p∧¬q∧r).
```

每个 minterm 必含 `p,q,r` 各一次。原式本身是 DNF，但不是 principal DNF。

## 4. CNF 样本（ID 5345）

```text
(p∧(q→r))→s
≡ ¬p∨(q∧¬r)∨s
≡ (¬p∨q∨s)∧(¬p∨¬r∨s).
```

可用 truth table 或 SAT equivalence check 核验。

## 5. 主合取范式（ID 5724）

`p→q` 仅在 `p=1,q=0` 假，对应 maxterm `¬p∨q`，所以它本身就是 principal CNF（单个完整 clause）。构造 maxterm 时：在该假行中取值 1 的变量写 negated，取值 0 的变量写 positive，使整 clause 在该行假。

## 6. Tseitin transformation

为每个 subformula 引入新变量并用少量 clauses 约束等价，最终加入 root variable 为真。规模线性，且新 CNF 与原公式 equisatisfiable；若保留 root 定义并 existentially quantify 新变量，可表达投影等价。

不要把 Tseitin CNF 说成在原变量集合上的逐赋值逻辑等价。

## 7. Simplification

- unit propagation：unit clause 强制 literal。
- pure literal elimination：只单极性出现的变量可满足相应方向。
- subsumption：`C⊆D` 时 clause `D` 冗余。
- resolution elimination：消变量但可能产生大量 clauses。
- consensus/absorption：化简 DNF/CNF。

题库 ID `5641` 的抽取答案存在公式链不一致风险，应从原公式重新转换，不根据候选 CNF 倒推。

## 8. Horn 与 2-CNF

- Horn CNF：每 clause 至多一个 positive literal，可 forward chaining 线性求 SAT/least model。
- 2-CNF：每 clause 至多两个 literals，建 implication graph，变量与否定在同 SCC 时 unsat。
- 一般 3-SAT 为 NP-complete。

## 9. 常见错误

- CNF 与 principal CNF 混淆。
- 分配律方向错误。
- implication 未先消除。
- minterm/maxterm 的符号按真值行写反。
- Tseitin equisatisfiable 被称等价。
- 化简删除了影响 model projection 的 clauses。

## 10. Agent Router

```text
小公式求主范式 -> truth rows/minterms/maxterms
要求等价 CNF -> NNF + distribution
大公式给 SAT -> Tseitin
Horn -> forward chaining
2-CNF -> implication graph SCC
一般 CNF -> DPLL/CDCL/resolution
```

## 11. 验证协议

- 小变量枚举检查原式与等价范式逐行相同。
- principal form 每项/每 clause 包含全部变量。
- Tseitin 通过 existential projection 检查 satisfiability 对应。
- 输出 clauses 使用固定 literal notation，防止 negation scope 丢失。

## 12. 四种范式任务的入口判定

```text
普通 CNF/DNF：每个 clause/term 不必含全部变量；
principal CNF/DNF：由全部假行/真行构造，每项含全部变量；
minimal CNF/DNF：在指定 cost 下寻找最小表示；
SAT encoding CNF：允许 auxiliary variables，通常只要求 equisatisfiable。
```

题目只写“化为 CNF”时优先给无辅助变量的 logically equivalent CNF。引入 Tseitin
变量前要说明任务已经切换为 SAT encoding。

## 13. 可审计的 CNF 转换流水线

以题库 ID `5345` 为例：

```text
F=(p∧(q→r))→s
 ≡ ¬(p∧(¬q∨r))∨s
 ≡ ¬p∨¬(¬q∨r)∨s
 ≡ ¬p∨(q∧¬r)∨s
 ≡ (¬p∨q∨s)∧(¬p∨¬r∨s).
```

最后一步是 `A∨(B∧C)≡(A∨B)∧(A∨C)`，其中
`A=¬p∨s,B=q,C=¬r`。每一步只应用一个规则，便于 Agent 定位 scope 错误。

## 14. Principal forms 的机械算法

题库 ID `5276`：`F=(p∧q)∨(¬p∧r)` 的真行是

```text
(p,q,r)=(1,1,1),(1,1,0),(0,1,1),(0,0,1).
```

因此 principal DNF 恰含四个 minterms。验证时应同时检查：

- 四项两两对应不同 assignment；
- 每项含 `p,q,r` 各一次；
- 原式每个真行都覆盖且无额外真行。

题库 ID `5724` 中 `p→q` 唯一假行为 `(1,0)`，故 principal CNF 只有 maxterm
`¬p∨q`。principal 不意味着必须有很多 clauses。

## 15. ID 5641 的错误化简检测

原式

```text
(p∨r)∧(q∨r)∧(¬p∨¬q∨r)
```

不能把最后的 `r` 直接删除。取 `p=q=r=1`：原式真，而候选
`(p∨r)∧(q∨r)∧(¬p∨¬q)` 假。删除 clause 中 literal 会使 clause 更强，不是一般
等价化简。

合法 subsumption 是：若已有更短 clause `C` 且 `C⊆D`，则删除较长的整个 clause
`D`；不是从 D 内任意删 literal。

## 16. Tseitin encoding 的局部模板

为 `z↔(a∧b)` 加入：

```text
(¬z∨a) ∧ (¬z∨b) ∧ (z∨¬a∨¬b).
```

为 `z↔(a∨b)` 加入：

```text
(z∨¬a) ∧ (z∨¬b) ∧ (¬z∨a∨b).
```

为 `z↔¬a` 加入 `(¬z∨¬a)∧(z∨a)`，最后加入 unit clause `(z_root)`。
每个 subformula 只引入一次 fresh variable，规模线性。验证是：给定原变量 assignment，
auxiliary variables 可按 subformula truth 唯一扩展；反之任何满足 encoding 且 root 为真的
assignment 投影后满足原式。

## 17. Prime implicant 与 prime implicate

- implicant `T` 满足 `T|=F`；prime implicant 不能再删除 literal。
- implicate `C` 满足 `F|=C`；prime implicate 不能再删除 literal。
- minimal DNF 从覆盖所有真点的 prime implicants 中选 cover。
- minimal CNF 对偶地从 prime implicates 中选 cover。

Karnaugh map 适合 4–6 个变量的人工最小化；Quine-McCluskey 可系统枚举；更大规模可
用 Espresso/MaxSAT。得到短公式后仍需 truth table、BDD 或 SAT equivalence check。

## 18. Horn CNF 的 least-model 推理

Horn clause 可写成

```text
a_1∧...∧a_k → b
```

或 goal clause `a_1∧...∧a_k→false`。从所有 positive facts 出发做 forward chaining，
每当 antecedents 全真便加入 head；到 fixpoint 后若触发 false 则 UNSAT，否则所得集合是
least model。

这不仅判 SAT，还给 canonical least model。普通 CNF 不具备该性质，不能沿用 Horn
forward chaining 宣称完备。

## 19. 2-CNF 的 implication graph

每个 clause `(a∨b)` 产生边 `¬a→b` 与 `¬b→a`。公式 UNSAT 当且仅当存在 variable x，
使 `x` 与 `¬x` 位于同一 strongly connected component。SAT assignment 可按 SCC condensation
的逆拓扑序构造。

unit clause `(a)` 可视为 `(a∨a)`，产生 `¬a→a`。不要漏掉 units 或误把一条 clause 只
转换成一条 implication。

## 20. Clause-level proof 与 formula-level equivalence

Resolution 产生的 resolvent 是 parent clauses 的 consequence；将 resolvent 加入 clause
set 保持 satisfiability，但用 resolvent 替换 parents 通常不等价。Variable elimination 需要
生成该变量正负出现 clauses 的全部非重言 resolvents，再删除 parents，才能保持对剩余
变量的 existential projection。

这一边界对 Agent 很重要：SAT preprocessing 的“可解性保持”不自动等于用户要求的
“原变量公式等价”。

## 21. 高难 Router

```text
要求主范式且变量少
  -> truth rows -> minterms/maxterms
要求人工等价 CNF/DNF
  -> eliminate arrows -> NNF -> directional distribution -> simplify
公式大且只交 SAT
  -> Tseitin -> DPLL/CDCL
Horn
  -> forward chaining + least model
2-CNF
  -> implication graph + SCC
要求真正最简
  -> prime implicants/implicates + cover optimization
怀疑化简错误
  -> SAT solve XOR 或找 distinguishing assignment
```

## 22. 完整验证协议

1. 解析原公式与结果的 variable set。
2. 无辅助变量时检查 `original XOR result` UNSAT。
3. principal form 检查每项 literal 完整性与真/假行一一对应。
4. Tseitin encoding 检查 fresh names、root unit 和双向定义 clauses。
5. 最小化 claim 除等价外还需给 cost 定义与 minimality 证据。
6. clause 输出统一为 literal sets，去重并删除 tautological clauses。
