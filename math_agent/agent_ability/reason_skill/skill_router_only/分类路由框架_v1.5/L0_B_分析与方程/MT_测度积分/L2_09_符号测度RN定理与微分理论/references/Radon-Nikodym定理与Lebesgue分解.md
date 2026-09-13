# Radon-Nikodym定理与Lebesgue分解

## 板块 1：核心定理与公式闭式
1. **绝对连续**：$\nu \ll \mu \iff \mu(A) = 0 \Rightarrow \nu(A) = 0$。
2. **Radon-Nikodym 定理**：$\mu$ σ有限、$\nu$ σ有限、$\nu \ll \mu$，则存在 $\mu$-a.e. 唯一的可测函数 $f = \frac{d\nu}{d\mu} \ge 0$ 使
$$\nu(A) = \int_A f\, d\mu \quad \forall A \in \mathcal{M}$$
3. **Lebesgue 分解定理**：$\mu, \nu$ σ有限，则 $\nu = \nu_{ac} + \nu_s$ 唯一分解，$\nu_{ac} \ll \mu$，$\nu_s \perp \mu$。
4. **链式法则**：$\nu \ll \mu \ll \lambda \Rightarrow \frac{d\nu}{d\lambda} = \frac{d\nu}{d\mu} \cdot \frac{d\mu}{d\lambda}$（$\lambda$-a.e.）。
5. **互异测度密度商**：$\mu, \nu$ 有密度 $g, h$（对 $\lambda$），则 $\frac{d\nu}{d\mu} = \frac{h}{g}$ 于 $\{g > 0\}$。

## 板块 2：判定条件与触发特征
- 题面要求证明 $\nu \ll \mu$ 或构造密度函数；
- 需要把符号测度分解为绝对连续与奇异部分；
- 关键词：RN 定理、绝对连续、Lebesgue 分解、密度、奇异。

## 板块 3：标准推导/证明骨架 (CoT)
1. **绝对连续判定**：检验 $\mu(A) = 0 \Rightarrow \nu(A) = 0$；
2. **构造密度（L² 途径）**：若 $\nu \ll \mu$ 且 $\nu(X) < \infty$，考虑 $f \mapsto \int f\, d\nu$ 于 $L^2(\mu)$ 上（Riesz 表示）得 $g \in L^2$：$\nu(A) = \int_A g\, d\mu$；
3. **σ有限化**：$X = \bigcup X_n$，$\mu(X_n) < \infty$，在各 $X_n$ 上构造密度再拼接（单调类验证拼接一致）；
4. **Lebesgue 分解**：对 $\lambda = \mu + \nu$ 用 RN 定理：$\nu \ll \lambda$，$d\nu/d\lambda = f$，取 $\nu_{ac}(A) = \int_A f \mathbf{1}_{\{f < \infty\}} d\lambda$ 等；或用 $\nu$ 的 $\mu$-奇异部分按"最粗糙密度"构造。

## 板块 4：反例与边界陷阱
- **陷阱**：$\nu \ll \mu$ 中 $\mu$ 必须 σ有限（RN 定理前提），无限测度下可能失败（$\mathbb{R}$ 上计数测度与 Lebesgue 测度：计数 $\ll$ 计数自身平凡，但 Lebesgue $\not\ll$ 计数需讨论）；
- **陷阱**：密度 $f$ 是 $\mu$-a.e. 唯一，不是逐点唯一；
- **陷阱**：$\nu_s \perp \mu$ 的奇异部分：存在零测 $\mu$ 集承载全部 $\nu_s$（如 Cantor 分布与 Lebesgue 测度互异）。

## 板块 5：经典竞赛范例
**题目**：设 $\mu, \nu$ σ有限，证明存在唯一分解 $\nu = \nu_{ac} + \nu_s$，$\nu_{ac} \ll \mu$，$\nu_s \perp \mu$。
**解析**：
1. 令 $\lambda = \mu + \nu$，$\nu \ll \lambda$，由 RN 定理存在 $f = d\nu/d\lambda \ge 0$；
2. 定义 $\nu_{ac}(A) = \int_A f\, d\mu$？——不成立（$f$ 是 $\lambda$ 密度，非 $\mu$ 密度）。正确做法：
   - 令 $\nu_{ac}(A) = \int_A f \, d\mu$ 需 $\nu_{ac} \ll \mu$；
   - 令 $Z = \{f = \infty\}$？——$\lambda(Z) = 0$；
3. 标准证法：取 $\nu_{ac}(A) = \int_A g\, d\mu$，其中 $g = \frac{d\nu}{d\lambda}\cdot\frac{d\lambda}{d\mu}$ 在 $\frac{d\lambda}{d\mu} > 0$ 处定义；
4. 令 $\nu_s = \nu - \nu_{ac}$，验证 $\nu_s \perp \mu$（$\nu_s$ 集中在 $\{\frac{d\lambda}{d\mu} = 0\}$ 之外无 $\mu$-测度部分）；
5. 唯一性：若 $\nu = \nu_{ac}' + \nu_s'$ 另一分解，则 $\nu_{ac} - \nu_{ac}' = \nu_s' - \nu_s$ 同时 $\ll \mu$ 且 $\perp \mu$，必为零测度。

## 板块 6：SymPy 验证断言代码
```python
# 数值验证: μ,ν 有密度 g,h (对 Lebesgue), dν/dμ = h/g
import sympy as sp
x = sp.Symbol('x', positive=True)
g = x + 1          # dμ/dx
h = x**2 + 1       # dν/dx
ratio = sp.simplify(h / g)   # dν/dμ
# 验证 ν(A) = ∫_A ratio dμ = ∫_A h dx
A = (0, 1)
lhs = sp.integrate(ratio * g, (x, 0, 1))
rhs = sp.integrate(h, (x, 0, 1))
assert sp.simplify(lhs - rhs) == 0
print("✅ RN 密度商验证: ν(A) = ∫_A (h/g) dμ = ∫_A h dx")
```
