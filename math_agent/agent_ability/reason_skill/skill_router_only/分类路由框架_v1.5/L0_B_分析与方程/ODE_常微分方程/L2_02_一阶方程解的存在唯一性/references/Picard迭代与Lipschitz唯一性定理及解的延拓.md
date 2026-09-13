# Picard迭代与Lipschitz唯一性定理及解的延拓

## 板块 1：核心定理与公式闭式
1. **Picard-Lindelöf 存在唯一性定理 (Cauchy-Lipschitz Theorem)**：
   设矩形区域 $R = \{(x, y) \mid |x - x_0| \le a, |y - y_0| \le b\}$ 上 $f(x, y)$ 连续且关于 $y$ 满足 **Lipschitz 条件**：
   $$|f(x, y_1) - f(x, y_2)| \le L |y_1 - y_2| \quad (\forall (x, y_1), (x, y_2) \in R)$$
   则初值问题 $y' = f(x, y), \; y(x_0) = y_0$ 在区间 $[x_0 - h, x_0 + h]$ 上**存在唯一的连续可微解**，其中 $h = \min\left( a, \frac{b}{M} \right), \; M = \max_R |f(x, y)|$。
2. **Picard 逐次逼近积分迭代序列**：
   $$y_0(x) = y_0, \quad y_{k+1}(x) = y_0 + \int_{x_0}^x f(t, y_k(t)) dt \quad (k=0, 1, 2, \dots)$$
   且具有误差估计：$|y(x) - y_k(x)| \le \frac{M L^k}{(k+1)!} h^{k+1}$。
3. **Peano 存在性定理**：
   若 $f(x, y)$ 仅连续（不满足 Lipschitz 条件），则初值问题**至少存在一个解**（但唯一性不保证）。
4. **解的延拓定理 (Extension of Solutions)**：
   初值问题的解可以向左右延拓至极大存在区间 $(\omega_-, \omega_+)$，当 $x \to \omega_\pm$ 时，积分曲线 $(x, y(x))$ 必**逃离任意给定的紧子集**（例如发散至 $\pm\infty$）。

## 板块 2：判定条件与触发特征
- 题面给出微分方程证明解的存在唯一性或求 Picard 前若干次近似解；
- 分析初值问题 $y' = y^\alpha$ 在原点处的解的非唯一性分歧。

## 板块 3：标准推导/证明骨架 (CoT)
1. **化微分方程为等价 Volterra 积分方程**：$y(x) = y_0 + \int_{x_0}^x f(t, y(t)) dt$；
2. **定义 Banach 空间上的压缩映射**：$T(y)(x) = y_0 + \int_{x_0}^x f(t, y(t)) dt$；
3. **验证压缩性**：$\|T(u) - T(v)\|_\infty \le L h \|u - v\|_\infty$（选取 $h < 1/L$）；
4. **应用 Banach 不动点定理断言存在唯一不动点**。

## 板块 4：反例与边界陷阱
- **非 Lipschitz 导致多解反例**：$y' = 3 y^{2/3}, y(0) = 0$。$f(y) = 3 y^{2/3}$ 在 $y=0$ 处导数无界（不满足 Lipschitz 条件），存在无穷多解：$y(x) \equiv 0$ 以及对任意 $c > 0$，$y(x) = (x-c)^3 (x \ge c), 0 (x < c)$。

## 板块 5：经典竞赛范例
**题目**：计算初值问题 $y' = x + y, \; y(0) = 1$ 的 Picard 逐次逼近序列前 3 次近似解，并求其收敛极限。
**解析**：
1. $y_0(x) = 1$；
2. $y_1(x) = 1 + \int_0^x (t + y_0(t)) dt = 1 + \int_0^x (t + 1) dt = 1 + x + \frac{x^2}{2}$；
3. $y_2(x) = 1 + \int_0^x (t + 1 + t + \frac{t^2}{2}) dt = 1 + x + x^2 + \frac{x^3}{6}$；
4. 归纳得 $y_k(x) = 2 \sum_{j=0}^{k+1} \frac{x^j}{j!} - (x + 1)$；
5. 当 $k \to \infty$ 时，收敛于精确解 $y(x) = 2e^x - x - 1$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
y = sp.Function('y')
ode = sp.Eq(y(x).diff(x), x + y(x))
sol = sp.dsolve(ode, y(x), ics={y(0): 1})
assert sp.simplify(sol.rhs - (2*sp.exp(x) - x - 1)) == 0
print("✅ Picard 迭代极限与 ODE 精确解一致:", sol)
```
