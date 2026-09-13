# Sturm-Liouville特征值问题与正交性

## 板块 1：核心定理与公式闭式
1. **正则 Sturm-Liouville 问题 (Regular SL Problem)**：
   $$L y = \lambda w y,\qquad L = -\frac{d}{dx}\Big(p(x)\frac{d}{dx}\Big) + q(x),\quad p > 0,\ w > 0$$
   带分离边界条件 $\alpha_1 y(a) + \beta_1 y'(a) = 0$、$\alpha_2 y(b) + \beta_2 y'(b) = 0$。
2. **自伴性 (Self-adjointness)**：在分离边界条件下，SL 算子 $L$ 是自伴的：
   $$\langle Lu, v\rangle = \langle u, Lv\rangle,\qquad \langle u, v\rangle = \int_a^b u(x)v(x)\,dx$$
   证明要点：分部积分后边界项 $[p(uv' - u'v)]_a^b = 0$（由边界条件使端点的 Wronskian 为 0）。
3. **特征值实、特征函数正交**：
   若 $L\varphi_m = \lambda_m w\varphi_m$、$L\varphi_n = \lambda_n w\varphi_n$（$\lambda_m \ne \lambda_n$），则
   $$\int_a^b \varphi_m(x)\varphi_n(x)\,w(x)\,dx = 0\qquad(\text{关于权 } w \text{ 正交})$$
   推导：$\langle L\varphi_m, \varphi_n\rangle - \langle\varphi_m, L\varphi_n\rangle = (\lambda_m - \lambda_n)\int w\varphi_m\varphi_n = 0$（自伴性使左边为 0）。
4. **特征值实（Rayleigh 商）**：
   $$\lambda = \frac{\langle L\varphi, \varphi\rangle}{\langle w\varphi, \varphi\rangle} = \frac{\int (p\varphi'^2 + q\varphi^2)\,dx}{\int w\varphi^2\,dx} \in \mathbb{R}$$
   分子分部积分后为实数，分母 $\int w\varphi^2 > 0$。

## 板块 2：判定条件与触发特征
- 正则 SL 问题 $-(py')' + qy = \lambda w y$ 带分离边界条件；
- 要求证明不同特征值对应特征函数关于权 $w$ 正交；
- 要求证明特征值全为实数；
- 经典实例：Legendre（$((1-x^2)y')' = \lambda y$，权 1）、Hermite（$y'' - 2xy' = \lambda y$，权 $e^{-x^2}$）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写算子与自伴性**：写出 $L = -(p\,\cdot')' + q$ 与边界条件；分部积分证 $\langle Lu, v\rangle = \langle u, Lv\rangle$，**显式说明边界项 $[p(uv'-u'v)]_a^b = 0$**（由边条件推出端点的 Wronskian 为 0）；
2. **列特征方程**：$L\varphi_m = \lambda_m w\varphi_m$、$L\varphi_n = \lambda_n w\varphi_n$；
3. **内积相减**：$\langle L\varphi_m, \varphi_n\rangle - \langle\varphi_m, L\varphi_n\rangle$，左边用自伴性为 0，右边代入得 $(\lambda_m - \lambda_n)\int w\varphi_m\varphi_n = 0$；
4. **正交结论**：$\lambda_m \ne \lambda_n \Rightarrow \int w\varphi_m\varphi_n\,dx = 0$；
5. **特征值实**：用 Rayleigh 商 $\lambda = \frac{\int(p\varphi'^2 + q\varphi^2)}{\int w\varphi^2}$（分子分部积分后实、分母正）。

## 板块 4：反例与边界陷阱
- **边界项为 0 未证**：自伴性成立的实质是分部积分边界项 $[pW]_a^b = 0$；只断言"SL 算子自伴"不证边界项是证明不完整；
- **权函数位置错**：$\langle L\varphi_m, \varphi_n\rangle = \lambda_m\int w\varphi_m\varphi_n$，$w$ 在 $L\varphi_m$ 侧（$\lambda_m$ 配 $\int w\varphi_m\varphi_n$），两式相减时别把 $w$ 放错；
- **$q$ 项相消漏**：内积相减时 $q$ 项（$\int q\varphi_m\varphi_n$）在两边相同应消去，只剩 $p$ 项配成 Wronskian 导数；
- **端点 Wronskian 用边界条件验证**：$\alpha_1\varphi(a) + \beta_1\varphi'(a) = 0$ 与同式对 $\varphi_n$ 成立，解出比值相等推 $p(\varphi_m\varphi_n' - \varphi_m'\varphi_n)|_a = 0$；
- **只断言自伴不证**：正交性的前提是自伴，须给分部积分完整链条。

## 板块 5：经典竞赛范例
**题目**：证明正则 SL 问题 $-(py')' + qy = \lambda wy$（分离边界）的不同特征函数关于权 $w$ 正交。
**解析**：
1. $L\varphi_m = \lambda_m w\varphi_m$、$L\varphi_n = \lambda_n w\varphi_n$；
2. 计算 $\int_a^b \varphi_n(L\varphi_m)\,dx - \int_a^b \varphi_m(L\varphi_n)\,dx$：代入 $L$ 后 $q$ 项相消，得 $\int [\varphi_m(p\varphi_n')' - \varphi_n(p\varphi_m')']\,dx = [p(\varphi_m\varphi_n' - \varphi_m'\varphi_n)]_a^b$；
3. 用边界条件验证端点处 Wronskian 为 0（$\alpha\varphi + \beta\varphi' = 0$ 两式联立），上式 $= 0$；
4. 左边 $= \lambda_m\int w\varphi_m\varphi_n - \lambda_n\int w\varphi_m\varphi_n = (\lambda_m - \lambda_n)\int w\varphi_m\varphi_n = 0$；
5. $\lambda_m \ne \lambda_n \Rightarrow \int w\varphi_m\varphi_n\,dx = 0$ ✓。

**题目**：证明特征值 $\lambda$ 为实数。
**解析**：
1. 取 $L\varphi = \lambda w\varphi$，两边与 $\varphi$ 内积：$\lambda = \frac{\langle L\varphi, \varphi\rangle}{\langle w\varphi, \varphi\rangle}$；
2. 分子 $\int \varphi(-(p\varphi')' + q\varphi)\,dx = \int(p\varphi'^2 + q\varphi^2)\,dx$（分部积分，边界项 0）为实数；
3. 分母 $\int w\varphi^2\,dx > 0$ 为实数，故 $\lambda \in \mathbb{R}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.symbols('x')

# 经典 SL: -u''=λu, u(0)=u(1)=0 -> λ=(nπ)^2, u_n=sin(nπx)
n = sp.symbols('n', integer=True)
lam = (n*sp.pi)**2
u_n = sp.sin(n*sp.pi*x)
assert sp.simplify(-sp.diff(u_n, x, 2) - lam*u_n) == 0
print("OK 特征值 λ=(nπ)^2, 特征函数 sin(nπx)")

# 不同特征函数正交: ∫_0^1 sin(mπx) sin(nπx) dx = 0 (m≠n)
m = sp.symbols('m', integer=True)
u_m = sp.sin(m*sp.pi*x)
orth = sp.integrate(u_m*u_n, (x, 0, 1))
assert orth.subs({m: 1, n: 2}) == 0
assert orth.subs({m: 1, n: 3}) == 0
print("OK 正交性: ∫ sin(mπx)sin(nπx)=0 (m≠n)")

# Legendre: ∫_{-1}^1 P1 P2 dx = 0
P1 = x
P2 = sp.Rational(3,2)*x**2 - sp.Rational(1,2)
assert sp.simplify(sp.integrate(P1*P2, (x, -1, 1))) == 0
print("OK Legendre 正交: ∫_{-1}^1 P1 P2 dx = 0")

# 自伴边界项: 对 -u''=λu, u(0)=u(1)=0, 端点 Wronskian 为 0
# φ(0)=0 与 φ(1)=0 -> p(φψ'-φ'ψ) 在端点 = 0
assert sp.simplify(u_m.subs(x, 0)) == 0 and sp.simplify(u_n.subs(x, 0)) == 0
assert sp.simplify(u_m.subs(x, 1)) == 0 and sp.simplify(u_n.subs(x, 1)) == 0
print("OK 边界条件使端点 Wronskian 为 0 (自伴来源)")
```
