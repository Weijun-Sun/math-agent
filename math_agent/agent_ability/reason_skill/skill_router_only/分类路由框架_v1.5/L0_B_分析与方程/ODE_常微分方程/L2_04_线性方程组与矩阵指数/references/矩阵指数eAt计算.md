# 矩阵指数eAt计算

## 板块 1：核心定理与公式闭式
1. **矩阵指数定义与基本性质 (Matrix Exponential)**：
   $$e^{At} = \sum_{n=0}^{\infty} \frac{(At)^n}{n!} = I + At + \frac{A^2t^2}{2!} + \cdots$$
   线性常系数系统 $x' = Ax$ 的解为 $x(t) = e^{At}x(0)$。
2. **可对角化计算**：若 $A = PDP^{-1}$（$D$ 为对角阵，对角元为特征值 $\lambda_i$），则
   $$e^{At} = P e^{Dt} P^{-1} = P\,\mathrm{diag}(e^{\lambda_1 t}, \ldots, e^{\lambda_n t})\,P^{-1}$$
3. **Jordan 块计算**：若 $A = \lambda I + N$（$N$ 幂零，$N^k = 0$），则
   $$e^{At} = e^{\lambda t} e^{Nt} = e^{\lambda t}\Big(I + Nt + \frac{N^2 t^2}{2!} + \cdots + \frac{N^{k-1}t^{k-1}}{(k-1)!}\Big)$$
   例如 $A = \begin{pmatrix}\lambda & 1 \\ 0 & \lambda\end{pmatrix}$（$N^2 = 0$）时 $e^{At} = e^{\lambda t}\begin{pmatrix}1 & t \\ 0 & 1\end{pmatrix}$。
4. **谱界与稳定性**：$e^{At}$ 的增长由特征值实部决定——全负实部则指数衰减（渐近稳定），有正实部则增长，纯虚则有界/周期：
   $$\mathrm{Re}\,\lambda_i < 0\ \forall i \;\Longrightarrow\; \|e^{At}\| \le M e^{-\alpha t}\quad(\alpha = -\max_i \mathrm{Re}\,\lambda_i > 0)$$

## 板块 2：判定条件与触发特征
- 线性常系数系统 $x' = Ax$（$A$ 为常数矩阵）求解析解或基本解矩阵；
- 题面涉及 $e^{At}$、特征值/特征向量、Jordan 标准型；
- 非齐次项含卷积 $e^{A(t-s)}b(s)$（有界解公式）；
- 由特征值实部判定线性系统的稳定性。

## 板块 3：标准推导/证明骨架 (CoT)
1. **求特征值与特征向量**：$\det(A - \lambda I) = 0$，得到特征值与特征空间；
2. **判断对角化/ Jordan**：几何重数是否等于代数重数；不等则用 Jordan 标准型；
3. **计算 $e^{At}$**：可对角化用 $Pe^{Dt}P^{-1}$；Jordan 块用 $e^{\lambda t}e^{Nt}$（$N$ 幂零有限截断）；
4. **解系统 / 判稳定**：$x(t) = e^{At}x_0$；由 $\mathrm{Re}\,\lambda$ 的符号给出稳定性结论；
5. **非齐次（可选）**：$x(t) = e^{At}x_0 + \int_0^t e^{A(t-s)}b(s)\,ds$，有界解取积分限 $-\infty$。

## 板块 4：反例与边界陷阱
- **可对角化误用 Jordan 公式（或反之）**：对角化时 $P^{-1}$ 写错会导致结果全错；
- **Jordan 块漏高阶项**：$N^k \ne 0$ 时 $e^{Nt} = I + Nt$ 不成立；须展开到 $N^{k-1}$（对 $A = \lambda I + N$，$N$ 是严格上三角，$N^k = 0$）；
- **卷积积分限**：有界解 $x(t) = \int_{-\infty}^t e^{A(t-s)}h(s)\,ds$ 取积分限 $-\infty$（排除历史初值）；用 $\int_0^t$ 会留下未必有界的 $e^{At}x_0$ 项；
- **特征值实部符号判反**：$\mathrm{Re}\,\lambda < 0$ 是衰减（稳定），写反会得到错误的稳定性结论。

## 板块 5：经典竞赛范例
**题目**：求 $A = \begin{pmatrix}0 & 1 \\ 1 & 0\end{pmatrix}$ 的 $e^{At}$，并解 $x' = Ax$。
**解析**：
1. 特征方程 $\lambda^2 - 1 = 0$，$\lambda = \pm 1$，$A$ 可对角化；
2. $e^{At} = \begin{pmatrix}\cosh t & \sinh t \\ \sinh t & \cosh t\end{pmatrix}$；
3. 解 $x(t) = e^{At}x_0$，如 $x(0) = (1, 0)^T$ 则 $x(t) = (\cosh t, \sinh t)^T$。

**题目**：求 $A = \begin{pmatrix}\lambda & 1 \\ 0 & \lambda\end{pmatrix}$ 的 $e^{At}$。
**解析**：
1. $A = \lambda I + N$，$N = \begin{pmatrix}0&1\\0&0\end{pmatrix}$，$N^2 = 0$；
2. $e^{At} = e^{\lambda t}(I + Nt) = e^{\lambda t}\begin{pmatrix}1 & t \\ 0 & 1\end{pmatrix}$；
3. 解含 $te^{\lambda t}$ 项（Jordan 块引入多项式因子）。

**题目**：证明 $x' = Ax + h(t)$（$A$ 全负实部）有唯一有界解 $x(t) = \int_{-\infty}^t e^{A(t-s)}h(s)\,ds$。
**解析**：
1. $\|e^{At}\| \le Me^{-\alpha t}$（$\alpha = -\max\mathrm{Re}\,\lambda > 0$）；
2. $\|x(t)\| \le \int_{-\infty}^t Me^{-\alpha(t-s)}\|h\|_\infty\,ds = \frac{M}{\alpha}\|h\|_\infty$，有界；
3. 唯一性：两解之差 $d$ 满足 $d' = Ad$，若 $d(0) \ne 0$ 则非零解指数衰减不恒为 0，与有界性矛盾。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
t = sp.symbols('t')

# 可对角化: A=[[0,1],[1,0]], e^{At} = [[cosh t, sinh t],[sinh t, cosh t]]
A1 = sp.Matrix([[0, 1], [1, 0]])
eA1 = sp.exp(A1*t)
assert sp.simplify(eA1[0,0] - sp.cosh(t)) == 0
assert sp.simplify(eA1[0,1] - sp.sinh(t)) == 0
print("OK 可对角化 e^{At} 含 cosh/sinh")

# Jordan 块: A=[[0,1],[0,0]] (N^2=0), e^{At} = [[1,t],[0,1]]
A2 = sp.Matrix([[0, 1], [0, 0]])
assert sp.exp(A2*t) == sp.Matrix([[1, t], [0, 1]])
print("OK Jordan 块 e^{At} = [[1,t],[0,1]]")

# 旋转块: A=[[0,-1],[1,0]], e^{At} = [[cos t, -sin t],[sin t, cos t]]
A3 = sp.Matrix([[0, -1], [1, 0]])
eA3 = sp.exp(A3*t)
assert sp.simplify(sp.expand(eA3[0,0])) == sp.cos(t)
assert sp.simplify(sp.expand(eA3[0,1])) == -sp.sin(t)
assert sp.simplify(sp.expand(eA3[1,0])) == sp.sin(t)
print("OK 复特征值旋转块 e^{At} = [[cos t, -sin t],[sin t, cos t]]")

# 谱界: 全负实部时衰减估计
A4 = sp.Matrix([[-2, 0], [0, -3]])
assert all(sp.re(k) < 0 for k in A4.eigenvals())
print("OK 谱界: Re(λ)<0 -> 指数衰减 (渐近稳定)")
```
