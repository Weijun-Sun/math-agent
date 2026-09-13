# Frenet标架方程与空间曲线曲率挠率计算

## 板块 1：核心定理与公式闭式
1. **弧长参数化与 Frenet 标架**：设 $\alpha(s)$ 为弧长参数化的空间曲线（$|\alpha'(s)|\equiv 1$），定义单位切向量 $\mathbf{T}=\alpha'$，主法向量 $\mathbf{N}=\alpha''/|\alpha''|$（要求 $\alpha''\neq 0$），副法向量 $\mathbf{B}=\mathbf{T}\times\mathbf{N}$。
2. **曲率与挠率定义**：
   $$\kappa(s)=|\alpha''(s)|,\qquad \tau(s)=-\mathbf{B}'(s)\cdot\mathbf{N}(s)$$
3. **Frenet–Serret 方程**：
   $$\mathbf{T}'=\kappa\mathbf{N},\qquad \mathbf{N}'=-\kappa\mathbf{T}+\tau\mathbf{B},\qquad \mathbf{B}'=-\tau\mathbf{N}$$
   即系数矩阵 $\begin{pmatrix}0&\kappa&0\\-\kappa&0&\tau\\0&-\tau&0\end{pmatrix}$ 为反称矩阵。
4. **一般参数曲率挠率公式**（$\alpha(t)$ 非弧长参数）：
   $$\kappa=\frac{|\alpha'\times\alpha''|}{|\alpha'|^3},\qquad \tau=\frac{(\alpha'\times\alpha'')\cdot\alpha'''}{|\alpha'\times\alpha''|^2}=\frac{\det(\alpha',\alpha'',\alpha''')}{|\alpha'\times\alpha''|^2}$$

## 板块 2：判定条件与触发特征
- 题面给出空间曲线的参数方程（螺旋线、挠曲线等），要求计算曲率、挠率或 Frenet 标架；
- 出现"曲率、挠率、密切平面、法平面、从切平面、Frenet 标架"等关键词；
- 需要判断曲线是否为平面曲线（挠率恒为 0）或圆（曲率常数且挠率为 0）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **求导**：计算 $\alpha'(t), \alpha''(t), \alpha'''(t)$；
2. **叉积**：计算 $\alpha'\times\alpha''$ 及其模长 $|\alpha'\times\alpha''|$；
3. **代入公式**：$\kappa=|\alpha'\times\alpha''|/|\alpha'|^3$，$\tau=\det(\alpha',\alpha'',\alpha''')/|\alpha'\times\alpha''|^2$；
4. **（若为弧长参数）** 直接 $\kappa=|\alpha''|$，$\mathbf{B}=\mathbf{T}\times\mathbf{N}$，$\tau=-\mathbf{B}'\cdot\mathbf{N}$。

## 板块 4：反例与边界陷阱
- **直线**：$\alpha''\equiv 0$，曲率 $\kappa=0$ 但主法向量 $\mathbf{N}$ 未定义，Frenet 标架不存在；
- **曲率符号**：$\kappa\ge 0$ 恒非负，但挠率 $\tau$ 可正可负，正负号区分右旋/左旋螺旋；
- **归一化**：非弧长参数若误用 $\kappa=|\alpha''|$ 会漏掉 $|\alpha'|^3$ 因子。

## 板块 5：经典竞赛范例
**题目**：求圆柱螺旋线 $\alpha(t)=(a\cos t, a\sin t, bt)$（$a,b>0$）的曲率与挠率。
**解析**：
1. $\alpha'=(-a\sin t, a\cos t, b)$，$|\alpha'|=\sqrt{a^2+b^2}$；
2. $\alpha''=(-a\cos t,-a\sin t,0)$，$\alpha'''=(a\sin t,-a\cos t,0)$；
3. $\alpha'\times\alpha''=(ab\sin t,-ab\cos t,a^2)$，$|\alpha'\times\alpha''|=a\sqrt{a^2+b^2}$；
4. $\kappa=\dfrac{a\sqrt{a^2+b^2}}{(a^2+b^2)^{3/2}}=\dfrac{a}{a^2+b^2}$；
5. $\det(\alpha',\alpha'',\alpha''')=a^2b$，故 $\tau=\dfrac{a^2b}{a^2(a^2+b^2)}=\dfrac{b}{a^2+b^2}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
t, a, b = sp.symbols('t a b', positive=True)
alpha = sp.Matrix([a*sp.cos(t), a*sp.sin(t), b*t])
alpha_d = sp.diff(alpha, t)
alpha_dd = sp.diff(alpha_d, t)
alpha_ddd = sp.diff(alpha_dd, t)
cross = alpha_d.cross(alpha_dd)
kappa = cross.norm() / alpha_d.norm()**3
tau = alpha_d.dot(alpha_dd.cross(alpha_ddd)) / cross.dot(cross)
vals = {a: 3, b: 4, t: sp.pi/5}
assert abs(kappa.subs(vals).evalf() - sp.Rational(3, 25)) < 1e-12
assert abs(tau.subs(vals).evalf() - sp.Rational(4, 25)) < 1e-12
print("✅ 螺旋线曲率 κ=a/(a^2+b^2)=3/25、挠率 τ=b/(a^2+b^2)=4/25 断言成立")
```
