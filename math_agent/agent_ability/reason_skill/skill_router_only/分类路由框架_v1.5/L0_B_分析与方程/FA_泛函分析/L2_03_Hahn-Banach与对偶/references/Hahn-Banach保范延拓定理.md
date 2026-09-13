# Hahn-Banach保范延拓定理

## 板块 1：核心定理与公式闭式
1. **Hahn-Banach 定理（次线性泛函控制形式）**：设 $X$ 为实线性空间，$p : X \to \mathbb{R}$ 为次线性泛函（$p(x+y) \le p(x)+p(y)$，$p(tx) = t\,p(x)$，$t \ge 0$），$M \subseteq X$ 为子空间，$f : M \to \mathbb{R}$ 线性且 $f(y) \le p(y)$ 对 $y \in M$。则存在线性延拓 $F : X \to \mathbb{R}$ 使 $F|_M = f$ 且 $F(x) \le p(x)$ 对所有 $x \in X$。
2. **Hahn-Banach 定理（赋范空间保范延拓形式）**：设 $X$ 为赋范空间，$M \subseteq X$ 为子空间，$f \in M^*$（有界线性泛函）。则存在 $F \in X^*$ 使 $F|_M = f$ 且
   $$\lVert F \rVert_{X^*} = \lVert f \rVert_{M^*}$$
3. **单步延拓的常数区间**：把 $f$ 延拓到 $M + \mathrm{span}\{x_0\}$，设 $F(y + t x_0) = f(y) + t c$。由控制条件 $f(y) + tc \le p(y + t x_0)$ 对 $t>0$、$t<0$ 分别给出
   $$\sup_{y \in M}\big[f(y) - p(y - x_0)\big] \le c \le \inf_{y \in M}\big[p(y + x_0) - f(y)\big]$$
   上界 $\ge$ 下界由 $f(y) + f(y') = f(y+y') \le p(y+y') \le p(y+x_0) + p(y'-x_0)$ 保证，故 $c$ 可取。
4. **Zorn 引理**：偏序集（延拓对按"定义域包含 + 取值一致"排序）中每条链有上界（定义在 $\bigcup_\alpha \mathrm{dom}\,F_\alpha$ 上的并延拓），故存在极大延拓。
5. **重要推论（范数由对偶恢复）**：对任意 $x \in X$，
   $$\lVert x \rVert = \sup_{\lVert g \rVert \le 1} |g(x)|, \qquad \lVert Tx \rVert = \sup_{\lVert g \rVert \le 1} |g(Tx)|$$

## 板块 2：判定条件与触发特征
- 题目给出子空间 $M$ 上的线性泛函 $f$，要求在定义域不缩小且范数不增大的前提下延拓到整个空间（"保范延拓"、"存在 $F \in X^*$ 使 $F|_M = f$"）；
- 用次线性泛函 $p$ 控制的泛函延拓问题（代数形式）；
- 需要构造满足"在某点取某值、在子空间取 $0$"的泛函（延拓定理选支撑点）；
- 证明"范数可由对偶单位球上的作用恢复"（Hahn-Banach 推论），或由此推其他定理。

## 板块 3：标准推导/证明骨架 (CoT)
1. **保范延拓完整证明（三段式）**：
   - **Step 单步延拓**：延拓到 $M + \mathrm{span}\{x_0\}$，取 $p(x) = \lVert f \rVert \lVert x \rVert$（次线性）；$f$ 在 $M$ 上受 $p$ 控制：$f(y) \le |f(y)| \le \lVert f\rVert\lVert y\rVert = p(y)$；写出 $c$ 的允许区间并验证非空；
   - **Step Zorn 引理**：延拓对构成偏序集，验证每条链的上界（并延拓的定义域与取值一致），引用 Zorn 得极大延拓 $F^*$；
   - **Step 极大 $\Longrightarrow$ 全空间**：反设 $\mathrm{dom}\,F^* \ne X$，取 $x_0 \notin \mathrm{dom}\,F^*$，单步延拓得更大延拓，与极大性矛盾；
   - **Step 保范**：$F(x) \le \lVert f\rVert\lVert x\rVert$ 与 $-F(x) = F(-x) \le \lVert f\rVert\lVert x\rVert$（$\pm$ 两方向）$\Longrightarrow |F(x)| \le \lVert f\rVert\lVert x\rVert \Longrightarrow \lVert F\rVert \le \lVert f\rVert$；反向 $\lVert F\rVert \ge \lVert f\rVert$（限制到 $M$）$\Longrightarrow$ 等号。
2. **泛函构造技巧**：先在小子空间（或单维 $\mathrm{span}\{x_0\}$）上定义 $f$ 满足要求，再用 Hahn-Banach 保范延拓到全空间；条件（在某点 $=1$、子空间 $=0$）通过设计控制泛函 $p$ 实现。
3. **逐泛函连续推有界**：$g \circ T$ 有界（每 $g$）$\to$ $\|Tx\| = \sup_{\|g\| \le 1}|g(Tx)| < \infty$（每 $x$）$\to$ 视 $\{T^*g\}$ 为 $X^*$ 中算子族 $\to$ Banach-Steinhaus 给 $\|T\| = \sup_{\|g\| \le 1}\|T^*g\| < \infty$。

## 板块 4：反例与边界陷阱
- **单步延拓的 $c$ 区间必须验证非空**：上界 $\ge$ 下界依赖"$f$ 受 $p$ 控制"（$f(y)+f(y')\le p(y+y')$），漏写则延拓可行性不成立；
- **Zorn 引理的链上界要说清**：链的上界是"定义在链的并上的并延拓"，需验证其取值一致（对同一点不同延拓的值相同），否则 Zorn 不可直接引用；
- **极大延拓的定义域必须覆盖全空间**：反设 $\mathrm{dom} \ne X$ 后用单步延拓制造矛盾——这一步不能省略；
- **保范的 $\pm$ 两方向**：只证 $F(x) \le p(x)$ 不够，需用 $F(-x)$ 得 $|F(x)| \le p(x)$，两方向缺一不可；
- **赋范空间延拓的范数相等是双向的**：$\|F\| \ge \|f\|$（限制）与 $\|F\| \le \|f\|$（控制）都需写出。

## 板块 5：经典竞赛范例
**题目**：设 $X$ 为赋范空间，$M$ 为闭子空间，$f \in M^*$。证明存在 $F \in X^*$ 使 $F|_M = f$ 且 $\lVert F\rVert = \lVert f\rVert$。
**解析**：
1. 令 $p(x) = \lVert f\rVert\lVert x\rVert$，则 $p$ 次线性且 $f(y) \le p(y)$（$y \in M$）；
2. 对 $x_0 \notin M$，把 $f$ 延拓到 $M + \mathrm{span}\{x_0\}$。取 $c$ 满足 $\sup_y[f(y)-p(y-x_0)] \le c \le \inf_y[p(y+x_0)-f(y)]$（区间非空由 $f(y)+f(y') \le p(y+y') \le p(y+x_0)+p(y'-x_0)$ 保证），定义 $F(y + t x_0) = f(y) + t c$；
3. 对 $t > 0$ 验证 $F(y+tx_0) \le p(y+tx_0)$（用 $c$ 的上界），$t < 0$ 用下界；
4. 用 Zorn 引理得到极大延拓 $F^*$；反设 $\mathrm{dom}\,F^* \ne X$ 会与单步延拓矛盾，故 $F^*$ 定义在 $X$ 上；
5. 保范：$F^*(x) \le \lVert f\rVert\lVert x\rVert$ 且 $-F^*(x) = F^*(-x) \le \lVert f\rVert\lVert x\rVert$，故 $|F^*(x)| \le \lVert f\rVert\lVert x\rVert$，$\lVert F^*\rVert \le \lVert f\rVert$；而 $\lVert F^*\rVert \ge \lVert f\rVert$（限制到 $M$）。于是 $\lVert F^*\rVert = \lVert f\rVert$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 1) 保范延拓的有限维验证：M=span{(1,0)}⊂R²，f(a,0)=a，||f||_M=1。
#    保范延拓 F(x,y)=x：F|_M=f 且 ||F||=1。
x, y = sp.symbols('x y', real=True)
F = sp.Matrix([[1, 0]])            # F(x,y) = [1,0]·(x,y)^T
assert sp.simplify(F * F.T) == sp.eye(1)   # ||F|| = sqrt(FF^T) = 1
# 2) 范数由对偶单位球恢复（Hahn-Banach 推论）：||v|| = sup_{||g||<=1}|g(v)|
v = sp.Matrix([3, 4]); nv = float(v.norm())
a = v / nv                          # 最优泛函 g(x)=<a,x>，a=v/||v||
assert abs(float((a.T * v)[0]) - nv) < 1e-9   # <a,v> = ||v|| = 5
# 且 Cauchy-Schwarz |<g,v>|<=||g||||v|| 保证 sup 恰为 ||v||
for g in [sp.Matrix([0,1]), sp.Matrix([0.6,0.8])]:
    assert abs(float((g.T * v)[0])) <= nv + 1e-9
# 3) 单步延拓 c 区间的数值验证：p(z)=||z||，f(a,0)=a，x0=(0,1)
#    sup_a[a-||a e1 - e2||] <= 0 <= inf_a[||a e1 + e2|| - a]
import math
L = lambda a: a - math.hypot(a, 1)
R = lambda a: math.hypot(a, 1) - a
vals = [-3, -1, 0, 1, 3]
assert max(L(a) for a in vals) <= 0 <= min(R(a) for a in vals)
print("✅ 保范延拓 ||F||=||f||=1、范数由对偶恢复、c 区间非空 断言成立")
