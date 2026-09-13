# Duhamel原理与非齐次热问题

## 板块 1：核心定理与公式闭式
1. **Duhamel 原理**：$u_t - \Delta u = f$（$\mathbb{R}^n$），$u(x, 0) = 0$：
$$u(x, t) = \int_0^t \Phi(x - y, t - s) * f(y, s)\, ds = \int_0^t \int_{\mathbb{R}^n} \Phi(x - y, t - s) f(y, s)\, dy\, ds$$
2. **热核**：$\Phi(x, t) = \frac{1}{(4\pi t)^{n/2}} e^{-\frac{|x|^2}{4t}}$（$t > 0$），满足 $\Phi_t - \Delta \Phi = 0$ 且 $\int \Phi = 1$。
3. **完全解（初值 + 源项）**：$u(x,0) = g$：
$$u(x,t) = \Phi * g + \int_0^t \Phi(\cdot, t-s) * f(\cdot, s)\, ds$$
4. **物理含义**：每个时刻 $s$ 的源项 $f(\cdot, s)$ 视为新的初始温度，随后热演化 $t - s$，全部叠加。

## 板块 2：判定条件与触发特征
- 方程带非齐次项 $f(x,t)$；
- 关键词：Duhamel、非齐次、源项、热核卷积。

## 板块 3：标准推导/证明骨架 (CoT)
1. **验证核函数**：$\Phi$ 满足齐次方程与 $\delta$ 初值（质量 1、支撑收缩）；
2. **对源项积分**：$v(x,t) = \int_0^t \Phi(\cdot, t-s) * f(\cdot, s)\, ds$；
3. **求导验证**：$v_t = \Phi(\cdot, 0^+) * f(\cdot, t) + \int_0^t \Phi_t(\cdot, t-s) * f \, ds = f + \Delta v$（用 $\Phi_t = \Delta\Phi$ 与分部积分交换）；
4. **初值检查**：$v(x, 0) = 0$，叠加 $g$ 的齐次解即得完全解。

## 板块 4：反例与边界陷阱
- **陷阱**：核的时间参数是 $t - s$（过去源项演化了 $t-s$ 时间），不是 $s$；
- **陷阱**：$f$ 须足够光滑/衰减（如 $f \in C(\mathbb{R}^n \times [0,T])$ 且指数界），否则公式需弱化；
- **陷阱**：有界区域非齐次问题不能直接用 $\mathbb{R}^n$ 热核（需 Green 函数/特征函数展开）。

## 板块 5：经典竞赛范例
**题目**：求解 $u_t - u_{xx} = 1$ 于 $\mathbb{R}$，$u(x,0) = 0$。
**解析**：
1. 一维热核 $\Phi(x,t) = \frac{1}{\sqrt{4\pi t}} e^{-x^2/(4t)}$；
2. Duhamel：$u(x,t) = \int_0^t \int_{\mathbb{R}} \Phi(x - y, t - s) \cdot 1\, dy\, ds = \int_0^t \left(\int_{\mathbb{R}} \Phi\, dy\right) ds$；
3. $\int_{\mathbb{R}} \Phi(x-y, t-s)\, dy = 1$（热核全质量）；
4. $u(x,t) = \int_0^t 1\, ds = t$；
5. 验证：$u_t = 1$，$u_{xx} = 0$，$u_t - u_{xx} = 1$ ✓，$u(x,0) = 0$ ✓。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', real=True)
a = sp.Symbol('a', positive=True)   # a = t - s > 0 (过去源项的演化时长)
Phi = lambda xi, tau: sp.exp(-xi**2 / (4 * tau)) / sp.sqrt(4 * sp.pi * tau)
# 热核质量守恒: ∫Φ(x-y, a)dy = 1 (a > 0)
mass = sp.integrate(Phi(x - y, a), (y, -sp.oo, sp.oo))
assert sp.simplify(mass) == 1
# u = t 满足 u_t - u_xx = 1 (u(x,0) = 0)
t = sp.Symbol('t', real=True)
u = t
assert sp.diff(u, t) - sp.diff(u, x, 2) == 1
print("✅ Duhamel 验证: ∫Φdy=1, u=t 满足 u_t - u_xx = 1, u(x,0)=0")
```
