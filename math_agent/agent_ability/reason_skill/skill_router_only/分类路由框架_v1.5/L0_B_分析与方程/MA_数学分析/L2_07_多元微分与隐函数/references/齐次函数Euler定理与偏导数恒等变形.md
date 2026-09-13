# 齐次函数Euler定理与偏导数恒等变形

## 板块 1：核心定理与公式闭式
设 $f(x_1, \dots, x_n)$ 为 $k$ 次齐次函数（即 $\forall t > 0, f(t x_1, \dots, t x_n) = t^k f(x_1, \dots, x_n)$）且一阶偏导连续：
1. **Euler 齐次函数一阶定理**：
$$\sum_{i=1}^n x_i \frac{\partial f}{\partial x_i}(x_1, \dots, x_n) = k f(x_1, \dots, x_n)$$
2. **二阶推广定理**（二阶偏导连续）：
$$\sum_{i=1}^n \sum_{j=1}^n x_i x_j \frac{\partial^2 f}{\partial x_i \partial x_j}(x_1, \dots, x_n) = k(k-1) f(x_1, \dots, x_n)$$

## 板块 2：判定条件与触发特征
- 题干给定分式形式满足 $f(tx, ty) = f(x, y)$（0 次齐次）或多项式形式；
- 结论要求计算偏导数与自变量乘积和式 $x f_x + y f_y$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **识别齐次性**：验证 $f(tx) = t^k f(x)$ 对一切 $t > 0$ 成立（分式/多项式逐项检查次数）；
2. **对 $t$ 求导**：$\frac{d}{dt} f(tx)\big|_{t=1}$：左边链式法则 $\sum x_i f_{x_i}$，右边 $k t^{k-1} f(x)$ 在 $t=1$ 处 $k f(x)$；
3. **Euler 恒等式**：$\sum x_i f_{x_i} = k f$；
4. **高阶推广**：对一阶恒等式再作用 $\sum x_i \partial_i$，用乘积法则得二阶形式 $\sum x_i x_j f_{x_i x_j} = k(k-1)f$。

## 板块 4：反例与边界陷阱
- **陷阱**：齐次性的定义域要求 $t > 0$——$t$ 为负时 $t^k$ 对非整数 $k$ 无意义，Euler 定理只对 $t > 0$ 方向成立；
- **陷阱**：0 次齐次函数满足 $x f_x + y f_y = 0$——常被误写成 $= f$；
- **陷阱**：偏导连续性假设不可省：不连续偏导的齐次函数（拼接构造）Euler 等式逐点可能不成立。

## 板块 5：经典竞赛范例
**题目**：设 $f(x, y) = \frac{x^3 + y^3}{x^2 + y^2}$（$(x,y) \ne (0,0)$），验证 Euler 定理并求 $x f_x + y f_y$。
**解析**：
1. 齐次性：$f(tx, ty) = \frac{t^3(x^3+y^3)}{t^2(x^2+y^2)} = t^1 f(x,y)$，1 次齐次；
2. Euler 定理：$x f_x + y f_y = 1 \cdot f(x,y) = \frac{x^3 + y^3}{x^2 + y^2}$；
3. 直接验证：$f_x = \frac{3x^2(x^2+y^2) - 2x(x^3+y^3)}{(x^2+y^2)^2}$，$f_y$ 对称；
4. 代入化简 $x f_x + y f_y = \frac{x^3+y^3}{x^2+y^2}$ ✓（分子中 $x^4, x^2y^2$ 项相消）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', real=True)
f = (x**3 + y**3) / (x**2 + y**2)
# 齐次性: f(tx, ty) = t f(x, y)
t = sp.symbols('t', positive=True)
assert sp.simplify(f.subs({x: t * x, y: t * y}) - t * f) == 0
# Euler 定理: x f_x + y f_y = f
lhs = sp.simplify(x * sp.diff(f, x) + y * sp.diff(f, y))
assert sp.simplify(lhs - f) == 0
print("✅ Euler 定理验证: x f_x + y f_y = f (1 次齐次)")
```

