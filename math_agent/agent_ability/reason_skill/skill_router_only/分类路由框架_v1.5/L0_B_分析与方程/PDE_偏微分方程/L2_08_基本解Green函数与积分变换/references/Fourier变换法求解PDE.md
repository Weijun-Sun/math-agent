# Fourier变换法求解PDE

## 板块 1：核心定理与公式闭式
1. **Fourier 变换**：$\hat{f}(\xi) = \int_{\mathbb{R}^n} f(x) e^{-2\pi i x \cdot \xi}\, dx$（或 $\frac{1}{\sqrt{2\pi}}\int f e^{-i\xi x}$ 变体，注意因子）。
2. **微分变乘法**：
$$\widehat{\partial_{x_i} f} = 2\pi i \xi_i \hat{f}, \quad \widehat{\Delta f} = -4\pi^2 |\xi|^2 \hat{f}$$
3. **卷积定理**：$\widehat{f * g} = \hat{f} \hat{g}$。
4. **热方程模板**：$u_t = \Delta u$，$u(x,0) = g$：
$$\hat{u}_t = -4\pi^2|\xi|^2 \hat{u}, \quad \hat{u}(\xi,t) = \hat{g}(\xi) e^{-4\pi^2|\xi|^2 t}$$
反变换得 $u = \Phi(\cdot, t) * g$（Gauss 热核）。
5. **Poisson 方程模板**：$-\Delta u = f$：$\hat{u}(\xi) = \frac{\hat{f}(\xi)}{4\pi^2|\xi|^2}$。

## 板块 2：判定条件与触发特征
- 无界区域 + 平移不变算子（常数系数）的方程；
- 关键词：Fourier 变换、卷积、热核、特征乘子。

## 板块 3：标准推导/证明骨架 (CoT)
1. **变换方程**：对空间变量做 Fourier 变换，偏导变代数因子；
2. **解 ODE/代数方程**：时间变量保留（热方程变 ODE，Poisson 变代数方程）；
3. **反变换**：利用已知逆变换表（Gauss 函数变换为 Gauss 函数）或卷积定理；
4. **结论**：写成卷积/积分形式并验证（可回到原方程检验）。

## 板块 4：反例与边界陷阱
- **陷阱**：变换定义中的因子（$2\pi$ 的位置）不同会导致公式系数不同——须与所用定义一致；
- **陷阱**：$f$ 衰减不足时变换不存在（需 $L^1$ 或广义函数框架）；
- **陷阱**：Poisson 方程 $\hat{u} = \hat{f}/(4\pi^2|\xi|^2)$ 在 $\xi = 0$ 奇性——常数部分须单独处理（零频模态）。

## 板块 5：经典竞赛范例
**题目**：用 Fourier 变换求 $\mathbb{R}$ 上热方程 $u_t = u_{xx}$，$u(x,0) = g(x)$ 的解。
**解析**：
1. 空间变换：$\hat{u}_t = -4\pi^2\xi^2 \hat{u}$；
2. 解 ODE：$\hat{u}(\xi,t) = \hat{g}(\xi) e^{-4\pi^2\xi^2 t}$；
3. 反变换：$e^{-4\pi^2\xi^2 t}$ 的逆变换是 $\frac{1}{\sqrt{4\pi t}}e^{-x^2/(4t)} = \Phi(x,t)$；
4. 卷积定理：$u(x,t) = \Phi(\cdot,t) * g$——与基本解公式一致。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, t, xi = sp.symbols('x t xi', positive=True)
# 一维热核的 Fourier 变换: F[e^{-x²/(4t)}/√(4πt)] = e^{-4π²ξ²t}
# (使用定义 F[f](ξ) = ∫f(x)e^{-2πixξ}dx)
Phi = sp.exp(-x**2 / (4 * t)) / sp.sqrt(4 * sp.pi * t)
F_Phi = sp.integrate(Phi * sp.exp(-2 * sp.pi * sp.I * x * xi),
                     (x, -sp.oo, sp.oo), conds='none')
assert sp.simplify(F_Phi - sp.exp(-4 * sp.pi**2 * xi**2 * t)) == 0
print("✅ Fourier 变换验证: F[热核] = e^{-4π²ξ²t} (变换变乘法)")
```
