# Cauchy序列与完备性判定

## 板块 1：核心定理与公式闭式
1. **Cauchy 序列定义**：设 $(x_n)$ 是赋范空间 $X$ 中的序列。若 $\forall \varepsilon > 0$，$\exists N$ 使得当 $n, m \ge N$ 时有 $\|x_n - x_m\| < \varepsilon$，则称 $(x_n)$ 为 Cauchy 序列。任何收敛序列都是 Cauchy 序列；若 $X$ 中每个 Cauchy 序列都收敛，则称 $X$ 完备（即 Banach 空间）。
2. **Cauchy 序列必有界**：取 $N$ 使 $n, m \ge N$ 时 $\|x_n - x_m\| < 1$，则 $\|x_n\| \le \|x_N\| + 1$（$n \ge N$），前有限项显然有界。
3. **完备性判定四步法**：取 Cauchy 序列 $\to$ 逐坐标/逐点求极限（每个坐标是实/复 Cauchy 序列）$\to$ 用 $\varepsilon/2$ 技巧证极限属于该空间 $\to$ 证范数收敛。
4. **等距同构保完备性**：若赋范空间 $X$ 与已知 Banach 空间 $Y$ 等距同构，则 $X$ 自动完备。
5. **极小化序列收敛（Hilbert）**：设 $Y$ 是 Hilbert 空间 $H$ 的闭子空间，$x \notin Y$，$d = \mathrm{dist}(x, Y)$，取极小化序列 $(y_n)$ 满足 $\|x - y_n\| \to d$。由平行四边形恒等式：
   $$\|y_n - y_m\|^2 = 2\|x - y_n\|^2 + 2\|x - y_m\|^2 - 4\left\|x - \frac{y_n + y_m}{2}\right\|^2 \le 2\|x-y_n\|^2 + 2\|x-y_m\|^2 - 4d^2 \to 0$$
   故 $(y_n)$ 是 Cauchy 序列，$Y$ 闭 $\Longrightarrow$ 收敛于唯一最佳逼近。
6. **弱 Cauchy 序列有界**：若对每个 $\varphi \in X^*$，$\varphi(x_n)$ 都是标量 Cauchy 序列，则 $\sup_n \|x_n\| < \infty$（用 Banach-Steinhaus 把 $x_n$ 视为 $X^*$ 上泛函族）。

## 板块 2：判定条件与触发特征
- 要求证明某空间完备（"证明 $X$ 是 Banach 空间"、"证完备性"），尤其空间以"收敛于某条件"的序列定义（如 $c_0 = \{\lim |x_k| = 0\}$、$L^p$、$C[0,1]$）；
- 题目指出目标空间与已知 Banach 空间等距同构，用同构捷径；
- 要求证明具体序列是 Cauchy 或收敛，或证明弱 Cauchy 序列有界（转 Banach-Steinhaus）；
- 涉及 Hilbert 空间中的极小化序列/最佳逼近（用平行四边形恒等式证 Cauchy）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **完备性证明（四步）**：
   - **Step 取 Cauchy**：设 $(x^{(n)})$ 为 $X$ 中 Cauchy 序列，写出范数控制式 $\sup_k |x_k^{(n)} - x_k^{(m)}| < \varepsilon$（$n,m \ge N$）；
   - **Step 逐坐标极限**：固定每个坐标 $k$，$x_k^{(n)}$ 是实数/复数 Cauchy 序列，收敛于 $a_k$，得候选极限 $a = (a_k)$；
   - **Step 极限在空间内（关键一步）**：用 $\varepsilon/2$ 技巧 $|a_k| \le |a_k - x_k^{(n)}| + |x_k^{(n)}|$：第一项由 Cauchy 的极限（先取 $m \to \infty$）控制，第二项因 $x^{(n)} \in X$ 趋于 0，故 $\lim a_k = 0$，$a \in X$；
   - **Step 范数收敛**：$\|x^{(n)} - a\|_\infty \le \varepsilon$ 由 sup 取极限得，故 $x^{(n)} \to a \in X$。
2. **弱 Cauchy 有界（三步链）**：$\varphi(x_n)$ 对每个 $\varphi$ 收敛（逐点有界）$\to$ 把 $x_n$ 视为 $X^*$ 上的泛函族 $\to$ Banach-Steinhaus 给一致界 $\sup_n \|x_n\| < \infty$。
3. **极小化序列收敛**：写平行四边形恒等式 $\to$ 中点 $(y_n + y_m)/2 \in Y$ 给下界 $\ge d$ $\to$ 代入得 Cauchy $\to$ $Y$ 闭收敛。

## 板块 4：反例与边界陷阱
- **只证逐坐标收敛、不证极限在空间内**：极限 $a$ 可能落在空间之外，完备性不成立——这是完备性证明最易漏的关键一步；
- **$\varepsilon/2$ 技巧顺序错**：应先固定 $n$、让 $m \to \infty$ 统一控制，再对坐标取极限；顺序颠倒则每项都含另一个自由变量，控制失效；
- **$C[0,1]$ 在 $L^1$ 范数下不完备**：连续锯齿函数在 $L^1$ 范数下收敛到不连续阶梯函数，极限不在 $C[0,1]$（但 $C[0,1]$ 在 sup 范数下完备）；
- **多项式空间在 sup 范数下不完备**：一致收敛的极限可以是不可微甚至不连续函数；
- **逐坐标收敛 ≠ 范数收敛**：sup 范数下的一致收敛与逐点收敛不是一回事，必须用范数验证收敛。

## 板块 5：经典竞赛范例
**题目**：设 $c_0 = \{x = (x_k) : \lim_{k \to \infty} x_k = 0\}$ 配 sup 范数 $\|x\|_\infty = \sup_k |x_k|$。证明 $c_0$ 是 Banach 空间。
**解析**：
1. 取 $c_0$ 中 Cauchy 序列 $(x^{(n)})$：对 $\varepsilon > 0$，$n, m \ge N$ 时 $\sup_k |x_k^{(n)} - x_k^{(m)}| < \varepsilon$；
2. 固定 $k$，$|x_k^{(n)} - x_k^{(m)}| < \varepsilon$，故 $x_k^{(n)}$ 是实数 Cauchy 序列，收敛于 $a_k$；
3. 由 $\sup_k |x_k^{(n)} - x_k^{(m)}| < \varepsilon$ 让 $m \to \infty$ 得 $\sup_k |x_k^{(n)} - a_k| \le \varepsilon$（$n \ge N$）；
4. 证 $a \in c_0$：取 $n \ge N$，$|a_k| \le |a_k - x_k^{(n)}| + |x_k^{(n)}| < \varepsilon + |x_k^{(n)}|$，因 $x^{(n)} \in c_0$，当 $k$ 充分大时 $|x_k^{(n)}| < \varepsilon$，故 $|a_k| < 2\varepsilon$，即 $\lim a_k = 0$；
5. 故 $a \in c_0$ 且 $x^{(n)} \to a$，$c_0$ 完备。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 1) 验证 C[0,1] 在 L1 范数下不完备：
#    连续"锯齿"函数 f_eps（高 1、底 [0,2*eps] 的三角形）L1 范数趋于 0，
#    其 L1 极限是只在一点跳变的阶梯（不连续），故极限不在 C[0,1]。
x = sp.Symbol('x')
eps = sp.Symbol('eps', positive=True)
f = sp.Piecewise(
    (x / eps, (x >= 0) & (x < eps)),
    (2 - x / eps, (x >= eps) & (x < 2 * eps)),
    (0, True))
L1 = sp.integrate(f, (x, 0, 1))
assert sp.simplify(L1) == eps            # ||f_eps||_L1 = eps
assert sp.limit(L1, eps, 0) == 0         # 趋于 0：L1 收敛到阶梯
# 2) 平行四边形恒等式（Hilbert 中极小化序列 Cauchy 的工具）
v = sp.Matrix([1, 2, 3]); w = sp.Matrix([3, 2, 1])
assert sp.simplify(
    (v + w).norm()**2 + (v - w).norm()**2 - 2*v.norm()**2 - 2*w.norm()**2) == 0
print("✅ L1 下锯齿逼近阶梯(极限不在 C[0,1]) 与平行四边形恒等式断言成立")
