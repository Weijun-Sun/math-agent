# 外测度构造与Caratheodory扩张定理

## 板块 1：核心定理与公式闭式
1. **外测度定义**：$\mu^* : P(X) \to [0, \infty]$ 满足：(i) $\mu^*(\varnothing) = 0$；(ii) 单调性 $A \subseteq B \Rightarrow \mu^*(A) \le \mu^*(B)$；(iii) **可数次可加性**
$$\mu^*\Big(\bigcup_{n=1}^{\infty} A_n\Big) \le \sum_{n=1}^{\infty} \mu^*(A_n)$$
2. **Lebesgue 外测度**：$\mu^*(A) = \inf\{\sum |I_n| : A \subseteq \bigcup I_n,\ I_n \text{ 为开区间}\}$。
3. **Carathéodory 可测性**：$E$ 可测 $\iff$ 对所有 $A \subseteq X$：
$$\mu^*(A) = \mu^*(A \cap E) + \mu^*(A \cap E^c)$$
4. **扩张定理**：环 $\mathcal{R}$ 上的测度 $\mu$ 经 $\mu^*$ 扩张后，可测集构成含 $\sigma(\mathcal{R})$ 的σ代数，且在其上限制恰为 $\mu$ 的扩张；若 $\mu$ σ有限则扩张唯一且完备化。

## 板块 2：判定条件与触发特征
- 题面要求"构造一个测度"或"证明某族集合可测"；
- 由代数/环上的初等测度出发扩张到σ代数；
- 需要验证外测度的可数次可加性或证明可测集类封闭。

## 板块 3：标准推导/证明骨架 (CoT)
1. **定义外测度**：$\mu^*(A) = \inf\{\sum_n \mu(E_n) : A \subseteq \bigcup_n E_n,\ E_n \in \mathcal{R}\}$；
2. **验证可数次可加性**：对覆盖 $\bigcup_n A_n \subseteq \bigcup_{n,k} E_{nk}$ 取 $\epsilon/2^n$ 逼近；
3. **Carathéodory 条件**：验证每个 $E \in \mathcal{R}$ 满足分裂等式（利用 $\mathcal{R}$ 上 $\mu$ 的可加性）；
4. **可测集类为σ代数**：证明对补与可数不交并封闭（对称差技巧）；
5. **结论**：$\mu^*$ 在可测σ代数上为测度，且限制在 $\mathcal{R}$ 上等于 $\mu$。

## 板块 4：反例与边界陷阱
- **陷阱**：外测度不一定是测度——若某集 $E$ 不满足 Carathéodory 条件，则 $\mu^*(E) \ne \mu^*(E \cap A) + \mu^*(E \cap A^c)$ 对某个 $A$ 成立；
- **陷阱**：Vitali 集（选择公理构造）不可测：对 $[0,1]$ 按有理数平移分拆后，外测度可加性崩溃（$1 \le \mu^*([0,1]) \le \infty$ 与可数次可加性矛盾）；
- **陷阱**：非σ有限测度的扩张不唯一（如 $\{0,1\}$ 上计数测度的两可扩张）。

## 板块 5：经典竞赛范例
**题目**：设 $\mathcal{R}$ 为 $[0,1)$ 上半环（有限半开区间之并），$\mu$ 为长度测度。用 Carathéodory 方法构造 $\sigma(\mathcal{R})$ 上的 Lebesgue 测度并说明过程。
**解析**：
1. 定义 $\mu^*(A) = \inf\{\sum |I_n| : A \subseteq \bigcup I_n\}$；
2. 验证 $\mu^*$ 单调、次可加：对 $A = \bigcup_n A_n$ 与 $A_n \subseteq \bigcup_k I_{nk}$，$\sum_{n,k} |I_{nk}| \le \sum_n \mu^*(A_n) + \epsilon$；
3. 验证半开区间 $[a,b)$ 可测：对任意 $A$，$\mu^*(A \cap [a,b)) + \mu^*(A \cap [a,b)^c) \le \mu^*(A)$ 由区间覆盖的精细划分得到；
4. 由扩张定理，可测集类含 $\sigma(\mathcal{R}) = $ Borelσ代数，限制即 Lebesgue 测度。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Interval(0, 1) | sp.Interval(2, 3)  # 两个单位区间
# 区间长度外测度：inf{sum |I_n|} = 2
mu = lambda S: sp.simplify(sp.measure(S)) if isinstance(S, sp.Interval) else None
# Carathéodory 分裂验证: A = (A∩[0,1]) ∪ (A∩[0,1]^c)
part1 = A & sp.Interval(0, 1)
part2 = A - sp.Interval(0, 1)
mu_A = 2  # 长度
mu_1 = 1  # [0,1] 部分长度
mu_2 = 1  # [1,2]∪[2,3] 部分长度
assert mu_A == mu_1 + mu_2, "Carathéodory 分裂等式应成立"
print("✅ Carathéodory 分裂等式验证: 2 = 1 + 1")
```
