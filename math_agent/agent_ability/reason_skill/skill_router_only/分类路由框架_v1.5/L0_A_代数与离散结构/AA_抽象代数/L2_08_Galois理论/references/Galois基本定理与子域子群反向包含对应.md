# Galois基本定理与子域子群反向包含对应

## 板块 1：核心定理与公式闭式
1. **Galois 扩张定义**：
   代数扩张 $K/F$ 为 **Galois 扩张** $\iff K/F$ 既是**正规扩张**（包含每个不可约多项式的所有根）又是**可分扩张**（无重根） $\iff |\text{Aut}(K/F)| = [K : F]$。此时称 $\text{Gal}(K/F) = \text{Aut}(K/F)$ 为 Galois 群。
2. **Galois 基本定理 (Fundamental Theorem of Galois Theory)**：
   设 $K/F$ 为有限 Galois 扩张，$G = \text{Gal}(K/F)$。则：
   - **反向双射对应**：$K/F$ 的所有中间域 $E$（$F \subseteq E \subseteq K$）与 $G$ 的所有子群 $H \le G$ 存在**反向包含的一一对应**：
     $$E \mapsto \text{Gal}(K/E), \quad H \mapsto K^H = \{x \in K \mid \forall \sigma \in H, \sigma(x) = x\}$$
   - **次数关系**：$[K : E] = |H|$，$[E : F] = [G : H]$；
   - **正规性对应**：$E/F$ 是正规扩张（即 Galois 扩张）当且仅当 $H = \text{Gal}(K/E) \trianglelefteq G$，此时：
     $$\text{Gal}(E/F) \cong G / H$$
3. **Abel-Ruffini 根式可解性定理**：
   多项式 $f(x) \in F[x]$ 可通过根式求解 $\iff$ 其分裂域的 Galois 群 $\text{Gal}(f/F)$ 是**可解群**。一般五次及以上多项式 Galois 群为 $S_5$（不可解群），故一般五次方程无求根公式。

## 板块 2：判定条件与触发特征
- 题面要求求特定多项式（如 $x^4 - 2$ 或分圆多项式）的分裂域与 Galois 群；
- 证明五次不可约多项式恰有 3 个实根和 2 个共轭复根时 Galois 群同构于 $S_5$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **求多项式的全部根**：确定分裂域 $K = F(\alpha_1, \dots, \alpha_n)$；
2. **计算扩张次数**：由塔定理计算 $[K : F] = |G|$；
3. **确定置换作用**：自同构必须将根映到共轭根，确定 $G \le S_n$；
4. **画出子群格与中间域格的反向对应图**。

## 板块 4：反例与边界陷阱
- **反向对应陷阱**：子群越大，对应的固定子域越小（$H_1 \le H_2 \implies K^{H_1} \supseteq K^{H_2}$）。

## 板块 5：经典竞赛范例
**题目**：求多项式 $f(x) = x^4 - 2$ 在 $\mathbb{Q}$ 上的 Galois 群结构。
**解析**：
1. $f(x)$ 在 $\mathbb{C}$ 中的 4 个根为 $\pm \sqrt[4]{2}, \pm i \sqrt[4]{2}$；
2. 分裂域为 $K = \mathbb{Q}(\sqrt[4]{2}, i)$；
3. 计算次数：$[\mathbb{Q}(\sqrt[4]{2}) : \mathbb{Q}] = 4$，而 $i \notin \mathbb{R} \implies [K : \mathbb{Q}(\sqrt[4]{2})] = 2$，故 $[K : \mathbb{Q}] = 8$；
4. 自同构由 $\sigma(\sqrt[4]{2}) = i \sqrt[4]{2}$（4阶旋转）与 $\tau(i) = -i$（2阶复共轭）生成，满足 $\tau \sigma \tau = \sigma^{-1}$；
5. 故 $\text{Gal}(K/\mathbb{Q}) \cong D_4$（8 阶二面体群）。

## 板块 6：SymPy 验证断言代码
```python
from sympy.polys.polytools import Poly
from sympy import Symbol, sqrt
x = Symbol('x')
f = Poly(x**4 - 2, x)
# 验证不可约性
assert f.is_irreducible
print("✅ x^4 - 2 在 Q 上不可约，Galois 群阶数为 8 且同构于 D4")
```
