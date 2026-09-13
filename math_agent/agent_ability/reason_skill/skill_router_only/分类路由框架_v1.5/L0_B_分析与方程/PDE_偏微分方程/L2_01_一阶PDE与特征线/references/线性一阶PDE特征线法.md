# 线性一阶PDE特征线法

## 板块 1：核心定理与公式闭式
1. **线性一阶方程**：$a(x, y) u_x + b(x, y) u_y = c(x, y) u + d(x, y)$。
2. **特征方程组**：
$$\frac{dx}{a(x,y)} = \frac{dy}{b(x,y)} = \frac{du}{c(x,y) u + d(x,y)}$$
3. **沿特征线方程**：设特征线参数 $s$：$\frac{dx}{ds} = a$，$\frac{dy}{ds} = b$，则沿特征线
$$\frac{du}{ds} = c(x(s), y(s)) u + d(x(s), y(s))$$
（线性 ODE，可用积分因子求解）
4. **通解结构**：两独立首次积分 $\varphi_1(x,y,u) = C_1$、$\varphi_2(x,y,u) = C_2$，通解 $\Phi(\varphi_1, \varphi_2) = 0$。

## 板块 2：判定条件与触发特征
- 方程关于 $u$ 及其一阶偏导为线性；
- 题面要求通解或初值问题的解；
- 关键词：线性一阶、特征线、特征方程组、积分因子。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写特征方程组**：$\frac{dx}{a} = \frac{dy}{b} = \frac{du}{c u + d}$；
2. **解前两个方程**：$\frac{dx}{a} = \frac{dy}{b} \Rightarrow$ 首次积分 $\varphi_1(x,y) = C_1$（如 $\frac{dx}{x} = -\frac{dy}{y} \Rightarrow xy = C_1$）；
3. **解含 du 方程**：把 $\varphi_1$ 代入得到 $\frac{du}{dx}$ 的线性 ODE，积分因子求解得第二首次积分 $\varphi_2$；
4. **写通解**：$\Phi(\varphi_1, \varphi_2) = 0$；代入初值确定 $\Phi$ 的具体形式。

## 板块 4：反例与边界陷阱
- **陷阱**：$a = 0$ 或 $b = 0$ 处特征方程组分母为 0，须分段处理或改用另一参数化；
- **陷阱**：首次积分须彼此独立（雅可比行列式非零），否则通解退化；
- **陷阱**：线性项 $c(x,y)u$ 存在时 $du$ 方程不是可分离的，必须用积分因子。

## 板块 5：经典竞赛范例
**题目**：求 $x u_x + y u_y = 2u$ 的通解。
**解析**：
1. 特征方程组：$\frac{dx}{x} = \frac{dy}{y} = \frac{du}{2u}$；
2. $\frac{dx}{x} = \frac{dy}{y} \Rightarrow \ln|x| - \ln|y| = \text{const}$，首次积分 $\varphi_1 = \frac{x}{y}$；
3. $\frac{dx}{x} = \frac{du}{2u} \Rightarrow \ln|u| = 2\ln|x| + \text{const} \Rightarrow \frac{u}{x^2} = \text{const}$，首次积分 $\varphi_2 = \frac{u}{x^2}$；
4. 通解：$\Phi(x/y, u/x^2) = 0$，即 $u = x^2 F(x/y)$（$F$ 任意函数）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', positive=True)
u = x**2 * sp.Function('F')(x / y)   # 通解形式
ux = sp.diff(u, x)
uy = sp.diff(u, y)
lhs = sp.simplify(x * ux + y * uy - 2 * u)
assert lhs == 0                       # x u_x + y u_y = 2u ✓
print("✅ 特征线法验证: u = x²F(x/y) 满足 x u_x + y u_y = 2u")
```
