# 基本解与Green函数方法

## 板块 1：核心定理与公式闭式
1. **Laplace 基本解**（$\Delta \Phi = \delta_0$）：
$$\Phi(x) = \begin{cases} -\frac{1}{2\pi}\ln|x|, & n = 2 \\ \frac{1}{n(n-2)\alpha(n)} \frac{1}{|x|^{n-2}}, & n \ge 3 \end{cases}$$
2. **Newton 势**：$-\Delta u = f$ 于 $\mathbb{R}^n$（$f$ 紧支撑有界）的解：
$$u(x) = \int_{\mathbb{R}^n} \Phi(x - y) f(y)\, dy$$
3. **Green 第二恒等式**：
$$\int_\Omega (u\Delta v - v\Delta u)\, dx = \int_{\partial\Omega} \left(u \frac{\partial v}{\partial n} - v \frac{\partial u}{\partial n}\right) dS$$
4. **Green 函数**：$G(x,y) = \Phi(x-y) + \phi^y(x)$，其中 $\phi^y$ 为调和修正使 $G(x,y) = 0$ 于 $\partial\Omega$（Dirichlet）；解：
$$u(x) = \int_\Omega G(x,y) f(y)\, dy - \int_{\partial\Omega} \frac{\partial G}{\partial n_y}(x,y) g(y)\, dS(y)$$

## 板块 2：判定条件与触发特征
- 题面要求用基本解/Green 函数表示 Poisson 方程的解；
- 关键词：基本解、Green 函数、Newton 势、积分表示。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写基本解**：选维数对应的 $\Phi$；
2. **验证 $\Delta\Phi = \delta$**：直接计算 $\Delta\Phi = 0$（$x \ne 0$）与球面通量 $\int_{\partial B_\epsilon}\partial_n \Phi\, dS = -1$；
3. **Newton 势**：$u = \Phi * f$，$\Delta u = f * \Delta\Phi = f$；
4. **有界区域**：加调和修正 $\phi^y$ 使边界条件满足，Green 恒等式给出积分表示。

## 板块 4：反例与边界陷阱
- **陷阱**：$n = 2$ 基本解对数型——$n \ge 3$ 公式代入 $n = 2$ 会失效（$n - 2 = 0$ 分母）；
- **陷阱**：Green 函数边界条件方向：Dirichlet 是 $G|_{\partial} = 0$ 与解公式中 $\frac{\partial G}{\partial n}$ 边界积分；
- **陷阱**：$\Phi$ 在原点奇点，分部积分须用 $\epsilon$ 球挖去（收敛主值论证）。

## 板块 5：经典竞赛范例
**题目**：用基本解求 $\mathbb{R}^3$ 上 $-\Delta u = \mathbf{1}_{B_1}$（单位球示性函数）的解在原点处的值。
**解析**：
1. $n = 3$：$\Phi(x) = \frac{1}{4\pi|x|}$；
2. $u(0) = \int \Phi(-y) f(y)\, dy = \int_{B_1} \frac{1}{4\pi|y|}\, dy$；
3. 球坐标：$\int_0^1 \int_{\partial B_r} \frac{1}{4\pi r}\, dS\, dr = \int_0^1 \frac{4\pi r^2}{4\pi r}\, dr = \int_0^1 r\, dr = \frac{1}{2}$；
4. $u(0) = \frac{1}{2}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
r = sp.Symbol('r', positive=True)
# n=3 球内积分: ∫_{B_1} 1/(4π|y|) dy = ∫_0^1 (4πr²)/(4πr) dr = 1/2
I = sp.integrate(4 * sp.pi * r**2 / (4 * sp.pi * r), (r, 0, 1))
assert I == sp.Rational(1, 2)
# 验证 Φ 调和于 x≠0 (n=3): Φ = 1/(4π|x|)
x, y, z = sp.symbols('x y z', real=True)
Phi = 1 / (4 * sp.pi * sp.sqrt(x**2 + y**2 + z**2))
lap = sp.simplify(sp.diff(Phi, x, 2) + sp.diff(Phi, y, 2) + sp.diff(Phi, z, 2))
assert lap == 0
print("✅ 基本解验证: ΔΦ=0 (x≠0), u(0) = ∫_{B_1} dy/(4π|y|) = 1/2")
```
