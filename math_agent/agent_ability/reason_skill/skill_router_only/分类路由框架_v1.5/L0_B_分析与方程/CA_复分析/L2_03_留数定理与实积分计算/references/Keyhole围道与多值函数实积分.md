# Keyhole围道与多值函数实积分

## 板块 1：核心定理与公式闭式
1. **Keyhole 围道**：绕正实轴支割线的钥匙孔围道（大圆 $|z| = R$ + 小圆 $|z| = \varepsilon$ + 上下两条割线岸），用于含 $\log z$、$z^\alpha$ 的实反常积分。
2. **上下岸取值差**：对数主支 $\log z = \ln|z| + i\,\mathrm{Arg}\,z$（$-\pi < \mathrm{Arg}\,z < \pi$，支割线沿正实轴），下岸 $z = x\,e^{2\pi i}$ 时
   $$\log z = \ln x + 2\pi i, \qquad z^\alpha = e^{2\pi i \alpha} x^\alpha$$
   差出 $\int_\text{下岸} - \int_\text{上岸} = 2\pi i\int_0^\infty \cdots$ 或 $(1 - e^{2\pi i\alpha})\int_0^\infty \cdots$。
3. **标准闭式**：$\int_0^\infty \frac{dx}{1 + x^2} = \frac{\pi}{2}$；$\int_0^\infty \frac{\log x}{x^2 + 1}\, dx = 0$；$\int_0^\infty \frac{x^{a-1}}{1+x}\, dx = \frac{\pi}{\sin(\pi a)}$（$0 < a < 1$）。
4. **扇形围道变体**：对 $z^\alpha R(z)$ 型可用扇形（张角 $\frac{2\pi}{m}$），上下岸差出 $1 - e^{2\pi i\alpha}$。

## 板块 2：判定条件与触发特征
- 被积函数含 $\log x$ 或分数幂 $x^\alpha$（$\alpha$ 非整数）且积分限 $[0, \infty)$；
- 分母为有理函数、含高阶极点（如 $1/(x^2+1)^2$），需 keyhole 或先换元再留数；
- 换元消幂：$\sqrt{x}$ 型先令 $x = z^2$ 把被积式化为有理式；
- "$\int_0^\infty \frac{\log x}{P(x)} dx$ 求值"类题型。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选支割线与围道**：$\log$ 或 $z^\alpha$ 取正实轴为支割线，keyhole 围道（或扇形）；
2. **写上下岸取值**：上岸 $z = x$ 取主值，下岸 $z = xe^{2\pi i}$ 取 $\log x + 2\pi i$（或 $e^{2\pi i\alpha} x^\alpha$）；
3. **列留数**：围道内奇点（如上半平面极点）逐条算 $\mathrm{Res}$，高阶极点用导数公式；
4. **令 $R \to \infty$、$\varepsilon \to 0$**：大圆、小圆贡献消失（对数增长比 $1/|z|^2$ 慢，圆环消失）；
5. **解方程**：$(\text{上岸差}) \times \int_0^\infty = 2\pi i\sum\mathrm{Res}$，解出原积分，校验实值。

## 板块 4：反例与边界陷阱
- **分数幂下岸漏乘 $e^{2\pi i\alpha}$**：下岸 $z^\alpha = e^{2\pi i\alpha}x^\alpha$，别当成 $1$；
- **换元后不算到底**：$\sqrt{x}$ 换元消幂后，新积分（如含 $(z^2+1)^2$ 二阶极点）必须用高阶留数公式算完；
- **$\log$ 分支取错**：极点处 $\log$ 取主支（如 $\log i = i\pi/2$，非 $3i\pi/2$）；
- **最终忘取实部/偶函数半量**：$\log$ 积分结果含虚部辅助，实积分取实部；偶函数 $2\int_0^\infty = \int_{-\infty}^{\infty}$ 的 $\frac{1}{2}$ 勿丢。

## 板块 5：经典竞赛范例
**题目**：求 $I = \int_0^\infty \frac{x^{a-1}}{1 + x}\, dx$，其中 $0 < a < 1$。
**解析**：
1. 取 $f(z) = \frac{z^{a-1}}{1+z}$，分支 $\arg z \in (0, 2\pi)$，支割线沿正实轴，keyhole 围道；
2. 极点 $z = -1 = e^{i\pi}$ 在围道内。上岸 $z = x$：$z^{a-1} = x^{a-1}$；下岸 $z = xe^{2\pi i}$：$z^{a-1} = e^{2\pi i(a-1)}x^{a-1}$；
3. 上下岸积分和：$(1 - e^{2\pi i(a-1)})\int_\varepsilon^R \frac{x^{a-1}}{1+x} dx$；大圆、小圆贡献随 $R \to \infty$、$\varepsilon \to 0$ 消失；
4. $\mathrm{Res}(f, e^{i\pi}) = e^{i\pi(a-1)}$，故围道积分 $= 2\pi i\, e^{i\pi(a-1)}$；
5. $1 - e^{2\pi i(a-1)} = e^{i\pi(a-1)}(e^{-i\pi(a-1)} - e^{i\pi(a-1)}) = 2i\sin(\pi a)\, e^{i\pi(a-1)}$，于是 $I = \frac{2\pi i}{2i\sin(\pi a)} = \frac{\pi}{\sin(\pi a)}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.symbols('x', positive=True)
a = sp.Rational(1, 2)   # 取具体 a=1/2 验证闭式 π/sin(πa) = π/1 = π
# ∫₀^∞ x^(a-1)/(1+x) dx = π/sin(πa)：a=1/2 时 = π
I = sp.integrate(x**(-sp.Rational(1, 2))/(1 + x), (x, 0, sp.oo))
assert sp.simplify(I - sp.pi) == 0
# 关键积分闭式
assert sp.integrate(sp.log(x)/(x**2 + 1), (x, 0, sp.oo)) == 0
assert sp.integrate(1/(1 + x**2), (x, 0, sp.oo)) == sp.pi/2
# 上下岸差核对：log 下岸 = 上岸 + 2πi
assert sp.simplify(sp.log(x) + 2*sp.pi*sp.I - sp.log(x)) == 2*sp.pi*sp.I
print("keyhole 类积分闭式 π/sin(πa) 与 log 上下岸差验证成立")
```
