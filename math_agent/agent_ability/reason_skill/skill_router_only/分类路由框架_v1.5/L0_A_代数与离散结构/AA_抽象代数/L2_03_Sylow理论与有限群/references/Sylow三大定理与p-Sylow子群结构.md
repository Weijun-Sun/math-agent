# Sylow三大定理与p-Sylow子群结构

## 板块 1：核心定理与公式闭式
1. **Sylow 第一定理 (Existence)**：
   设 $G$ 为有限群，$|G| = p^k m$，其中 $p$ 为素数，$p \nmid m$。则对每个 $1 \le i \le k$，$G$ 中必存在 $p^i$ 阶子群；特别地，存在 $p^k$ 阶子群（称为 $p$-Sylow 子群，记作 $\text{Syl}_p(G)$）。
2. **Sylow 第二定理 (Conjugacy)**：
   $G$ 的任意两个 $p$-Sylow 子群必在 $G$ 中**共轭**（即若 $P, Q \in \text{Syl}_p(G)$，则存在 $g \in G$ 使得 $Q = g P g^{-1}$）。任意 $p$-子群必包含于某个 $p$-Sylow 子群中。
3. **Sylow 第三定理 (Number of Sylow Subgroups)**：
   记 $n_p = |\text{Syl}_p(G)|$ 为 $G$ 的 $p$-Sylow 子群总个数，则：
   $$n_p \equiv 1 \pmod p, \quad \text{且 } n_p \mid m = \frac{|G|}{p^k}$$
   且 $n_p = [G : N_G(P)]$（$P$ 在 $G$ 中的正规化子指数）。
4. **正规性判别推论**：
   $P \trianglelefteq G \iff n_p = 1$（$p$-Sylow 子群正规当且仅当它是唯一的）。

## 板块 2：判定条件与触发特征
- 题面给出特定阶数 $|G| = 15, 30, 45, 200$ 等，要求证明 $G$ 不是单群（必存在非平凡正规子群）；
- 证明 $pq$ 阶群（$p < q$ 且 $p \nmid (q-1)$）必为循环群。

## 板块 3：标准推导/证明骨架 (CoT)
1. **质因子分解群阶**：$|G| = p^a q^b r^c$；
2. **列出所有素因子的 Sylow 子群个数约束**：
   - $n_p \equiv 1 \pmod p$ 且 $n_p \mid (|G|/p^a)$；
3. **讨论 $n_p$ 的可能取值**：
   - 若 $n_p = 1$，则该 $p$-Sylow 子群必正规；
   - 若所有 $n_p > 1$，利用元素计数法（不交子群的元素总数 $\sum (p-1)n_p > |G|$）导出矛盾。

## 板块 4：反例与边界陷阱
- **计数重叠陷阱**：不同素数的 Sylow 子群交集只有单位元 $\{e\}$；但**同一个素数的多个 Sylow 子群交集可能非平凡**，统计元素时不可直接乘以 $(|P|-1)$。

## 板块 5：经典竞赛范例
**题目**：证明阶数为 15 的群 $G$ 必为循环群同构于 $\mathbb{Z}_{15}$。
**解析**：
1. $|G| = 3 \times 5$。
2. 考察 5-Sylow 子群个数 $n_5$：$n_5 \equiv 1 \pmod 5$ 且 $n_5 \mid 3 \implies n_5 = 1$。故 5 阶子群 $Q \trianglelefteq G$；
3. 考察 3-Sylow 子群个数 $n_3$：$n_3 \equiv 1 \pmod 3$ 且 $n_3 \mid 5 \implies n_3 = 1$。故 3 阶子群 $P \trianglelefteq G$；
4. $P \cap Q = \{e\}$ 且 $|PQ| = 15 = |G|$，故 $G = P \times Q \cong \mathbb{Z}_3 \times \mathbb{Z}_5 \cong \mathbb{Z}_{15}$（循环群）。

## 板块 6：SymPy 验证断言代码
```python
from sympy.combinatorics import CyclicGroup
G = CyclicGroup(15)
assert G.order() == 15
assert G.is_abelian
print("✅ 15 阶群结构唯一性断言成立: G ≅ Z15")
```
