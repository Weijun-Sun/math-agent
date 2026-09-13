# Parseval能量等式与特殊级数求和

## 板块 1：核心定理与公式闭式
设 $f(x)$ 是周期为 $2\pi$ 的平方可积函数，其实 Fourier 展开为
$$f(x) \sim \frac{a_0}{2} + \sum_{n=1}^\infty (a_n \cos nx + b_n \sin nx)$$
则 **Parseval 等式** 成立：
$$\frac{1}{\pi} \int_{-\pi}^\pi f^2(x) dx = \frac{a_0^2}{2} + \sum_{n=1}^\infty (a_n^2 + b_n^2)$$

## 板块 2：判定条件与触发特征
- 题干要求计算形如 $\sum_{n=1}^\infty \frac{1}{n^{2k}}$ 的确定常数；
- 题设已知某函数的 Fourier 系数，求含系数平方的无穷级数。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造基准函数**：例如选 $f(x) = x$ 或 $f(x) = x^2$ 在 $[-\pi, \pi]$ 上周期延拓；
2. **计算 Fourier 系数**：
   - $a_n = \frac{1}{\pi} \int_{-\pi}^\pi f(x) \cos nx dx$；
   - $b_n = \frac{1}{\pi} \int_{-\pi}^\pi f(x) \sin nx dx$；
3. **计算原函数 $L^2$ 能量积分**：$\int_{-\pi}^\pi f^2(x) dx$；
4. **代入 Parseval 等式**，整理得到 $\sum \frac{1}{n^{2k}}$ 的封闭解。

## 板块 4：反例与边界陷阱
- **陷阱**：Parseval 等式要求 $f \in L^2$（平方可积）——仅逐点可积不足以保证能量有限；
- **陷阱**：$a_0$ 项的权重是 $\frac{a_0^2}{2}$（含 $\frac{1}{2}$ 因子），漏掉该因子会得到错误常数；
- **陷阱**：Parseval 给出的是 $L^2$ 意义下的收敛——Fourier 级数的逐点收敛（Dirichlet 条件）须单独验证。

## 板块 5：经典竞赛范例
**题目**：利用 Parseval 等式求 $\sum_{n=1}^{\infty} \frac{1}{n^4}$。
**解析**：
1. 取 $f(x) = x^2$ 于 $[-\pi, \pi]$ 周期延拓；
2. 系数：$a_n = \frac{1}{\pi}\int_{-\pi}^\pi x^2 \cos(nx)\, dx = \frac{4(-1)^n}{n^2}$（$n \ge 1$），$b_n = 0$，$a_0 = \frac{2\pi^2}{3}$；
3. 能量：$\frac{1}{\pi}\int_{-\pi}^\pi x^4 dx = \frac{2\pi^4}{5}$；
4. Parseval：$\frac{2\pi^4}{5} = \frac{a_0^2}{2} + \sum_{n\ge1} a_n^2 = \frac{2\pi^4}{9} + 16\sum_{n=1}^\infty \frac{1}{n^4}$；
5. 解得 $\sum \frac{1}{n^4} = \frac{\pi^4}{90}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
n = sp.Symbol('n', integer=True, positive=True)
x = sp.Symbol('x', real=True)
# 系数计算: a_n = (4(-1)^n)/n²
a_n = sp.integrate(x**2 * sp.cos(n * x), (x, -sp.pi, sp.pi)) / sp.pi
assert sp.simplify(a_n - 4 * (-1)**n / n**2) == 0
# 能量: (1/π)∫x⁴ dx = 2π⁴/5
energy = sp.integrate(x**4, (x, -sp.pi, sp.pi)) / sp.pi
assert sp.simplify(energy - 2 * sp.pi**4 / 5) == 0
# Parseval 反解: Σ1/n⁴ = (2π⁴/5 - 2π⁴/9)/16 = π⁴/90
zeta4 = (sp.Rational(2, 5) - sp.Rational(2, 9)) * sp.pi**4 / 16
assert sp.simplify(zeta4 - sp.pi**4 / 90) == 0
print("✅ Parseval 验证: Σ1/n⁴ = π⁴/90")
```

