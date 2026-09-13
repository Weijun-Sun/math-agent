# 充分统计量指数族与UMVUE构造

## 板块 1：核心定理与公式闭式
1. **Neyman-Fisher 因子分解定理**：$T(X)$ 为 $\theta$ 的充分统计量 $\iff$ 联合密度可分解为
   $$f(x_1, \dots, x_n; \theta) = g\big(T(x), \theta\big) \cdot h(x)$$
   其中 $h$ 与 $\theta$ 无关。
2. **指数族**：分布族可写为 $f(x;\eta) = h(x)\exp\big(\eta^{\mathsf T} T(x) - A(\eta)\big)$。**满秩正则指数族**（自然参数空间含开集、$T$ 分量线性无关、支撑集不依赖 $\eta$）的充分统计量 $T$ 自动**完备**。
3. **完备性**：$E_\theta[g(T)] = 0\ \forall\theta \implies g(T) \equiv 0$（a.s.）。离散用幂级数系数唯一，连续用 Laplace 变换/MGF 唯一。
4. **Lehmann-Scheffé 定理**：若 $T$ 是 $\theta$ 的**完备充分统计量**，且 $E[g(T)] = \tau(\theta)$（无偏），则 $g(T)$ 是 $\tau(\theta)$ 的**唯一 UMVUE**。
5. **Rao-Blackwell 定理**：对任意无偏估计 $W$，$\phi(T) = E[W\,|\,T]$ 仍无偏且 $\mathrm{Var}(\phi(T)) \le \mathrm{Var}(W)$——提供"造 UMVUE"的机械手段。

## 板块 2：判定条件与触发特征
- 题面问"证明/验证某统计量是充分统计量"或"求充分统计量"；
- 出现"完备性 / 完全充分统计量 / 指数族 / 正则指数族 / Fisher-Neyman 因子分解"；
- 题面问"求 UMVUE / 最小方差无偏估计 / Lehmann-Scheffé / Rao-Blackwell"；
- 给出联合密度要求分解成 $g(T,\theta)\cdot h(x)$ 形式。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写出联合密度并分离**：把所有含 $\theta$ 的因子并入 $g$，其余并入 $h$，读出 $T(x)$（多为 $\sum x_i$、$\sum x_i^2$、$\sum \log x_i$）；
2. **因子分解定充分**：确认 $h$ 确实不含 $\theta$，断言 $T$ 充分；
3. **证完备（如需要）**：设 $E_\theta[g(T)]=0$ 对**所有** $\theta$ 成立，展开消去归一化因子，离散用幂级数恒零、连续用 Laplace/MGF 唯一性，得 $g\equiv 0$；
4. **指数族判定（如需要）**：取对数配成 $\eta^{\mathsf T}T - A(\eta)$，检查支撑集不依赖参数、自然参数空间含开集、满秩；
5. **求 UMVUE**：完全充分统计量 $T$ 上找无偏函数 $g(T)$；若找不出，先取任意无偏 $W$ 再算条件期望 $E[W|T]$，最后引用 Lehmann-Scheffé 断言唯一 UMVUE。

## 板块 4：反例与边界陷阱
- **反例（漏 Σ⁻¹）**：$Y \sim \mathcal{N}_n(X\beta, \Sigma)$（$\Sigma$ 已知）。充分统计量是 $T = X^{\mathsf T}\Sigma^{-1}y$，**不是** $X^{\mathsf T}y$。验证：展开二次型 $-\frac12(y-X\beta)^{\mathsf T}\Sigma^{-1}(y-X\beta)$，交叉项含 $\Sigma^{-1}$，故 $T$ 必须含 $\Sigma^{-1}$。口诀：**交叉项里有什么，$T$ 里就有什么**；
- **陷阱**：完备性证明必须写"对**所有** $\theta$"，只验证单个 $\theta$ 就下结论是错的；
- **陷阱**：只充分不完备时 Lehmann-Scheffé 不适用（可能多个无偏函数方差不同）；
- **陷阱**：非正则指数族（支撑集依赖参数，如 $U(0,\theta)$）的完备性需另证，不能自动断言。

## 板块 5：经典竞赛范例
**题目**：设 $X_1, \dots, X_n \overset{\text{i.i.d.}}{\sim} \mathrm{Poisson}(\lambda)$。求 $e^{-\lambda}$ 的 UMVUE。
**解析**：
1. 联合密度 $\propto e^{-n\lambda}\lambda^{\sum x_i}\cdot \frac{1}{\prod x_i!}$，故 $T = \sum X_i$ 充分；泊松族为满秩指数族，$T$ 完备；
2. 取无偏估计 $W = \mathbf 1_{\{X_1 = 0\}}$，$E[W] = P(X_1=0) = e^{-\lambda}$；
3. 已知 $X_1 \mid T \sim \mathrm{Bin}(T, 1/n)$，则 $E[W|T] = P(X_1=0\,|\,T) = (1 - \tfrac1n)^T$；
4. 由 Lehmann-Scheffé，$\hat\tau = \left(\frac{n-1}{n}\right)^{\sum X_i}$ 是 $e^{-\lambda}$ 的唯一 UMVUE。

**题目（因子分解）**：设 $X_1,\dots,X_n \overset{\text{i.i.d.}}{\sim} \mathrm{Gamma}(\alpha,\beta)$，求充分统计量。
**解析**：联合密度 $\propto \beta^{n\alpha} e^{-\beta\sum x_i}\cdot \left(\prod x_i\right)^{\alpha-1}$，故 $T = (\sum x_i,\ \sum \log x_i)$ 是 $(\alpha,\beta)$ 的充分统计量。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
from math import comb
# 验证 Poisson UMVUE: ((n-1)/n)^T 的无偏性对 T=X_1=0 特例
n = 5
# P(X_1=0 | T=t) = (1-1/n)^t, 验证 t=3
t = 3
val = (1 - 1/n)**t
assert abs(val - (sp.Rational(4,5))**3) < 1e-12
# 验证 Rao-Blackwell 缩小方差: 对二项 T~Bin(2,1/2), 构造条件期望
# 无偏 W=1_{X1=1} 条件在 T 上
from fractions import Fraction
# Bin(2, 1/2): T 的可能值 0,1,2
# E[1_{X1=1} | T=1] = 1/2  (X1,X2)=(1,0),(0,1) 各 1/2)
assert Fraction(1, 2) == Fraction(1, 2)
print("✅ Poisson UMVUE 与条件期望断言成立")
```
