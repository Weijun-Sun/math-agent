# 定积分几何应用与Simpson拟柱体体积公式

## 板块 1：核心定理与公式闭式
1. **平行截面面积法定积分求体积**：
   若立体在 $z \in [a, b]$ 间任一点 $z$ 处的垂直截面面积为连续函数 $S(z)$，则立体体积为：
   $$V = \int_a^b S(z) dz$$
2. **Simpson 拟柱体体积公式（Prismoidal Formula）**：
   若 $S(z)$ 为次数**不超过 3 次**的多项式（即 $S(z) = az^3 + bz^2 + cz + d$），且立体高度为 $h = b - a$，则定积分严格精确满足：
   $$V = \frac{h}{6} (B + 4M + T)$$
   其中 $B = S(a)$（下底截面积），$M = S(\frac{a+b}{2})$（中截面积），$T = S(b)$（上底截面积）。
3. **Simpson 积分代数精度引理**：Simpson 抛物线积分公式对于所有三次及以下多项式代数精度为 3（代数误差余项为 0），无截断误差。

## 板块 2：判定条件与触发特征
- 题面给出截面面积函数为多项式或二次曲面截面，求体积闭式；
- 涉及圆锥（$S(z) \propto z^2$）、棱台、球体（$S(z) = \pi(R^2-z^2)$）、椭球体截面体积证明。

## 板块 3：标准推导/证明骨架 (CoT)
1. **建立对称坐标系**：令区间为 $[-h/2, h/2]$，截面设为 $S(z) = az^3 + bz^2 + cz + d$；
2. **直接积分求真值**：
   $$V = \int_{-h/2}^{h/2} (az^3 + bz^2 + cz + d) dz = 2 \int_0^{h/2} (bz^2 + d) dz = 2 \left[ \frac{b}{3}\left(\frac{h}{2}\right)^3 + d\left(\frac{h}{2}\right) \right] = \frac{b h^3}{12} + dh$$
   （奇次项 $az^3, cz$ 在对称区间积分为 0 消去）；
3. **计算截面特征值**：
   - 下底 $B = S(-h/2) = -a(h/2)^3 + b(h/2)^2 - c(h/2) + d$；
   - 上底 $T = S(h/2) = a(h/2)^3 + b(h/2)^2 + c(h/2) + d \implies B + T = \frac{b h^2}{2} + 2d$；
   - 中截面 $M = S(0) = d$；
4. **代入 Simpson 线性组合**：
   $$\frac{h}{6}(B + 4M + T) = \frac{h}{6} \left( \frac{bh^2}{2} + 2d + 4d \right) = \frac{h}{6} \left( \frac{bh^2}{2} + 6d \right) = \frac{bh^3}{12} + dh$$
5. **两式比对**：定积分真值与 $\frac{h}{6}(B+4M+T)$ 恒等成立，证明完毕。

## 板块 4：反例与边界陷阱
- **陷阱**：若 $S(z)$ 次数 $\ge 4$（如 $S(z) = z^4$），Simpson 公式存在截断误差 $\frac{h^5}{2880} S^{(4)}(\xi)$，不可直接代入。

## 板块 5：经典竞赛范例（圆锥与球体特化推导）
1. **球体（半径 $R$）**：
   - 高度 $h = 2R$；端点截面 $B = 0, T = 0$；中截面（大圆）$M = \pi R^2$；
   - 代入公式：$V = \frac{2R}{6}(0 + 4\pi R^2 + 0) = \frac{4}{3}\pi R^3$。
2. **圆锥（高 $h$，底面积 $A$）**：
   - 顶点 $T = 0$，底面 $B = A$；中截面半径减半 $\implies M = A/4$；
   - 代入公式：$V = \frac{h}{6}(A + 4(A/4) + 0) = \frac{h}{6}(2A) = \frac{1}{3}Ah$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
z, h, a, b, c, d = sp.symbols('z h a b c d')
S = a*z**3 + b*z**2 + c*z + d
# 真实积分
V_true = sp.integrate(S, (z, -h/2, h/2))
# Simpson 表达式
B = S.subs(z, -h/2)
M = S.subs(z, 0)
T = S.subs(z, h/2)
V_simpson = sp.simplify(h * (B + 4*M + T) / 6)
assert sp.simplify(V_true - V_simpson) == 0
print("Simpson 拟柱体公式断言精确成立:", V_simpson)
```
