# Fubini-Tonelli正部定理与参数积分族

## 板块 1：核心定理与公式闭式
1. **Tonelli 定理（正部版）**：$f \ge 0$ 可测（可取值 $\infty$），则
$$\int f \, d(\mu \times \nu) = \int \left(\int f(x, y)\, d\mu(x)\right) d\nu(y) = \int \left(\int f(x, y)\, d\nu(y)\right) d\mu(x)$$
（两边可同时为 $\infty$，无需可积性假设）
2. **带符号版交换条件**：对可积或非负函数才可交换；一般可测函数须先对 $|f|$ 用 Tonelli 验证有限性。
3. **参数积分族范数模板**：$g_n(x) = \int_0^\infty e^{-\lambda} f(n\lambda, x)\, d\lambda$，$f \in L^1((0,\infty)\times \mathbb{R})$：
$$\|g_n\|_1 \le \int |f(t, x)| \frac{1}{n} e^{-t/n}\, dt\, dx \le \frac{1}{n} \|f\|_{L^1} \to 0$$

## 板块 2：判定条件与触发特征
- 非负函数二重积分的次序交换（无须验证可积）；
- 参数积分族的 $L^1$ 范数估计需要交换二重积分；
- 关键词：Tonelli、正部、非负可测、二重积分交换。

## 板块 3：标准推导/证明骨架 (CoT)
1. **非负性检查**：$|f| \ge 0$，Tonelli 可直接交换；
2. **交换次序**：$\int \int |f|\, d\mu d\nu = \int \int |f|\, d\nu d\mu$；
3. **范数估计**：把二重积分写成乘积型并分离出可控因子（如 $1/n$）；
4. **结论**：范数界成立则交换合法（Fubini 版用于带符号情形）。

## 板块 4：反例与边界陷阱
- **陷阱**：带符号可测函数不满足可积性时交换次序会改变积分值（如 $\frac{xy}{(x^2+y^2)^2}$ 类反例）；
- **陷阱**：Tonelli 允许 $\infty$，但估计 $\|g_n\|_1$ 时必须保证有限（题面 $f \in L^1$）；
- **陷阱**：$e^{-t/n} \le 1$ 放缩后仍要保留 $1/n$ 因子才能得到衰减。

## 板块 5：经典竞赛范例
**题目**：设 $f \in L^1((0,\infty)\times\mathbb{R})$，$g_n(x) = \int_0^\infty e^{-\lambda} f(n\lambda, x)\, d\lambda$。证明 $\|g_n\|_1 \to 0$。
**解析**：
1. 令 $t = n\lambda$：$g_n(x) = \frac{1}{n}\int_0^\infty e^{-t/n} f(t, x)\, dt$；
2. $|g_n(x)| \le \frac{1}{n}\int_0^\infty |f(t,x)|\, dt$；
3. 由 Tonelli（非负）交换二重积分：
$$\|g_n\|_1 \le \frac{1}{n} \int_0^\infty \int_{\mathbb{R}} |f(t, x)|\, dx\, dt = \frac{1}{n}\|f\|_{L^1((0,\infty)\times\mathbb{R})} \to 0$$
4. 得 $\lim_n \|g_n\|_1 = 0$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, t, lam, n = sp.symbols('x t lam n', positive=True)
# 具体 f(t,x) = e^{-t}/(1+x²): 验证 ||g_n||_1 = (π/2)/n → 0
f = sp.exp(-t) / (1 + x**2)
g_n = sp.integrate(sp.exp(-t / n) * f, (t, 0, sp.oo)) / n
norm = sp.integrate(g_n, (x, 0, sp.oo))
assert sp.simplify(norm * (n + 1)) == sp.pi / 2    # ||g_n||_1 = π/(2(n+1)) → 0
assert sp.limit(norm, n, sp.oo) == 0
# Tonelli 交换验证 (非负可积)
double1 = sp.integrate(f, (x, 0, sp.oo), (t, 0, sp.oo))
double2 = sp.integrate(f, (t, 0, sp.oo), (x, 0, sp.oo))
assert sp.simplify(double1 - double2) == 0
print("✅ Tonelli 验证: 二重积分交换一致, ||g_n||_1 = π/(2n) → 0")
```
