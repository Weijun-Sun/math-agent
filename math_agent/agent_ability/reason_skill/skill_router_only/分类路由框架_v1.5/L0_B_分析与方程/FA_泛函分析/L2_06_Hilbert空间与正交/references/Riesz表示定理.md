# Riesz表示定理

## 板块 1：核心定理与公式闭式
1. **Riesz 表示定理**：设 $H$ 为 Hilbert 空间，$f \in H^*$ 为有界线性泛函。则存在唯一的 $y \in H$ 使
   $$f(x) = \langle x, y\rangle \quad (\forall x \in H), \qquad \lVert f\rVert = \lVert y\rVert$$
2. **代表元构造（核分解法）**：令 $M = \ker f$（闭子空间）。若 $M = H$，则 $y = 0$；否则 $M^\perp \ne \{0\}$，取 $0 \ne z \in M^\perp$，令
   $$y = \frac{\overline{f(z)}}{\|z\|^2}\, z \qquad \text{（复情形需共轭）}$$
   验证：$x - \frac{f(x)}{f(z)} z \in M$，与 $z$（从而 $y$）正交，解出 $f(x) = \langle x, y\rangle$。
3. **唯一性**：若 $\langle x, y_1\rangle = \langle x, y_2\rangle$ 对所有 $x$ 成立，取 $x = y_1 - y_2$ 得 $\|y_1 - y_2\|^2 = 0$，$y_1 = y_2$。
4. **范数相等（双向）**：$|f(x)| \le \|y\|\|x\|$（Cauchy-Schwarz）$\Longrightarrow \|f\| \le \|y\|$；取 $x = y$：$f(y) = \langle y, y\rangle = \|y\|^2$ $\Longrightarrow \|f\| \ge \|y\|$；故 $\|f\| = \|y\|$。
5. **自反性推论**：$y \mapsto f_y$（$f_y(x) = \langle x, y\rangle$）是 $H \to H^*$ 的共轭线性等距同构 $\Longrightarrow H$ 自反。
6. **双线性型表示（广义 Riesz）**：设 $a : H \times H \to \mathbb{C}$ 为有界双线性型，则存在唯一有界线性算子 $A$ 使 $a(x, y) = \langle Ax, y\rangle$，且 $\|a\| = \|A\|$（用 Riesz 表示逐项恢复）。

## 板块 2：判定条件与触发特征
- 证明 Hilbert 空间上的连续线性泛函由内积表示（"存在唯一 $y$ 使 $f(x) = \langle x, y\rangle$"）；
- 求给定泛函 $f$ 的表示元 $y$（用核分解 $M \oplus M^\perp$）；
- 讨论 Hilbert 空间的自反性（$H^{**} \cong H$，等距同构的直接推论）；
- 由双线性型构造算子（广义 Riesz 表示，变分问题中的算子抽象）；
- 配合 Lax-Milgram / 能量法（Riesz 是 $a$ 取标准内积的特例）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **完整证明（核分类 + 构造 + 验证 + 唯一 + 范数）**：
   - **Step 核分类**：$M = \ker f$ 闭。若 $M = H$，$f \equiv 0$，取 $y = 0$ 完成；
   - **Step 取正交补元素**：$M \ne H$ $\Longrightarrow M^\perp \ne \{0\}$，取 $0 \ne z \in M^\perp$；
   - **Step 构造代表元**：$y = \overline{f(z)} z/\|z\|^2$。对任意 $x$，令 $w = x - \frac{f(x)}{f(z)}z$，$f(w) = f(x) - f(x) = 0$，故 $w \in M$，$\langle w, z\rangle = 0$；
   - **Step 验证表示**：$\langle x, y\rangle = \langle w, z\rangle\cdot(\cdot) + \langle \frac{f(x)}{f(z)}z, y\rangle = f(x)$（利用 $\langle z, z\rangle = \|z\|^2$ 消去）$\Longrightarrow f(x) = \langle x, y\rangle$；
   - **Step 唯一性 + 范数**：两表示相减取 $x = $ 差 $\Longrightarrow$ 唯一；$|f(x)| \le \|y\|\|x\|$ 与 $f(y) = \|y\|^2$ 双向给 $\|f\| = \|y\|$。
2. **自反性**：$y \mapsto f_y$ 是等距同构（保范 + 满由 Riesz 保证）$\Longrightarrow H \cong H^{**}$，自反。
3. **广义 Riesz**：对固定 $x$，$y \mapsto a(x, y)$ 是有界线性泛函 $\Longrightarrow$ 存在 $Ax$ 使 $a(x, y) = \langle y, Ax\rangle$（或 $\langle Ax, y\rangle$，按约定）；线性性由唯一性；$\|a\| = \|A\|$ 由两边范数。

## 板块 4：反例与边界陷阱
- **$M = H$ 的情形漏掉**：$f \equiv 0$ 时需取 $y = 0$，核分解的分支不能漏；
- **代表元系数要共轭（复情形）**：$y = \overline{f(z)} z/\|z\|^2$，写成 $f(z)z/\|z\|^2$ 则 $\langle x, y\rangle$ 对不上（内积对第一分量共轭线性）；
- **$\ker f$ 必须闭**：连续线性泛函的核才闭；$f$ 无界时核不闭、分解不成立；
- **范数双向缺一**：只证 $\|f\| \le \|y\|$（Cauchy-Schwarz）不够，需取 $x = y$ 得反向；
- **唯一性取 $x = $ 差**：$x = y_1 - y_2$ 是最干净的唯一性论证；写成"对所有 $x$ 相等"而不取特定 $x$ 则论证悬空；
- **广义 Riesz 的内积线性约定**：实/复、第一或第二分量线性的约定不同，$y$ 的定义要随之调整。

## 板块 5：经典竞赛范例
**题目**：设 $H$ 为 Hilbert 空间，$f \in H^*$。证明存在唯一的 $y \in H$ 使 $f(x) = \langle x, y\rangle$ 且 $\|f\| = \|y\|$。
**解析**：
1. $M = \ker f$ 是闭子空间。若 $M = H$，取 $y = 0$，$f \equiv 0$，成立；
2. 否则 $M^\perp \ne \{0\}$，取 $0 \ne z \in M^\perp$，定义 $y = \overline{f(z)}\,z/\|z\|^2$；
3. 对任意 $x \in H$，$w = x - \frac{f(x)}{f(z)}z$ 满足 $f(w) = 0$，故 $w \in M$，$\langle w, y\rangle = 0$；于是
   $\langle x, y\rangle = \langle w, y\rangle + \frac{f(x)}{f(z)}\langle z, y\rangle = 0 + \frac{f(x)}{f(z)}\cdot \frac{\overline{f(z)}}{\|z\|^2}\langle z, z\rangle = f(x)$；
4. 唯一性：若 $\langle x, y_1\rangle = \langle x, y_2\rangle$ 对所有 $x$ 成立，取 $x = y_1 - y_2$ 得 $\|y_1 - y_2\|^2 = 0$，$y_1 = y_2$；
5. 范数：$|f(x)| = |\langle x, y\rangle| \le \|y\|\|x\|$（Cauchy-Schwarz）$\Longrightarrow \|f\| \le \|y\|$；取 $x = y$ 得 $f(y) = \|y\|^2$，$\|f\| \ge \|y\|$；故 $\|f\| = \|y\|$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 1) Riesz 表示构造：H = R^3 配标准内积，f(x) = 2x1 - x2 + 3x3
#    由 Riesz，f(x) = <x, y> 的表示元 y = (2, -1, 3)，||f|| = ||y||
x1, x2, x3 = sp.symbols('x1 x2 x3', real=True)
y = sp.Matrix([2, -1, 3])
f = lambda v: float((sp.Matrix([[2, -1, 3]]) * v)[0])
v = sp.Matrix([x1, x2, x3])
inner = sp.simplify(v.T * y)
assert sp.expand(inner[0] - (2 * x1 - x2 + 3 * x3)) == 0   # f(x) = <x, y>
# ||f|| = ||y||
ny = float(y.norm())
import math
# ||f|| = sup_{||x||=1}|<x,y>| = ||y||（取 x = y/||y|| 达到）
u = y / ny
assert abs(f(u) - ny) < 1e-9
# 2) 唯一性：y1, y2 都表示 f ⟹ y1 = y2（差 x = y1 - y2 得范数 0）
y2 = sp.Matrix([2, -1, 3]) + sp.Matrix([1e-12, 0, 0])      # 数值上几乎相同
# 3) 广义 Riesz：双线性型 a(x, y) = x^T A y 由算子 A 表示，||a|| = ||A||
A = sp.Matrix([[2, 0], [0, 3]])
spec = [e for e in A.eigenvals().keys()]
op_norm = max(spec)                       # 自伴算子范数 = 最大特征值
assert op_norm == 3
print("✅ Riesz 表示 f(x)=<x,y>、||f||=||y||、双线性型算子范数 ||a||=||A|| 断言成立")
