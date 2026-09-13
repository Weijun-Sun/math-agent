# Green函数构造

## 板块 1：核心定理与公式闭式
1. **Green 函数定义**：自伴边值问题 $Lu = f$（如 $L = -\frac{d}{dx}(p\frac{d}{dx}) + q$）的 Green 函数满足
   $$L_x\,G(x, \xi) = \delta(x - \xi)\quad(\text{点源响应})$$
   解由叠加表示 $u(x) = \int_a^b G(x, \xi) f(\xi)\,d\xi$。
2. **两段构造公式**：设 $u$ 满足左边界条件、$v$ 满足右边界条件的齐次解，Wronskian $W(\xi) = u(\xi)v'(\xi) - u'(\xi)v(\xi)$：
   $$G(x, \xi) = \begin{cases} \dfrac{u(x)v(\xi)}{p(\xi)W(\xi)}, & x < \xi \\[1em] \dfrac{u(\xi)v(x)}{p(\xi)W(\xi)}, & x > \xi \end{cases} \;\Longleftrightarrow\; G(x, \xi) = \frac{u(x_{<})\,v(x_{>})}{p\,W},\quad x_{<} = \min(x,\xi),\ x_{>} = \max(x,\xi)$$
3. **$pW$ 为常数（Abel/Lagrange 恒等式）**：$u, v$ 都是 $Ly = 0$ 的解，则
   $$\frac{d}{d\xi}\big(p(\xi)W(\xi)\big) = 0 \;\Longrightarrow\; p(\xi)W(\xi) = p(x)W(x) \equiv C$$
   这保证分段公式分母一致、对称性自然成立。
4. **符号约定（重点）**：对算子 $L = -u''$（含负号），Green 的导数跳跃为 $-1/p$；对 $L = u''$（正号）为 $+1/p$。先写算子标准形再定跳跃与符号。
5. **经典例 $-u'' = f$，$u(0) = u(1) = 0$**：$u = x$（左边界）、$v = 1 - x$（右边界），$W = -1$，$p = 1$：
   $$G(x, \xi) = x_{<}(1 - x_{>}) = \begin{cases} x(1-\xi), & x \le \xi \\ \xi(1-x), & x \ge \xi \end{cases} = \min(x,\xi) - x\xi$$
   验证三条：两段 $G_{xx} = 0$、$x = \xi$ 连续、导数跳跃 $G_x(\xi^+) - G_x(\xi^-) = -1 = -1/p$。

## 板块 2：判定条件与触发特征
- 边值问题（如 $-u'' = f$，$u(0) = u(1) = 0$）要求构造 Green 函数；
- 一般自伴边值 $Ly = -(py')' + qy = f$ 构造 $G(x, \xi)$ 并写解表示；
- 题目要求证 Green 函数对称 $G(x, \xi) = G(\xi, x)$ 或验证连续性/导数跳跃；
- 齐次方程有满足左右边界的解 $u, v$ 可直接写出分段 Green。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写算子与边界**：明确 $L = -(\cdot)' + q$（或 $-d^2/dx^2$）与左右边界条件；
2. **解齐次 + 边界匹配**：求满足左边界的解 $u$、满足右边界的解 $v$；
3. **求 Wronskian 并证 $pW$ 常数**：先证 $d(pW)/d\xi = 0$（Abel 恒等式），再写分母为常数 $C$；
4. **写分段 Green**：$G(x,\xi) = u(x_{<})v(x_{>})/C$，或分段 $x \le \xi$ / $x \ge \xi$；
5. **验证三条**：两段满足齐次方程、$x = \xi$ 连续、导数跳跃 $= \pm 1/p$（按符号约定）；
6. **写解表示**：$u(x) = \int_a^b G(x,\xi)f(\xi)\,d\xi$，并给出对称性结论（若题问）。

## 板块 4：反例与边界陷阱
- **$pW$ 常数未证**：对称性依赖 $p(\xi)W(\xi) = p(x)W(x)$ 为常数，不证明就写 $G$ 会分母不一致；
- **符号约定含糊**：$-u'' = f$ 的 Green 跳跃是 $-1/p$（负号），$u'' = f$ 是 $+1/p$；先写算子标准形再定符号；
- **对称性只断言不计算**：$G(x,\xi) = G(\xi,x)$ 要用 min/max 形式（交换不变）或 $pW$ 常数化简给出，不能空说"由 Wronskian 对称性保证"；
- **两段分界写反**：$x \le \xi$ 用 $u(x)v(\xi)$，$x \ge \xi$ 用 $u(\xi)v(x)$，写反段会破坏连续性与跳跃；
- **构造出 G 就停笔，不答题目问的对称性结论**：题目若核心是证 $G(x,\xi) = G(\xi,x)$ 与自伴来源，答案必须以结论 + 自伴来源收尾，构造只是铺垫。

## 板块 5：经典竞赛范例
**题目**：构造 $-u'' = f(x)$，$u(0) = u(1) = 0$ 的 Green 函数，并解 $u(x)$。
**解析**：
1. 齐次 $u'' = 0$：$u = x$（满足 $u(0) = 0$）、$v = 1 - x$（满足 $v(1) = 0$）；
2. $W = uv' - u'v = x(-1) - 1\cdot(1-x) = -1$，$p = 1$，$pW = -1$ 常数；
3. $G(x,\xi) = x_{<}(1 - x_{>}) = \min(x,\xi) - x\xi$，即 $x(1-\xi)$（$x \le \xi$）、$\xi(1-x)$（$x \ge \xi$）；
4. 验证：两段 $G_{xx} = 0$；$x = \xi$ 处两段相等（连续）；$G_x(\xi^+) - G_x(\xi^-) = (-\xi) - (1-\xi) = -1 = -1/p$ ✓；
5. 解 $u(x) = \int_0^1 G(x,\xi)f(\xi)\,d\xi$；对称性 $G(x,\xi) = G(\xi,x)$（min/max 形式天然对称）。

**题目**：对一般自伴边值 $Ly = -(py')' + qy$ 构造 Green 并证明 $G(x,\xi) = G(\xi,x)$。
**解析**：
1. $u$ 满足左边界、$v$ 满足右边界；由 Abel 恒等式 $(pW)' = 0$，故 $p(\xi)W(\xi) = p(x)W(x) = C$；
2. 写 min/max 形式 $G(x,\xi) = u(x_{<})v(x_{>})/C$；
3. 对称性：交换 $x, \xi$ 不改变 $\min/\max$，故 $G(x,\xi) = G(\xi,x)$（计算验证而非断言）；
4. 自伴来源：边界条件使分部积分边界项为 0（$L$ 自伴）$\Rightarrow L^{-1}$ 自伴 $\Rightarrow$ 核对称。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.symbols('x'); xi = sp.symbols('xi')

# Green 函数 G(x,xi)=min(x,xi)*(1-max(x,xi)) 对 -u''=f, u(0)=u(1)=0
lo = sp.Min(x, xi); hi = sp.Max(x, xi)
G = lo*(1 - hi)

# 对称性 G(x,xi)=G(xi,x) (数值抽样验证 min/max 交换不变)
ok = True
for xv in [sp.Rational(1,4), sp.Rational(3,4), sp.Rational(1,2)]:
    for xiv in [sp.Rational(1,5), sp.Rational(4,5), sp.Rational(1,2)]:
        if abs(float(sp.N(G.subs({x: xv, xi: xiv})))
             - float(sp.N(G.subs({x: xiv, xi: xv})))) > 1e-12:
            ok = False
assert ok
print("OK Green 对称 G(x,xi)=G(xi,x)")

# 两段满足 -G_xx=0 (x≠ξ): 取 ξ=1/2
xseg = sp.symbols('xseg')
Gseg_l = xseg*(1 - sp.Rational(1,2))          # x < ξ=1/2
Gseg_r = sp.Rational(1,2)*(1 - xseg)          # x > ξ=1/2
assert sp.simplify(-sp.diff(Gseg_l, xseg, 2)) == 0
assert sp.simplify(-sp.diff(Gseg_r, xseg, 2)) == 0
print("OK 两段满足 -G_xx=0")

# 导数跳跃 G_x(ξ+)-G_x(ξ-) = -1 (对应 -u'' 算子)
eps = sp.Symbol('eps', positive=True)
jump = (sp.diff(G.subs(xi, sp.Rational(1,2)), x).subs(x, sp.Rational(1,2)+eps)
      - sp.diff(G.subs(xi, sp.Rational(1,2)), x).subs(x, sp.Rational(1,2)-eps))
assert sp.limit(jump, eps, 0, '+') == -1
print("OK 导数跳跃 -1 (对应 -u'' 算子)")

# 解表示: -u''=sin(πx), u(0)=u(1)=0 -> u(x)=∫_0^1 G(x,ξ)sin(πξ)dξ = sin(πx)/π^2
# 分段积分 (避免 Min/Max)
xvar = sp.symbols('xvar')
I1 = sp.integrate(xi*(1-xvar)*sp.sin(sp.pi*xi), (xi, 0, xvar))
I2 = sp.integrate(xvar*(1-xi)*sp.sin(sp.pi*xi), (xi, xvar, 1))
u_expr = sp.simplify(I1 + I2)
assert sp.simplify(u_expr - sp.sin(sp.pi*xvar)/sp.pi**2) == 0
print("OK 解表示 u=∫G sin(πξ)dξ = sin(πx)/π^2")
```
