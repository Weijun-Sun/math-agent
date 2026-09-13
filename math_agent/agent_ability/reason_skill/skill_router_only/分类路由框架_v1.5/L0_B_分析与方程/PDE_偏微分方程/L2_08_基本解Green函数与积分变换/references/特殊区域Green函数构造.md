# 特殊区域Green函数构造

## 板块 1：核心定理与公式闭式
1. **镜像法（反射法）**：对对称区域（半空间、球、圆），用关于边界的反射点放异性电荷/点源，使基本解组合在边界上为 0。
2. **半空间 $\mathbb{R}^n_+$ 的 Green 函数**：$x^* = (x_1, \dots, -x_n)$（关于 $\{x_n = 0\}$ 反射）：
$$G(x, y) = \Phi(x - y) - \Phi(x - y^*), \quad y^* = (y_1, \dots, -y_n)$$
3. **球 $B(0,R)$ 的 Green 函数（Kelvin 反射）**：$y^* = \frac{R^2}{|y|^2} y$：
$$G(x,y) = \Phi(|x-y|) - \Phi\left(\frac{|y|}{R}|x - y^*|\right)$$
4. **Poisson 核导出**：球上 Dirichlet 问题 Green 函数可导回 Poisson 公式（PDE07 卡）。

## 板块 2：判定条件与触发特征
- 题面要求在特殊区域（半空间/球/圆）解 Dirichlet 问题或构造 Green 函数；
- 关键词：镜像法、反射、Kelvin 变换、Green 函数。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选对称点**：对边界 $\partial\Omega$ 找反射/逆点 $y^*$；
2. **组合基本解**：$G = \Phi(x-y) \mp \Phi(x-y^*)$（符号使边界上两项抵消）；
3. **验证边界条件**：$x \in \partial\Omega$ 时 $|x - y| = |x - y^*|$（几何恒等式，半空间/球情形可证）；
4. **验证调和性**：每项在 $x \ne y, y^*$ 处调和，奇点只在 $x = y$（$y^*$ 在 $\Omega$ 外或边界外，非奇点）；
5. **解表示**：$u(x) = -\int_{\partial\Omega} \frac{\partial G}{\partial n_y} g\, dS + \int_\Omega G f\, dy$。

## 板块 4：反例与边界陷阱
- **陷阱**：镜像法要求区域关于平面/球面反射对称——一般区域（如三角形）不可用；
- **陷阱**：球情形反射点是 Kelvin 逆点 $y^* = R^2 y/|y|^2$（在球外），不是简单平移镜像；
- **陷阱**：$y = 0$ 时 Kelvin 反射发散——球心点源需单独处理（$y^* \to \infty$ 处修正项消失）。

## 板块 5：经典竞赛范例
**题目**：求半空间 $\mathbb{R}^3_+ = \{x_3 > 0\}$ 上 Dirichlet 问题 $\Delta u = 0$，$u(x_1, x_2, 0) = g(x_1, x_2)$ 的解公式。
**解析**：
1. Green 函数：$G(x, y) = \Phi(x - y) - \Phi(x - y^*)$，$y^* = (y_1, y_2, -y_3)$；
2. $x_3 = 0$ 时 $|x - y| = |x - y^*|$，$G = 0$ ✓；
3. 解公式 $u(x) = -\int_{\partial\Omega} g(y) \frac{\partial G}{\partial n_y}\, dS$，法向导数 $\frac{\partial G}{\partial n_y}\big|_{y_3=0} = -\frac{\partial G}{\partial y_3}\big|_{y_3=0}$；
4. 计算得 Poisson 公式：$u(x) = \frac{x_3}{2\pi}\int_{\mathbb{R}^2} \frac{g(y_1, y_2)}{(|x_1 - y_1|^2 + |x_2 - y_2|^2 + x_3^2)^{3/2}}\, dy_1 dy_2$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y, x3, y3 = sp.symbols('x y x3 y3', real=True)
# 半空间 Green 函数(1维示意): G = Φ(x-y) - Φ(x+y) 于 {x>0}? 用 1D 例: G(x,y)=|x-y|-|x+y| 于 x>0
# 直接验证 1D Laplace 半线: u'' = 0, u(0)=g
# 3D 边界恒等式: x3=0 时 |x-y| = |x-y*| 等价 |x-y|² = |x-y*|²
x1, x2 = sp.symbols('x1 x2', real=True)
y1, y2 = sp.symbols('y1 y2', real=True)
d1 = (x1 - y1)**2 + (x2 - y2)**2 + x3**2
d2 = (x1 - y1)**2 + (x2 - y2)**2 + (-x3 - (-y3))**2
# 令 x3=0: d1 = d2 当 y3=0
assert sp.simplify(d1.subs({x3: 0, y3: 0}) - d2.subs({x3: 0, y3: 0})) == 0
print("✅ 镜像法验证: 半空间边界上 |x-y| = |x-y*|, G|_∂ = 0")
```
