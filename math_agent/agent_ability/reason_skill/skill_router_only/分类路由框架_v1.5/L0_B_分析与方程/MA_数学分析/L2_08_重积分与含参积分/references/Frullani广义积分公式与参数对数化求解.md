# Frullani广义积分公式与参数对数化求解

## 板块 1：核心定理与公式闭式
设 $f(x)$ 在 $[0, +\infty)$ 连续，且极限 $f(+\infty) = \lim_{x \to +\infty} f(x)$ 存在有限。对任意 $a > 0, b > 0$：
$$\int_0^{+\infty} \frac{f(ax) - f(bx)}{x} dx = [f(+\infty) - f(0)] \ln\left(\frac{a}{b}\right)$$

若 $f(x)$ 满足 $\int_1^{+\infty} \frac{f(x)}{x} dx$ 振荡收敛（如 $f(x) = \cos x$），且 $f(0)$ 存在，则：
$$\int_0^{+\infty} \frac{\cos(ax) - \cos(bx)}{x} dx = \ln\left(\frac{b}{a}\right)$$

## 板块 2：判定条件与触发特征
- 积分区间为 $(0, +\infty)$，被积函数分母为单项 $x$，分子为同构函数在不同尺度 $ax$ 与 $bx$ 的差分。

## 板块 3：标准推导/证明骨架 (CoT)
1. **区间截断**：考查 $\int_\epsilon^A \frac{f(ax) - f(bx)}{x} dx = \int_{\epsilon a}^{Aa} \frac{f(u)}{u} du - \int_{\epsilon b}^{Ab} \frac{f(u)}{u} du$；
2. **区间拆分重组**：$= \int_{Aa}^{Ab} \frac{f(u)}{u} du - \int_{\epsilon a}^{\epsilon b} \frac{f(u)}{u} du$；
3. **积分中值定理定极限**：
   - 截断项 $1 \to f(+\infty) \int_{Aa}^{Ab} \frac{du}{u} = f(+\infty) \ln(\frac{b}{a})$；
   - 截断项 $2 \to f(0) \int_{\epsilon a}^{\epsilon b} \frac{du}{u} = f(0) \ln(\frac{b}{a})$；
4. **两极限相减得出主公式**。

## 板块 4：反例与边界陷阱
- **陷阱**：$f(+\infty)$ 必须存在有限——$f(x) = \ln x$ 或 $f(x) = \sqrt{x}$ 时积分发散，公式无意义；
- **陷阱**：$f(0)$ 理解为 $\lim_{x \to 0^+} f(x)$——$f(x) = \frac{\sin x}{x}$ 在 0 处取极限值 1 而不是函数值（若未定义）；
- **陷阱**：振荡收敛情形（$f = \cos x$）须单独论证（积分中值/Abel-Dirichlet），$f(+\infty)$ 不存在不能直接套主公式。

## 板块 5：经典竞赛范例
**题目**：计算 $I = \int_0^\infty \frac{e^{-ax} - e^{-bx}}{x}\, dx$（$a, b > 0$）。
**解析**：
1. 取 $f(x) = e^{-x}$：$f(0) = 1$，$f(+\infty) = 0$；
2. Frullani 公式：$I = [f(+\infty) - f(0)]\ln\frac{a}{b} = (0 - 1)\ln\frac{a}{b} = \ln\frac{b}{a}$；
3. 独立验证（参数法）：$I(a) = \int_0^\infty \frac{e^{-ax} - e^{-bx}}{x}dx$，对 $a$ 求导得 $I'(a) = -\int_0^\infty e^{-ax}dx = -\frac{1}{a}$；
4. $I(a) = -\ln a + C$，$I(b) = 0 \Rightarrow C = \ln b$，$I = \ln\frac{b}{a}$ 一致。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, a, b = sp.symbols('x a b', positive=True)
# Frullani: ∫(e^{-ax}-e^{-bx})/x dx = ln(b/a)
I = sp.integrate((sp.exp(-a * x) - sp.exp(-b * x)) / x, (x, 0, sp.oo))
assert sp.simplify(I - sp.log(b / a)) == 0
# 振荡版: ∫(cos(ax)-cos(bx))/x dx = ln(b/a)
J = sp.integrate((sp.cos(a * x) - sp.cos(b * x)) / x, (x, 0, sp.oo))
assert sp.simplify(J - sp.log(b / a)) == 0
print("✅ Frullani 验证: ∫(e^{-ax}-e^{-bx})/x dx = ln(b/a) (含振荡版)")
```

