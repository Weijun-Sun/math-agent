# Euler-Lagrange方程与泛函极值

## 板块 1：核心定理与公式闭式
1. **泛函极值的 Euler–Lagrange 方程**：泛函
   $$J[y]=\int_a^b F(x,y,y')\,dx,\qquad y(a)=A,\ y(b)=B$$
   的极值曲线满足
   $$\frac{\partial F}{\partial y}-\frac{d}{dx}\left(\frac{\partial F}{\partial y'}\right)=0$$
2. **Beltrami 恒等式**（$F$ 不显含 $x$，即 $F=F(y,y')$）：
   $$F-y'\frac{\partial F}{\partial y'}=C\quad(\text{常数})$$
3. **不含 $y$ 的首次积分**（$F=F(x,y')$）：$\dfrac{\partial F}{\partial y'}=C$。
4. **变分基本引理**：若 $\int_a^b g(x)\eta(x)\,dx=0$ 对所有 $\eta\in C_c^\infty(a,b)$ 成立，则 $g\equiv 0$。

## 板块 2：判定条件与触发特征
- 最速降线、短程线、等周问题、悬链线等经典变分问题；
- 求泛函极值 / 变分法 / Euler–Lagrange 方程；
- 含约束（等周、Lagrange 乘子）的变分。

## 板块 3：标准推导/证明骨架 (CoT)
1. 设扰动 $y+\varepsilon\eta$，$\eta(a)=\eta(b)=0$。
2. 一阶变分：
   $$\delta J=\int_a^b\left(\frac{\partial F}{\partial y}\eta+\frac{\partial F}{\partial y'}\eta'\right)dx$$
3. 第二项分部积分并利用边界条件得
   $$\delta J=\int_a^b\left[\frac{\partial F}{\partial y}-\frac{d}{dx}\frac{\partial F}{\partial y'}\right]\eta\,dx$$
4. 由变分基本引理得 Euler–Lagrange 方程。
5. Beltrami：由链式法则与 E–L 方程，$\frac{d}{dx}\left(F-y'F_{y'}\right)=y'\left(F_y-\frac{d}{dx}F_{y'}\right)=0$。

## 板块 4：反例与边界陷阱
- E–L 方程只是极值的**必要条件**，非充分；需二阶变分 / Legendre 条件 $F_{y'y'}\ge0$ 判极小。
- 泛函可能**无界**（极值不存在），需验证下半连续性与强制性。
- 边界条件不同会改变方程：自由端点需满足自然边界条件 $\partial F/\partial y'=0$。

## 板块 5：经典竞赛范例
**题目**：在竖直平面内求连接 $O(0,0)$ 与 $A(a,b)$（$a,b>0$，$y$ 轴向下）的曲线，使质点无摩擦下滑所用时间最短（最速降线）。
**解析**：
1. 时间泛函：$T=\int_0^a\frac{\sqrt{1+(y')^2}}{\sqrt{2gy}}\,dx$，取 $F(y,y')=\frac{\sqrt{1+(y')^2}}{\sqrt y}$（略去常数因子）。
2. $F$ 不显含 $x$，用 Beltrami 恒等式：$F-y'F_{y'}=C$。
3. 计算得 $\dfrac{1}{\sqrt y\sqrt{1+(y')^2}}=C$，即 $y(1+(y')^2)=C'$（常数）。
4. 解为摆线（旋轮线）：$x=r(\theta-\sin\theta),\ y=r(1-\cos\theta)$，且满足 $y(1+(y')^2)=2r$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
theta, r = sp.symbols('theta r', positive=True)
x = r*(theta - sp.sin(theta))
y = r*(1 - sp.cos(theta))
dydx = sp.simplify(sp.diff(y, theta)/sp.diff(x, theta))
# Beltrami 首次积分：y(1 + (y')²) = 2r（常数）
expr = sp.trigsimp(y*(1 + dydx**2))
assert sp.simplify(expr - 2*r) == 0
print("✅ 最速降线（摆线）满足 Beltrami 首次积分 y(1+y'²)=2r")
```
