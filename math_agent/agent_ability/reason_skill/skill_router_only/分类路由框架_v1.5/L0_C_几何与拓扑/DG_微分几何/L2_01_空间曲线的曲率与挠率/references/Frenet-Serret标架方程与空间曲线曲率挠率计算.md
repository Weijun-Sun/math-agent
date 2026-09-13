# Frenet-Serret标架方程与空间曲线曲率挠率计算

## 板块 1：核心定理与公式闭式
1. **Frenet-Serret 标架微分公式 (自然弧长参数 $s$)**：
   设 $r(s)$ 为正则空间曲线，$t(s) = r'(s)$ 为单位切向量，$n(s) = \frac{t'(s)}{\|t'(s)\|}$ 为主法向量，$b(s) = t(s) \times n(s)$ 为副法向量。则：
   $$\begin{pmatrix} t' \\ n' \\ b' \end{pmatrix} = \begin{pmatrix} 0 & \kappa & 0 \\ -\kappa & 0 & \tau \\ 0 & -\tau & 0 \end{pmatrix} \begin{pmatrix} t \\ n \\ b \end{pmatrix}$$
   其中 $\kappa(s) = \|t'(s)\| \ge 0$ 为**曲率**，$\tau(s) = -b'(s) \cdot n(s)$ 为**挠率**。
2. **任意参数 $t$ 下的曲率与挠率计算通用公式**：
   $$\kappa(t) = \frac{\|r'(t) \times r''(t)\|}{\|r'(t)\|^3}, \quad \tau(t) = \frac{(r'(t), r''(t), r'''(t))}{\|r'(t) \times r''(t)\|^2} = \frac{\det(r', r'', r''')}{\|r' \times r''\|^2}$$
3. **空间曲线基本定理**：
   在刚体运动下，空间曲线由其光滑曲率函数 $\kappa(s) > 0$ 与挠率函数 $\tau(s)$ 唯一确定。
   - 平面曲线 $\iff \tau(s) \equiv 0$；
   - 直线 $\iff \kappa(s) \equiv 0$；
   - 圆柱螺线 $\iff \kappa(s) = \text{const} > 0$ 且 $\tau(s) = \text{const} \ne 0$。

## 板块 2：判定条件与触发特征
- 题面给出空间圆柱螺线 $r(t) = (a\cos t, a\sin t, bt)$ 求标架与曲率挠率；
- 证明曲线落在同一平面或球面上的充要条件（$\frac{\tau}{\kappa} + (\frac{1}{\kappa}' \frac{1}{\tau})' = 0$）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **求一阶、二阶、三阶导向量**：计算 $r'(t), r''(t), r'''(t)$；
2. **计算向量叉积**：求 $r' \times r''$ 及范数 $\|r' \times r''\|$；
3. **计算三阶混合积行列式**：$\det(r', r'', r''')$；
4. **代入公式求 $\kappa(t)$ 与 $\tau(t)$**。

## 板块 4：反例与边界陷阱
- **拐点处标架退化陷阱**：在曲率 $\kappa(s) = 0$ 的点处，主法向量 $n(s)$ 与副法向量 $b(s)$ 无定义，Frenet 标架退化。

## 板块 5：经典竞赛范例
**题目**：计算圆柱螺线 $r(t) = (a\cos t, a\sin t, bt)$（$a > 0$）的曲率 $\kappa$ 与挠率 $\tau$。
**解析**：
1. $r'(t) = (-a\sin t, a\cos t, b) \implies \|r'\| = \sqrt{a^2 + b^2} = c$；
2. $r''(t) = (-a\cos t, -a\sin t, 0)$；
3. $r' \times r'' = (ab\sin t, -ab\cos t, a^2) \implies \|r' \times r''\| = \sqrt{a^2 b^2 + a^4} = a \sqrt{a^2 + b^2} = a c$；
4. $r'''(t) = (a\sin t, -a\cos t, 0) \implies \det(r', r'', r''') = (r' \times r'') \cdot r''' = a^2 b \sin^2 t + a^2 b \cos^2 t = a^2 b$；
5. $\kappa = \frac{a c}{c^3} = \frac{a}{a^2 + b^2}$；$\tau = \frac{a^2 b}{(a c)^2} = \frac{b}{a^2 + b^2}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
t, a, b = sp.symbols('t a b', positive=True)
r = sp.Matrix([a*sp.cos(t), a*sp.sin(t), b*t])
dr = r.diff(t)
ddr = r.diff(t, 2)
dddr = r.diff(t, 3)
cross_prod = dr.cross(ddr)
kappa = cross_prod.norm() / dr.norm()**3
tau = cross_prod.dot(dddr) / cross_prod.norm()**2
assert sp.simplify(kappa - a/(a**2 + b**2)) == 0
assert sp.simplify(tau - b/(a**2 + b**2)) == 0
print("✅ 圆柱螺线曲率与挠率 SymPy 符号代数断言完全吻合！")
```
