# 积分中值定理与Cauchy-Schwarz积分不等式

## 板块 1：核心定理与公式闭式
1. **第一积分中值定理**：若 $f \in C[a, b], g(x)$ 在 $[a, b]$ 不变号且可积，则 $\exists \xi \in [a, b]$ 使得
$$\int_a^b f(x) g(x) dx = f(\xi) \int_a^b g(x) dx$$
2. **Cauchy-Schwarz 积分不等式**：
$$\left(\int_a^b f(x) g(x) dx\right)^2 \le \left(\int_a^b f^2(x) dx\right) \left(\int_a^b g^2(x) dx\right)$$
等号成立当且仅当存在不全为 0 的常数使 $A f(x) + B g(x) = 0$ 几乎处处成立。

## 板块 2：判定条件与触发特征
- 题面出现形如 $\int_0^1 f(x) dx \cdot \int_0^1 \frac{1}{f(x)} dx \ge 1$ 的下界估计；
- 证明中值点 $\xi_n$ 随着区间缩小的渐近极限。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选择不等式工具**：乘积型 $f g$ 下界估计用 Cauchy-Schwarz（平方分解）或积分中值（$g$ 不变号）；
2. **恒等变换**：把常数项写成积分形式（如 $e^{-a^2} - e^{-b^2} = \int_a^b 2xe^{-x^2} dx$）；
3. **作差**：被积函数之差因式分解或配方，证明非负（或非正）；
4. **积分保号**：非负函数积分非负，得到目标不等式。

## 板块 4：反例与边界陷阱
- **陷阱**：积分中值定理要求 $g$ 在 $[a,b]$ 上不变号——$g$ 变号时 $\xi$ 未必存在（须用加权的第二中值定理）；
- **陷阱**：Cauchy-Schwarz 等号条件"$Af + Bg = 0$ a.e."用于求最佳常数，但方向性放缩（$\le$）只能给出上界，下界需 $|f|$ 型结构；
- **陷阱**：把 $\int_a^b f \cdot \int_a^b g$ 拆成 $\int fg$ 无依据（乘积的积分 ≠ 积分的乘积）。

## 板块 5：经典竞赛范例
**题目**：设 $0 < a < b$，证明 $\int_a^b (x^2+1)e^{-x^2}\, dx \ge e^{-a^2} - e^{-b^2}$。
**解析**：
1. 关键恒等式：$e^{-a^2} - e^{-b^2} = \int_a^b 2x e^{-x^2}\, dx$（$\frac{d}{dx}e^{-x^2} = -2xe^{-x^2}$ 取负号翻转积分限方向）：
$$\int_a^b 2x e^{-x^2} dx = -e^{-x^2}\Big|_a^b = e^{-a^2} - e^{-b^2}$$
2. 两被积函数之差：$(x^2+1)e^{-x^2} - 2xe^{-x^2} = (x-1)^2 e^{-x^2} \ge 0$；
3. $\int_a^b (x^2+1)e^{-x^2} dx - (e^{-a^2} - e^{-b^2}) = \int_a^b (x-1)^2 e^{-x^2} dx \ge 0$；
4. 原不等式成立，等号当且仅当 $[a, b] \subseteq \{1\}$（退化）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, a, b = sp.symbols('x a b', positive=True)
# 恒等式验证
lhs = sp.exp(-a**2) - sp.exp(-b**2)
rhs = sp.integrate(2 * x * sp.exp(-x**2), (x, a, b))
assert sp.simplify(lhs - rhs) == 0
# 被积函数差非负
diff = sp.simplify((x**2 + 1) * sp.exp(-x**2) - 2 * x * sp.exp(-x**2))
assert sp.simplify(diff - (x - 1)**2 * sp.exp(-x**2)) == 0
# 数值抽查 a=0.5, b=2
L = float(sp.integrate((x**2 + 1) * sp.exp(-x**2), (x, 0.5, 2)))
R = float(sp.exp(-0.25) - sp.exp(-4))
assert L >= R
print("✅ 积分不等式验证: L=%.6f ≥ R=%.6f (差 = ∫(x-1)²e^(-x²)dx ≥ 0)" % (L, R))
```

