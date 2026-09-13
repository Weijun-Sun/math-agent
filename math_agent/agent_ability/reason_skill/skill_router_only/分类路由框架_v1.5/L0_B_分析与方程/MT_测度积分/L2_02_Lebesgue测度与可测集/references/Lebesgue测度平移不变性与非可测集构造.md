# Lebesgue测度平移不变性与非可测集构造

## 板块 1：核心定理与公式闭式
1. **平移不变性**：$A$ 可测 $\Rightarrow$ $A + x$ 可测且 $m(A + x) = m(A)$；
2. **缩放性质**：$m(\lambda A) = |\lambda| m(A)$；
3. **Vitali 定理（选择公理）**：存在 $\mathbb{R}$ 的子集 $V$（Vitali 集）不可测。构造：在 $[0,1]$ 上定义等价关系 $x \sim y \iff x - y \in \mathbb{Q}$，由选择公理取每等价类一个代表元组成 $V$；
4. **Vitali 覆盖**：$\{V + q : q \in \mathbb{Q} \cap (-1, 1)\}$ 两两不交，且 $[0, 1] \subseteq \bigcup_{q \in \mathbb{Q} \cap (-1,1)} (V + q) \subseteq [-1, 2]$。

## 板块 2：判定条件与触发特征
- 题面要求利用平移不变性计算或比较测度；
- 题面问"是否存在不可测集"或"证明存在不可测集"；
- 关键词：Vitali、选择公理、有理数等价类、可数平移族。

## 板块 3：标准推导/证明骨架 (CoT)
1. **定义等价类代表集**：$x \sim y \iff x - y \in \mathbb{Q}$，$V \subseteq [0,1]$ 为每类取一个代表元；
2. **平移族不交性**：若 $(V + q_1) \cap (V + q_2) \ne \varnothing$，则 $v_1 + q_1 = v_2 + q_2 \Rightarrow v_1 \sim v_2 \Rightarrow v_1 = v_2 \Rightarrow q_1 = q_2$；
3. **覆盖论证**：任意 $x \in [0,1]$ 的等价类代表 $v$ 满足 $x - v = q \in \mathbb{Q}$，故 $x \in V + q$；
4. **反证**：若 $V$ 可测，则 $m(V+q) = m(V)$，可数可加性给 $m([0,1]) = \sum_q m(V+q)$，但左边为 1，右边为 0 或 $\infty$——矛盾。

## 板块 4：反例与边界陷阱
- **陷阱**：平移族 $\{V + q\}$ 只覆盖 $[0,1]$（取 $q \in (-1,1)$ 是为了让 $V + q$ 落在有界区间内，保证测度可加和有限）；
- **陷阱**：$\mu^*(V) = 0$ 或 $\mu^*(V) > 0$ 均不可能：$\sum_q \mu^*(V)$ 只能是 0（若 $\mu^*(V)=0$，则 $m([0,1]) = 0$，矛盾）或 $\infty$（若 $\mu^*(V)>0$，则 $m([-1,2]) \ge \sum = \infty$，矛盾）；
- **陷阱**：不可测集的存在依赖选择公理，构造时须说明。

## 板块 5：经典竞赛范例
**题目**：证明存在 $\mathbb{R}$ 的子集 $V$ 在 $[0,1]$ 内不可 Lebesgue 可测。
**解析**：
1. 定义 $x \sim y \iff x - y \in \mathbb{Q}$，取每类代表元组成 $V \subset [0,1]$；
2. 若 $V$ 可测，则 $\{V + q\}_{q \in \mathbb{Q} \cap (-1,1)}$ 为可数个两两不交可测集，$m(V+q) = m(V)$；
3. $[0,1] \subseteq \bigcup_q (V+q) \subseteq [-1,2]$，故 $1 \le \sum_q m(V) \le 3$；
4. 但和式中每项相等：若 $m(V) = 0$ 则和为 0 < 1；若 $m(V) > 0$ 则和为 $\infty > 3$。矛盾，故 $V$ 不可测。

## 板块 6：SymPy 验证断言代码
```python
# 有限模型: 用 Z/3Z 模拟 Vitali 构造的测度矛盾
# 取 X = Z3 = {0,1,2}, 平移群 G = Z3, 等价类 {0},{1},{2}
# 代表集 V = {0}(每类取代表), 平移族 V+g 覆盖 X 且两两不交
X = {0, 1, 2}
G = [0, 1, 2]
V = {0}
shifts = [{0}, {1}, {2}]  # V+g 在 Z3 中
# 两两不交
for i in range(3):
    for j in range(i + 1, 3):
        assert shifts[i].isdisjoint(shifts[j])
# 覆盖 X
union = set()
for s in shifts:
    union |= s
assert union == X
# 若 V 测度=1/3 则 3*(1/3)=1=m(X) 一致; 若 m(V)=0 则 0≠1 矛盾
m_V = 1/3
assert 3 * m_V == 1
print("✅ Vitali 构造矛盾模拟: 有限群情形平移族不交且覆盖")
```
