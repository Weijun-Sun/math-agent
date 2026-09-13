# Sobolev空间与弱解

## 板块 1：核心定理与公式闭式
1. **Sobolev 空间**：
   $$W^{k,p}(\Omega)=\{u\in L^p(\Omega)\mid D^\alpha u\in L^p(\Omega),\ |\alpha|\le k\}$$
   范数 $\|u\|_{W^{k,p}}=\left(\sum_{|\alpha|\le k}\|D^\alpha u\|_{L^p}^p\right)^{1/p}$；$H^k=W^{k,2}$ 为 Hilbert 空间。
2. **弱导数**：$v$ 是 $u$ 的 $\alpha$ 阶弱导数，若
   $$\int_\Omega u\,\partial^\alpha\varphi\,dx=(-1)^{|\alpha|}\int_\Omega v\,\varphi\,dx,\quad\forall\varphi\in C_c^\infty(\Omega)$$
3. **Poincaré 不等式**：$u\in H_0^1(\Omega)$ 时 $\|u\|_{L^2}\le C\|\nabla u\|_{L^2}$。
4. **弱解**：$-u''=f$（Dirichlet）的弱解 $u\in H_0^1$ 满足
   $$\int_\Omega u'\varphi'\,dx=\int_\Omega f\varphi\,dx,\quad\forall\varphi\in H_0^1(\Omega)$$
5. **Lax–Milgram 定理**：Hilbert 空间上强制、有界的双线性形式 $a(\cdot,\cdot)$ 对应的问题 $a(u,v)=\ell(v)$ 有唯一解。

## 板块 2：判定条件与触发特征
- 弱解 / 变分形式 / Lax–Milgram；
- 求函数的弱导数；
- Sobolev 嵌入、Poincaré 不等式、椭圆正则性。

## 板块 3：标准推导/证明骨架 (CoT)
1. 强形式乘测试函数 $\varphi$ 并分部积分得弱形式。
2. 验证双线性形式 $a(u,v)=\int u'v'$ 的**强制性**（$a(u,u)\ge\alpha\|u\|^2$）与**有界性**。
3. 由 Lax–Milgram 得弱解存在唯一。
4. 椭圆正则性：若 $f\in L^2$，弱解实为 $H^2$ 甚至经典解。

## 板块 4：反例与边界陷阱
- 弱解**未必经典可微**：$|x|$ 是 $H^1$ 但不是 $C^1$。
- 弱导数与经典导数不一致：跳跃间断处产生 δ，经典导数不存在但弱导数存在。
- 边界条件必须嵌入空间定义：Dirichlet 用 $H_0^1$（零迹），Neumann 用 $H^1$。

## 板块 5：经典竞赛范例
**题目**：验证 $u(x)=|x|$ 在 $\Omega=(-1,1)$ 上属于 $H^1(-1,1)$ 但不属于 $H^2(-1,1)$，并求其弱导数。
**解析**：
1. $u$ 连续、$L^2$ 可积，弱导数 $u'=\mathrm{sgn}(x)\in L^2(-1,1)$（平方积分为 2），故 $u\in H^1$。
2. 二阶分布导数 $u''=2\delta\notin L^2$，故 $u\notin H^2$。
3. 这说明 Sobolev 正则性介于连续与经典可微之间。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
# sign(x)^2 = 1 (a.e.)
assert sp.simplify(sp.sign(x)**2 - 1) == 0
# |x| 弱导数为 sign(x)，其 L²(-1,1) 范数平方 = ∫ sign² = 2
norm_sq = sp.integrate(sp.sign(x)**2, (x, -1, 1))
assert sp.simplify(norm_sq - 2) == 0
# 二阶分布导数为 2δ，非 L²
d2 = sp.diff(sp.Abs(x), x, 2)
assert sp.simplify(d2 - 2*sp.DiracDelta(x)) == 0
print("✅ |x|∈H¹(-1,1)（弱导数 sign(x) 平方可积），|x|∉H²（二阶导含 δ）")
```
