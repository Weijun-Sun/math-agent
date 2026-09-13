# Fredholm理论与二择一

## 板块 1：核心定理与公式闭式
1. **Fredholm 二择一**：设 $X$ 为 Banach 空间，$T : X \to X$ 为紧算子。则方程 $x - Tx = y$ 满足：要么对每个 $y$ 有唯一解，要么齐次方程 $x - Tx = 0$ 有非零解（两种情况互斥穷尽）。
2. **$I - T$ 的结构**：$T$ 紧 $\Longrightarrow$ $\ker(I - T)$ 有限维、$\mathrm{Ran}(I - T)$ 闭，且指标为 0：
   $$\dim \ker(I - T) = \mathrm{codim}\, \mathrm{Ran}(I - T)$$
   由指标 0，$\ker(I-T) = \{0\} \Longleftrightarrow \mathrm{Ran}(I-T) = X$。
3. **Riesz 引理**：设 $Y$ 为赋范空间 $X$ 的真闭子空间，则存在 $\|x\| = 1$ 使 $\mathrm{dist}(x, Y) > 1/2$。推论：无穷维空间闭单位球不紧。
4. **核有限维的证明工具**：$\ker(I - T)$ 若无限维，取标准单位化的两两远离序列 $\{x_n\}$（Riesz 引理递归构造）；$(I - T)x_n = 0 \Longrightarrow Tx_n = x_n$；$\{x_n\}$ 有界，$T$ 紧 $\Longrightarrow \{Tx_n\} = \{x_n\}$ 有收敛子列，与"两两远离"矛盾。
5. **应用（积分方程）**：$u - \lambda \int_0^1 K(x, y)u(y)\,dy = f$，$T$ 为连续核紧算子；$\lambda$ 非特征值（$1/\lambda \notin \sigma_p(T)$）$\Longrightarrow$ 唯一解；$\lambda$ 为特征值 $\Longrightarrow$ 可解性条件 $f \perp \ker(I - \lambda T)^*$。

## 板块 2：判定条件与触发特征
- 紧算子 $T$ 的方程 $x - Tx = y$ 可解性问题（"要么唯一解、要么齐次有非零解"）；
- 证明 Fredholm 二择一/紧算子谱理论；
- 积分方程 $u - \lambda\int K u = f$ 的可解性（$\lambda$ 与特征值关系）；
- 涉及 $\ker(I - T)$ 有限维、$\mathrm{Ran}(I - T)$ 闭、指标 0 的论证；
- 用 Riesz 引理证明"无限维空间中单位球不紧"。

## 板块 3：标准推导/证明骨架 (CoT)
1. **完整证明（Riesz 引理 + 核有限维 + 指标 0）**：
   - **Step Riesz 引理先行**：陈述：真闭子空间存在 $\|x\|=1$ 远离它（$\mathrm{dist} > 1/2$）；
   - **Step 核有限维**：反设 $\ker(I - T)$ 无限维，Riesz 引理递归取 $\{x_n\}$（$\|x_n\| = 1$，$\|x_n - x_m\| > 1/2$）；$(I - T)x_n = 0 \Longrightarrow Tx_n = x_n$；$T$ 紧 $\Longrightarrow \{x_n\}$ 有收敛子列，与两两远离矛盾 $\Longrightarrow \dim \ker(I - T) < \infty$；
   - **Step 值域闭 + 指标 0**：$\mathrm{Ran}(I - T)$ 闭（用核有限维 + 投影论证，Riesz-Schauder 理论）；指标 0：$\dim \ker = \mathrm{codim}\,\mathrm{Ran}$；
   - **Step 二择一**：$\ker(I - T) = \{0\}$ $\xrightarrow{\text{指标0}}$ $\mathrm{codim}\,\mathrm{Ran} = 0$ $\Longrightarrow \mathrm{Ran} = X$ $\Longrightarrow$ $I - T$ 双射 $\Longrightarrow$ 每 $y$ 唯一解；$\ker \ne \{0\}$ $\Longrightarrow$ 齐次非零解。互斥穷尽。
2. **积分方程应用**：$T$ 紧（连续核）$\to$ Fredholm：$\lambda$ 非特征值 $\to$ 唯一解；$\lambda$ 特征值 $\to$ 用正交条件 $f \perp \ker(I - \lambda T)^*$ 给可解条件。

## 板块 4：反例与边界陷阱
- **二择一依赖紧性**：$T$ 非紧时二择一不成立（一般算子的核可无限维、值域可不闭）；
- **指标 0 是二择一的根源**：$\dim \ker = \mathrm{codim}\,\mathrm{Ran}$ 使"核零 $\Longleftrightarrow$ 满射"成立；漏掉指标 0 则二择一的逻辑断裂；
- **Riesz 引理是核有限维的武器**：两两远离序列在紧算子作用下不能有收敛子列，这是矛盾构造的核心；
- **值域闭的论证不能省略**：$\mathrm{Ran}(I - T)$ 闭是"指标"有意义的条件，也是解空间的完备性前提；
- **特征值处的可解条件**：$\lambda$ 为特征值时方程不一定可解，需 $f$ 正交于伴随核；写"总有解"错误。

## 板块 5：经典竞赛范例
**题目**：设 $X$ 为 Banach 空间，$T : X \to X$ 为紧算子。证明对 $y \in X$，方程 $x - Tx = y$ 要么对每个 $y$ 有唯一解，要么齐次方程 $x - Tx = 0$ 有非零解。
**解析**：
1. 由 Riesz 引理（真闭子空间存在 $\|x\| = 1$ 远离它），可证 $\ker(I - T)$ 有限维：若无限维，递归取两两远离的单位序列 $\{x_n\}$；$(I - T)x_n = 0$ 给 $Tx_n = x_n$，$T$ 紧 $\Longrightarrow \{x_n\}$ 有收敛子列，与两两远离矛盾；
2. $\mathrm{Ran}(I - T)$ 闭（Riesz-Schauder 理论），且指标 0：$\dim \ker(I - T) = \mathrm{codim}\,\mathrm{Ran}(I - T)$；
3. 若 $\ker(I - T) = \{0\}$：指标 0 $\Longrightarrow \mathrm{codim}\,\mathrm{Ran}(I - T) = 0 \Longrightarrow \mathrm{Ran}(I - T) = X$ $\Longrightarrow$ $I - T$ 双射 $\Longrightarrow$ 每个 $y$ 有唯一解；
4. 若 $\ker(I - T) \ne \{0\}$：存在 $0 \ne x$ 使 $x - Tx = 0$，齐次方程有非零解；
5. 两种情况互斥（解的唯一性与非零解不能同时）且穷尽，Fredholm 二择一成立。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 1) Fredholm 二择一的有限维类比：M = I - A（A 矩阵），二择一 = det(M) 判据
#    det(M) ≠ 0 ⟺ 对每个 y 唯一解；det(M) = 0 ⟺ 齐次有非零解
A = sp.Matrix([[0, 1], [0, 0]])        # 幂零（紧算子类比）
M = sp.eye(2) - A
assert M.det() == 1                    # 唯一解情形：det(I - A) ≠ 0
y = sp.Matrix([3, 4])
x = M.inv() * y                        # 唯一解 x = (I-A)^-1 y
assert sp.simplify(M * x - y) == sp.zeros(2, 1)
# 齐次解唯一（核为 0）
assert M.nullspace() == []
# 2) 二择一"非零解"情形：A' 使 I - A' 奇异（但非零）
A2 = sp.Matrix([[1, 0], [0, 0]])       # 使 I - A2 = diag(0,1) 奇异
M2 = sp.eye(2) - A2
assert M2.det() == 0
ns = M2.nullspace()
assert len(ns) == 1 and ns[0] != sp.zeros(2, 1)   # 齐次非零解存在
print("核:", ns, "⟹ 齐次方程有非零解")
# 3) Riesz 引理有限维类比：真闭子空间有单位向量远离
#    Y = span{e1} ⊂ R^2，取 x = (0,1)，dist(x, Y) = 1 > 1/2
x0 = sp.Matrix([0, 1]); e1 = sp.Matrix([1, 0])
d = (x0 - (x0.T * e1)[0] * e1).norm()
assert float(d) > 0.5 and float(x0.norm()) == 1.0
print("✅ Fredholm 二择一 det 判据、齐次非零解、Riesz 引理远离向量 断言成立")
