# 符号测度与Hahn-Jordan分解

## 板块 1：核心定理与公式闭式
1. **符号测度定义**：$\nu: \mathcal{M} \to (-\infty, \infty]$（或 $[-\infty, \infty)$ 固定一端）满足可数可加性 $\nu(\bigcup E_n) = \sum \nu(E_n)$ 对不交并成立，且至多取一个 $\infty$ 或 $-\infty$。
2. **正集/负集/零集**：$P$ 正集 $\iff$ 所有 $E \subseteq P$ 有 $\nu(E) \ge 0$；$N$ 负集对称。
3. **Hahn 分解定理**：存在正集 $P$ 与负集 $N = P^c$ 使 $X = P \cup N$；分解本质唯一（两组分解差零集）。
4. **Jordan 分解**：$\nu = \nu^+ - \nu^-$，其中 $\nu^+(E) = \nu(E \cap P)$，$\nu^-(E) = -\nu(E \cap N)$，且 $\nu^+, \nu^-$ 为正测度。

## 板块 2：判定条件与触发特征
- 题面给出符号测度要求分解或判定某集为正/负集；
- 需要构造 Hahn 分解（用 $\alpha = \sup\{\nu(E) : E \text{ 为正集}\}$ 技巧）；
- 关键词：符号测度、正集、负集、Hahn、Jordan。

## 板块 3：标准推导/证明骨架 (CoT)
1. **正集存在性**：设 $\alpha = \sup\{\nu(E)\}$ 于所有正集 $E$，取正集列 $E_n$ 使 $\nu(E_n) \to \alpha$，令 $P_0 = \bigcup E_n$；
2. **补集为负集**：反证——若 $P_0^c$ 含 $\nu(B) > 0$ 的可测集 $B$，则 $B$ 有正测度子集与 $P_0$ 无交可推出 $\nu$ 可继续增大，矛盾；
3. **Jordan 分解**：$\nu^\pm$ 由 Hahn 分解 $P, N$ 定义，直接验证可加性；
4. **本质唯一性**：两组分解差集均为零集（对两组分解的交集论证）。

## 板块 4：反例与边界陷阱
- **陷阱**：Hahn 分解不唯一：$\nu = \delta_0$ 于 $\mathbb{R}$ 上，$P$ 可取 $\{0\}$ 或 $\{0\} \cup A$（$A$ 任意零测集）；
- **陷阱**：符号测度不能同时取 $\pm\infty$（可数可加性会崩坏）；
- **陷阱**：正集不必是"测度为 0 的集合的并"——零测集既不正也不负但可从任意分解中忽略。

## 板块 5：经典竞赛范例
**题目**：设 $\nu$ 为 $\sigma$ 有限符号测度，证明存在正集 $P$ 与负集 $N$ 使 $X = P \cup N$（Hahn 分解）。
**解析**：
1. 令 $\alpha = \sup\{\nu(E) : E \text{ 正集}\}$，取正集 $E_n$ 使 $\nu(E_n) > \alpha - 1/n$，$P_0 = \bigcup_n E_n$；
2. 若 $P_0^c$ 不是负集，存在 $B \subseteq P_0^c$ 使 $\nu(B) > 0$；取其中 $\nu$ 值最大的子集 $B'$（递推构造），$\nu(B') > 0$ 且 $B'$ 的任意子集 $\nu \ge 0$？——否则可分出一块更正的；
3. 用"分裂引理"：任何 $\nu(B) > 0$ 的 $B$ 含正测度子集 $C$ 使 $\nu(C) > 0$ 且 $C$ 正集；
4. $P = P_0 \cup (\text{所有正测度碎片})$，$N = X \setminus P$ 为负集；分解完成。

## 板块 6：SymPy 验证断言代码
```python
# 有限模型: X = {a,b,c}, ν = 2δ_a - 3δ_b + 0·δ_c (符号测度)
# 正集 P = {a,c}, 负集 N = {b}; 验证 Jordan 分解 ν = ν⁺ - ν⁻
X = {'a', 'b', 'c'}
nu = {'a': 2, 'b': -3, 'c': 0}
P = {'a', 'c'}          # 正集: ν(E∩P) >= 0 对一切 E
N = {'b'}               # 负集
for E in [set(), {'a'}, {'b'}, {'c'}, {'a', 'b'}, {'b', 'c'}, {'a', 'c'}, X]:
    assert sum(nu[x] for x in E & P) >= 0   # 正集定义
    assert sum(nu[x] for x in E & N) <= 0   # 负集定义
nu_plus = {'a': 2, 'b': 0, 'c': 0}
nu_minus = {'a': 0, 'b': 3, 'c': 0}
assert all(nu[x] == nu_plus[x] - nu_minus[x] for x in X)
print("✅ Hahn/Jordan 分解有限模型验证通过")
```
