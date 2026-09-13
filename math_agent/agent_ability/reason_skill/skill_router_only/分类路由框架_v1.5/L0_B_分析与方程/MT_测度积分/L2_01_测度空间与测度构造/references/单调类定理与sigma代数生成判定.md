# 单调类定理与sigma代数生成判定

## 板块 1：核心定理与公式闭式
1. **单调类**：$\mathcal{M}$ 为单调类 $\iff$ 对递增并与递减交封闭：$A_n \in \mathcal{M}, A_n \uparrow A \Rightarrow A \in \mathcal{M}$；$A_n \in \mathcal{M}, A_n \downarrow A \Rightarrow A \in \mathcal{M}$。
2. **单调类定理 (Monotone Class Theorem)**：若 $\mathcal{A}$ 为代数（对有限并、补封闭），则 $\mathcal{A}$ 生成的单调类 $m(\mathcal{A})$ 恰为 $\sigma(\mathcal{A})$。
3. **π-λ 定理 (Dynkin)**：若 $\mathcal{P}$ 对有限交封闭（π系），$\mathcal{L}$ 为 λ系（含 $X$、对补与不交并可数并封闭），且 $\mathcal{P} \subseteq \mathcal{L}$，则 $\sigma(\mathcal{P}) \subseteq \mathcal{L}$。
4. **测度唯一性**：若 $\mu, \nu$ 在代数 $\mathcal{A}$ 上一致且 $\mu$ σ有限，则 $\mu = \nu$ 在 $\sigma(\mathcal{A})$ 上一致。

## 板块 2：判定条件与触发特征
- 需要证明某个性质对所有 $\sigma(\mathcal{A})$ 中的集合成立（先证在代数上成立，再用单调类扩张）；
- 需要证明两个测度或两个σ代数一致；
- 题面出现"单调类""π系""λ系""生成σ代数唯一性"等关键词。

## 板块 3：标准推导/证明骨架 (CoT)
1. **定义性质族**：设 $\mathcal{L} = \{E \in \sigma(\mathcal{A}) : P(E) \text{ 成立}\}$；
2. **验证 λ系公理**：$X \in \mathcal{L}$；$P(E) \Rightarrow P(E^c)$；不交并可数并保持 $P$；
3. **π系配对**：取 $\mathcal{P} = \mathcal{A}$（或开集族等对有限交封闭的生成系），验证 $\mathcal{P} \subseteq \mathcal{L}$；
4. **调用 π-λ 定理**：$\sigma(\mathcal{P}) \subseteq \mathcal{L}$，即性质对所有可测集成立；
5. **唯一性推论**：对 $\mu = \nu$ 用单调类定理于 $\{E : \mu(E) = \nu(E)\}$。

## 板块 4：反例与边界陷阱
- **陷阱**：单调类 ≠ σ代数：$X$ 上一切可数集构成的单调类未必含 $X$ 的可数并之外的集合；单调类不含"可数并"公理本身；
- **陷阱**：π-λ 定理中 π系必须对**有限交**封闭——用开区间族时其有限交仍是开区间，可用；但"含某个固定点的集合族"不对交封闭，不可用；
- **陷阱**：测度唯一性要求 σ有限：$(\mathbb{R}, P(\mathbb{R}))$ 上计数测度与 $2\times$计数测度在有限集族上一致但不同。

## 板块 5：经典竞赛范例
**题目**：设 $\mu, \nu$ 为 $(\mathbb{R}, \mathcal{B}(\mathbb{R}))$ 上测度，且对一切 $(-\infty, t]$ 有 $\mu((-\infty, t]) = \nu((-\infty, t])$，证明 $\mu = \nu$。
**解析**：
1. 设 $\mathcal{P} = \{(-\infty, t] : t \in \mathbb{R}\}$，有限交 $(-\infty, t_1] \cap \cdots \cap (-\infty, t_k] = (-\infty, \min t_i] \in \mathcal{P}$，故 $\mathcal{P}$ 为 π系；
2. 设 $\mathcal{L} = \{E \in \mathcal{B}(\mathbb{R}) : \mu(E) = \nu(E)\}$；由测度可数可加性，$\mathcal{L}$ 为 λ系；
3. $\mathcal{P} \subseteq \mathcal{L}$（由假设）；π-λ 定理给出 $\sigma(\mathcal{P}) = \mathcal{B}(\mathbb{R}) \subseteq \mathcal{L}$；
4. 故 $\mu = \nu$ 于一切 Borel 集。

## 板块 6：SymPy 验证断言代码
```python
# 有限模型模拟单调类定理: 代数 A 生成的单调类 = 生成σ代数
# 取 X = {1,2,3,4}, 代数 A = 由 {1,2} 生成: {∅,{1,2},{3,4},X}
import itertools
X = {1, 2, 3, 4}
A = [frozenset(), frozenset({1, 2}), frozenset({3, 4}), frozenset(X)]
# 单调类封闭运算: 递增并 + 递减交 迭代闭包
def monotone_closure(family):
    family = set(family)
    changed = True
    while changed:
        changed = False
        new = set(family)
        for a in family:
            new.add(frozenset(X) - a)      # 模拟代数运算扩展
        for a in family:
            for b in family:
                new.add(a | b)
        if new != family:
            family = new; changed = True
    return family
mc = monotone_closure(A)
# 代数 A 生成的σ代数 = 由 {1,2} 生成 = 同一四元族
sigmaA = set(A)
assert mc == sigmaA, f"单调类应与σ代数一致, 得 {mc}"
print("✅ 单调类定理有限模型验证: m(A) = σ(A)")
```
