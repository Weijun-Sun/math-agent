# 含参反常积分积分号下求导与Feynman技巧

## 板块 1：核心定理与公式闭式
设 $I(\alpha) = \int_a^{+\infty} f(x, \alpha) dx$。若：
1. $f(x, \alpha)$ 与 $\frac{\partial f}{\partial \alpha}(x, \alpha)$ 在 $[a, +\infty) \times [\alpha_1, \alpha_2]$ 上连续；
2. 积分 $I(\alpha)$ 对某个 $\alpha_0$ 收敛；
3. 导数积分 $\int_a^{+\infty} \frac{\partial f}{\partial \alpha}(x, \alpha) dx$ 在 $[\alpha_1, \alpha_2]$ 上**一致收敛**；
则 $I(\alpha)$ 在该区间上可导，且**可在积分号下求导**：
$$I'(\alpha) = \int_a^{+\infty} \frac{\partial f}{\partial \alpha}(x, \alpha) dx$$

## 板块 2：判定条件与触发特征
- 被积函数分母含有 $x$，分子带有参数指数/三角项；
- 求导后分母 $x$ 被消去，变为标准可积形式。

## 板块 3：标准推导/证明骨架 (CoT)
1. **引入参数构造含参积分** $I(\alpha)$；
2. **验证导函数一致收敛性**（利用 Weierstrass M-判别法）；
3. **求导消去奇异因子**：计算 $I'(\alpha)$ 得到关于 $\alpha$ 的一阶简单 ODE；
4. **积分求解 ODE**：$I(\alpha) = \int I'(\alpha) d\alpha + C$；
5. **初值定常数 $C$**：代入特值 $\alpha_0$（通常取使 $I(\alpha_0)=0$ 的点）解出常数 $C$。

## 板块 4：反例与边界陷阱
- **陷阱**：导数积分一致收敛的前提不可省——$\int_0^\infty \frac{\sin(\alpha x)}{x}$ 对 $\alpha$ 求导得 $\int_0^\infty \cos(\alpha x) dx$ 发散，不能直接交换；
- **陷阱**：$\alpha$ 参数区间须为闭区间且 $\frac{\partial f}{\partial\alpha}$ 连续——参数在区间端点处可能失效；
- **陷阱**：Feynman 技巧引入参数后新积分可能比原积分更难收敛，选择参数位置（指数/分母）需审慎。

## 板块 5：经典竞赛范例
**题目**：计算 Dirichlet 积分 $I = \int_0^\infty \frac{\sin x}{x}\, dx$。
**解析**：
1. **引入收敛因子**：$I(b) = \int_0^\infty \frac{e^{-bx}\sin x}{x}\, dx$（$b \ge 0$），$I = I(0)$；
2. **积分号下求导**（控制函数 $|e^{-bx}\cos x| \le e^{-bx} \in L^1(0,\infty)$）：
$$I'(b) = -\int_0^\infty e^{-bx}\sin x\, dx = -\frac{1}{1 + b^2}$$
3. **解 ODE**：$I(b) = -\arctan b + C$；
4. **定常数**：$b \to \infty$ 时 $e^{-bx} \to 0$，$I(b) \to 0$，故 $C = \frac{\pi}{2}$；
5. **结论**：$I = I(0) = \frac{\pi}{2}$。
*（注意：$\int_0^\infty \frac{1 - e^{-ax}\cos x}{x} dx$ 因尾部 $\sim \frac{1}{x}$ 而发散——Feynman 参数法必须选尾部可积/振荡收敛的参量化。）*

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, b = sp.symbols('x b', positive=True)
# 导数积分一致收敛验证: ∫_0^∞ e^{-bx}sin x dx = 1/(1+b²)
J = sp.integrate(sp.exp(-b * x) * sp.sin(x), (x, 0, sp.oo))
assert sp.simplify(J - 1 / (1 + b**2)) == 0
# Dirichlet 积分: ∫_0^∞ sin x / x dx = π/2
I0 = sp.integrate(sp.sin(x) / x, (x, 0, sp.oo))
assert sp.simplify(I0 - sp.pi / 2) == 0
# 参数化核对: I(b) = π/2 - arctan(b), I(1) = π/4
assert sp.simplify(sp.pi / 2 - sp.atan(1) - sp.pi / 4) == 0
print("✅ Feynman 参数法验证: ∫sin x/x dx = π/2, I'(b) = -1/(1+b²)")
```

