# 一阶线性ODE积分因子与Bernoulli方程求解

## 板块 1：核心定理与公式闭式
1. **一阶线性常微分方程通解公式 (Integrating Factor Formula)**：
   方程 $y' + P(x) y = Q(x)$ 的通解为：
   $$y(x) = e^{-\int P(x) dx} \left( \int Q(x) e^{\int P(x) dx} dx + C \right)$$
2. **Bernoulli 方程求解法则**：
   方程 $y' + P(x) y = Q(x) y^n$（$n \ne 0, 1$）。作代换 $z = y^{1-n}$，两端同除以 $y^n$ 得到关于 $z$ 的一阶线性微分方程：
   $$\frac{1}{1-n} z' + P(x) z = Q(x) \iff z' + (1-n) P(x) z = (1-n) Q(x)$$
3. **全微分方程与单变量积分因子**：
   方程 $M(x, y) dx + N(x, y) dy = 0$ 为全微分方程 $\iff \frac{\partial M}{\partial y} = \frac{\partial N}{\partial x}$。
   - 若 $\frac{1}{N}(\frac{\partial M}{\partial y} - \frac{\partial N}{\partial x}) = f(x)$，则存在单变量积分因子 $\mu(x) = \exp(\int f(x) dx)$；
   - 通解为势函数 $U(x, y) = \int_{x_0}^x M(t, y_0) dt + \int_{y_0}^y N(x, t) dt = C$。

## 板块 2：判定条件与触发特征
- 题面给出非线性项为幂函数形式的微分方程；
- 求解具有几何背景的斜截距或正交曲线族。

## 板块 3：标准推导/证明骨架 (CoT)
1. **标准化形式**：将方程化为 $y' + P(x) y = Q(x) y^n$ 或 $M dx + N dy = 0$；
2. **非线性代换降维**：令 $z = y^{1-n}$ 化为线性方程；
3. **计算积分因子**：求出 $\mu(x) = e^{\int P(x) dx}$；
4. **积分求出 $z(x)$ 并回代求 $y(x)$**。

## 板块 4：反例与边界陷阱
- **特解丢失陷阱**：在 Bernoulli 方程中同除以 $y^n$ 时，若 $n > 0$ 则 $y = 0$ 也是方程的一个特解，不可漏掉。

## 板块 5：经典竞赛范例
**题目**：解初值问题 $y' + \frac{1}{x} y = x y^2, \; y(1) = 1$。
**解析**：
1. 为 $n=2$ 的 Bernoulli 方程。令 $z = y^{1-2} = y^{-1} \implies z' = -y^{-2} y'$；
2. 方程化为 $-z' + \frac{1}{x} z = x \implies z' - \frac{1}{x} z = -x$；
3. 积分因子 $\mu(x) = e^{-\int \frac{1}{x} dx} = \frac{1}{x}$；
4. $z(x) = x (\int (-x) \frac{1}{x} dx + C) = x (-x + C) = C x - x^2$；
5. $y(x) = \frac{1}{C x - x^2}$。由 $y(1) = 1 \implies 1 = \frac{1}{C - 1} \implies C = 2$；
6. 解为 $y(x) = \frac{1}{2x - x^2}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', positive=True)
y = sp.Function('y')
ode = sp.Eq(y(x).diff(x) + y(x)/x, x*y(x)**2)
sol = sp.dsolve(ode, y(x), ics={y(1): 1})
assert sp.simplify(sol.rhs - 1/(2*x - x**2)) == 0
print("✅ Bernoulli 初值问题 SymPy 验证成立:", sol)
```
