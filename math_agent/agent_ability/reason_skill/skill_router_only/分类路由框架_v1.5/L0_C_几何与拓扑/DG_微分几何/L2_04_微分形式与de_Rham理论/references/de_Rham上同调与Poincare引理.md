# de_Rham上同调与Poincare引理

## 板块 1：核心定理与公式闭式
1. **闭形式与恰当形式**：$d\omega=0$ 称 $\omega$ 闭；$\omega=d\eta$ 称 $\omega$ 恰当；由 $d^2=0$，恰当必闭。
2. **Poincaré 引理**：在**可缩（星形）开集**上，每个闭形式都恰当：$d\omega=0\Rightarrow \exists\eta,\ \omega=d\eta$。
3. **de Rham 上同调**：
   $$H^k_{dR}(M)=\frac{\{\text{闭 }k\text{-形式}\}}{\{\text{恰当 }k\text{-形式}\}}=\frac{Z^k(M)}{B^k(M)}$$
4. **基本例**：
   $$H^0(M)\cong\mathbb{R}^{\pi_0(M)},\qquad H^n(\mathbb{R}^n)=0\ (n\ge1),\qquad H^1(S^1)\cong\mathbb{R}$$

## 板块 2：判定条件与触发特征
- 题面要求判断形式闭/恰当，或计算某流形的 de Rham 上同调维数；
- 出现"闭形式、恰当形式、Poincaré 引理、上同调、原函数（势函数）、拓扑阻碍"等关键词；
- 出现 $S^1$ 上 $d\theta$、$\mathbb{R}^2\setminus\{0\}$ 上角形式等经典反例。

## 板块 3：标准推导/证明骨架 (CoT)
1. **判闭**：直接计算 $d\omega$ 是否为 0；
2. **判恰当**：在可缩区域用 Poincaré 引理构造原函数，或直接积分；
3. **算上同调**：利用 Mayer–Vietoris 或同伦不变性（$H^k$ 是同伦不变量）分解空间；
4. **结论**：给出 $H^k(M)$ 的维数或具体代表。

## 板块 4：反例与边界陷阱
- **闭未必恰当**：$S^1$ 上的 $d\theta$ 闭但不恰当（全局不存在单值角度函数），$H^1(S^1)\cong\mathbb{R}\neq0$；
- **Poincaré 引理局限**：只在可缩/星形开集成立，有洞的区域（如 $\mathbb{R}^2\setminus\{0\}$）闭形式可能非恰当；
- **恰当必闭**：反之不成立，两者差异正是上同调。

## 板块 5：经典竞赛范例
**题目**：验证 $\mathbb{R}^2\setminus\{0\}$ 上的形式 $\omega=\dfrac{-y\,dx+x\,dy}{x^2+y^2}$ 是闭形式但非恰当形式。
**解析**：
1. 令 $P=\frac{-y}{x^2+y^2}$，$Q=\frac{x}{x^2+y^2}$，则 $d\omega=\left(\frac{\partial Q}{\partial x}-\frac{\partial P}{\partial y}\right)dx\wedge dy$；
2. 计算 $\frac{\partial Q}{\partial x}=\frac{y^2-x^2}{(x^2+y^2)^2}$，$\frac{\partial P}{\partial y}=\frac{y^2-x^2}{(x^2+y^2)^2}$，故 $d\omega=0$，$\omega$ 闭；
3. 沿单位圆 $x=\cos t,y=\sin t$，$\oint\omega=\int_0^{2\pi}dt=2\pi\neq0$；
4. 若 $\omega=df$ 恰当，则由 Stokes 定理 $\oint\omega=\oint df=0$，矛盾，故 $\omega$ 非恰当。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', real=True)
P = -y/(x**2 + y**2)
Q = x/(x**2 + y**2)
domega = sp.simplify(sp.diff(Q, x) - sp.diff(P, y))
assert domega == 0  # ω 是闭形式
# 沿单位圆积分 = 2π ≠ 0, 故 ω 非恰当(拓扑阻碍)
t = sp.symbols('t', real=True)
x_c, y_c = sp.cos(t), sp.sin(t)
dx_c, dy_c = sp.diff(x_c, t), sp.diff(y_c, t)
line_int = sp.integrate(P.subs({x: x_c, y: y_c})*dx_c + Q.subs({x: x_c, y: y_c})*dy_c, (t, 0, 2*sp.pi))
assert abs(sp.N(line_int) - 2*sp.pi) < 1e-12
print("✅ ω 在 R^2\\{0} 上闭(dω=0)但非恰当(∮ω=2π≠0) 断言成立")
```
