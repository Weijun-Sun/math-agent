# Poisson积分公式与Dirichlet问题

## 板块 1：核心定理与公式闭式
1. **球上 Dirichlet 问题**：$\Delta u = 0$ 于 $B(0,R)$，$u = g$ 于 $\partial B(0,R)$：
$$u(x) = \frac{R^2 - |x|^2}{n\alpha(n)R} \int_{\partial B(0,R)} \frac{g(y)}{|x - y|^n}\, dS(y)$$
2. **二维单位圆（极坐标）**：
$$u(r, \theta) = \frac{1}{2\pi} \int_0^{2\pi} \frac{R^2 - r^2}{R^2 - 2Rr\cos(\theta - \phi) + r^2} g(\phi)\, d\phi$$
3. **Poisson 核**：$K(x, y) = \frac{R^2 - |x|^2}{n\alpha(n)R |x-y|^n}$，满足 $\int_{\partial B} K = 1$ 与 $K > 0$。
4. **边界收敛**：$x \to x_0 \in \partial B$ 时 $u(x) \to g(x_0)$（$g$ 连续）。

## 板块 2：判定条件与触发特征
- 题面要求解球/圆上 Dirichlet 问题或利用 Poisson 公式；
- 关键词：Poisson 核、Dirichlet 问题、单位圆、调和延拓。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造候选**：$u(x) = \int_{\partial B} K(x,y) g(y)\, dS(y)$；
2. **验证调和**：Poisson 核 $K(x,y)$ 作为 $x$ 的函数（$x \ne y$）是调和的（对 $\frac{R^2 - |x|^2}{|x-y|^n}$ 直接计算或利用基本解表示）；
3. **验证边界值**：$K \ge 0$、$\int K = 1$，且 $|x - x_0|$ 小时 $K$ 集中于 $x_0$ 附近——$x \to x_0$ 时 $u(x) \to g(x_0)$；
4. **唯一性**：最大模原理保证解唯一。

## 板块 4：反例与边界陷阱
- **陷阱**：Poisson 公式只适用于球——一般区域用 Green 函数（PDE08）；
- **陷阱**：$g$ 连续时边界收敛逐点成立；$g$ 仅可测时只能几乎处处收敛（Fatou 定理）；
- **陷阱**：分母 $|x - y|^n$ 在 $n = 2$ 时是 $|x-y|^2$，公式系数 $\frac{R^2 - r^2}{2\pi R \cdot |x-y|^2}$ 勿与 3 维混淆。

## 板块 5：经典竞赛范例
**题目**：求单位圆上 Dirichlet 问题 $\Delta u = 0$，$u(1, \theta) = \cos^2\theta$ 的解 $u(0, 0)$。
**解析**：
1. 平均值性质（或 Poisson 公式取 $r = 0$）：$u(0,0) = \frac{1}{2\pi}\int_0^{2\pi} \cos^2\theta\, d\theta$；
2. $\int_0^{2\pi}\cos^2\theta\, d\theta = \pi$；
3. $u(0,0) = \frac{\pi}{2\pi} = \frac{1}{2}$；
4. 更直接：$\cos^2\theta = \frac{1 + \cos 2\theta}{2}$，调和延拓 $u(r,\theta) = \frac{1 + r^2\cos 2\theta}{2}$，$u(0,0) = 1/2$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', real=True)
th = sp.Symbol('theta', real=True)
# 平均值性质求 u(0,0): g = cos²θ
avg = sp.integrate(sp.cos(th)**2, (th, 0, 2 * sp.pi)) / (2 * sp.pi)
assert sp.simplify(avg) == sp.Rational(1, 2)
# 调和延拓验证: u(r,θ) = (1 + r²cos(2θ))/2 调和的极坐标表示
r = sp.Symbol('r', positive=True)
u = (1 + r**2 * sp.cos(2 * th)) / 2
# 极坐标 Laplacian: u_rr + u_r/r + u_θθ/r² = 0
lap = sp.simplify(sp.diff(u, r, 2) + sp.diff(u, r) / r + sp.diff(u, th, 2) / r**2)
assert lap == 0
print("✅ Poisson 公式验证: u(0,0) = 1/2, 延拓调和")
```
