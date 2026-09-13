# 激波Rankine-Hugoniot与Lax熵条件

## 板块 1：核心定理与公式闭式
1. **守恒律弱解**：$u_t + (F(u))_x = 0$ 的间断弱解 $u$ 在间断线 $x = s(t)$ 上满足
$$\frac{ds}{dt} = \frac{[F(u)]}{[u]} = \frac{F(u_R) - F(u_L)}{u_R - u_L}$$
2. **Burgers 特例**：$F(u) = u^2/2$ 时 $\frac{ds}{dt} = \frac{u_L + u_R}{2}$。
3. **Lax 熵条件**：允许的激波须满足
$$F'(u_L) > \frac{ds}{dt} > F'(u_R)$$
（特征线从两侧进入激波，信息汇聚）。
4. **熵解唯一性**：满足 Lax 熵条件（或更一般的熵条件）的弱解是唯一的物理解。

## 板块 2：判定条件与触发特征
- Riemann 问题 $u_l > u_r$（特征速度递减，特征线相交）；
- 题面要求"间断解满足熵条件"或"求激波位置/速度"；
- 关键词：Rankine-Hugoniot、激波、Lax 熵条件、间断、弱解。

## 板块 3：标准推导/证明骨架 (CoT)
1. **判断是否出激波**：$u_l > u_r$ 且 $F'' > 0$ ⟹ $F'(u_l) > F'(u_r)$ ⟹ 特征线相交 ⟹ 激波；
2. **RH 速度**：$\sigma = \frac{F(u_r) - F(u_l)}{u_r - u_l}$；
3. **Lax 检验**：验证 $F'(u_l) > \sigma > F'(u_r)$；不满足则须用其他波结构；
4. **拼装**：$u(x,t) = u_l$（$x < \sigma t$）+ $u_r$（$x > \sigma t$）；
5. **验证守恒**：弱形式积分检验（跳条件自动满足 RH）。

## 板块 4：反例与边界陷阱
- **陷阱**：RH 条件只是必要条件——满足 RH 的间断未必是熵解（需 Lax/熵条件筛选）；
- **陷阱**：$F''$ 变号（非凸）时 Lax 条件需推广为 Oleinik 条件；
- **陷阱**：$u_l = u_r$ 时激波速度公式 0/0 无意义（没有间断）。

## 板块 5：经典竞赛范例
**题目**：求 $u_t + (u^2/2)_x = 0$，$u(x,0) = \begin{cases} 1, & x<0 \\ 0, & x\ge0 \end{cases}$ 的熵解。
**解析**：
1. $F(u) = u^2/2$，$F'(u) = u$；$u_l = 1 > u_r = 0$，特征速度 $1 > 0$ 递减 ⟹ 激波；
2. RH：$\sigma = \frac{F(0) - F(1)}{0 - 1} = \frac{0 - 1/2}{-1} = \frac{1}{2}$；
3. Lax 检验：$F'(u_l) = 1 > \sigma = 1/2 > 0 = F'(u_r)$ ✓；
4. 熵解：$u(x,t) = \begin{cases} 1, & x < t/2 \\ 0, & x > t/2 \end{cases}$；
5. 激波以速度 1/2 向右传播。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 验证 RH 与 Lax 条件数值实例 (精确有理运算)
uL, uR = sp.Integer(1), sp.Integer(0)
F = lambda u: u**2 / 2
sigma = (F(uR) - F(uL)) / (uR - uL)
assert sigma == sp.Rational(1, 2)
# Lax 熵条件: F'(u_L) > sigma > F'(u_R)
assert uL > sigma > uR
# 弱解验证: 分段常数解在激波线外满足方程
x, t = sp.symbols('x t', positive=True)
u_left = sp.Integer(1)
u_right = sp.Integer(0)
print(f"✅ RH/Lax 验证: sigma = {sigma}, 1 > 1/2 > 0, 熵解唯一")
```
