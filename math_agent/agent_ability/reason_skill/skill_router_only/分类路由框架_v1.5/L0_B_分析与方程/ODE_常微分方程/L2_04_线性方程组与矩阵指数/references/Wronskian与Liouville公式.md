# Wronskian与Liouville公式

## 板块 1：核心定理与公式闭式
1. **Wronskian 定义 (Wronskian)**：
   对 $n$ 个函数 $x_1(t), \ldots, x_n(t)$（或 $n$ 个解向量），
   $$W(t) = \det\begin{pmatrix} x_1 & x_2 & \cdots & x_n \\ x_1' & x_2' & \cdots & x_n' \\ \vdots & & & \vdots \\ x_1^{(n-1)} & x_2^{(n-1)} & \cdots & x_n^{(n-1)} \end{pmatrix}$$
   对线性系统 $x' = A(t)x$，$W(t) = \det X(t)$（$X$ 为基本解矩阵）。
2. **Liouville 公式 (Liouville / Abel's Identity)**：
   对 $x' = A(t)x$，Wronskian 满足
   $$W'(t) = \mathrm{tr}\big(A(t)\big)\,W(t) \;\Longrightarrow\; W(t) = W(t_0)\,e^{\int_{t_0}^{t}\mathrm{tr}\,A(s)\,ds}$$
   特别地，$\mathrm{tr}\,A = 0$ 时 $W$ 为常数。
3. **线性相关判据**：$x_1, \ldots, x_n$（线性齐次方程的解组）在区间上线性无关 $\iff W(t) \ne 0$ 于该区间（一点非零即可，因为 $W(t) = W(t_0)e^{\int \mathrm{tr}A}$ 恒非零或恒零）。
4. **标量高阶 ODE 形式**：对 $y^{(n)} + a_{n-1}y^{(n-1)} + \cdots + a_0 y = 0$，化为系统后 $\mathrm{tr}\,A = -a_{n-1}$，故 $W(t) = W(t_0)e^{-\int a_{n-1}dt}$。

## 板块 2：判定条件与触发特征
- 判断一组函数/一组解是否线性相关或无关；
- 证明/应用 Liouville 公式 $W' = \mathrm{tr}(A)W$；
- 涉及解空间的维数与基本解组；
- 用 Wronskian 求另一个解、验证基本解矩阵可逆。

## 板块 3：标准推导/证明骨架 (CoT)
1. **化系统**：把标量高阶方程化为 $x' = A(t)x$ 形式（若适用），或直接用解矩阵 $X$；
2. **求 Wronskian 的导数**：$W'(t) = \sum_i \det(X_i')$（$X_i'$ 为第 $i$ 列换成 $X_i'$ 的矩阵），每列代入 $x_j' = Ax_j$；
3. **化简为迹**：逐行展开后除对角线外各行线性相关，只剩 $\mathrm{tr}(A)W$；
4. **积分得 Liouville**：$W(t) = W(t_0)e^{\int_{t_0}^t \mathrm{tr}A\,ds}$；
5. **判定相关性**：由 $W \equiv 0$ 或 $W \not\equiv 0$ 给出线性相关/无关结论。

## 板块 4：反例与边界陷阱
- **等价条件区间**：$W \ne 0$ 与线性无关的等价只对**线性齐次方程的解组**成立；一般函数组 $W \equiv 0$ 推不出线性相关（需额外条件）；
- **Liouville 的 Jacobi 展开错**：逐行求导后合并，漏项或符号错会得到错误迹；
- **$\mathrm{tr}\,A$ 的计算**：$x' = Ax$ 时 $W' = \mathrm{tr}(A)W$；标量方程 $y'' + py' + qy = 0$ 对应 $W' = -pW$（注意符号）；
- **非齐次/一般函数组**：$W \equiv 0$ 但函数组线性无关的反例存在（如 $t^2$ 与 $t|t|$ 在含 0 区间）。

## 板块 5：经典竞赛范例
**题目**：对 $x' = A(t)x$ 证明 Liouville 公式 $W' = \mathrm{tr}(A)W$。
**解析**：
1. 设 $X$ 为基本解矩阵，$W = \det X$；由 Jacobi 公式 $W' = \mathrm{tr}(X^{-1}X') = \mathrm{tr}(X^{-1}AX) = \mathrm{tr}(A)$（迹在相似变换下不变）；
2. 或逐行展开：$W' = \sum_i \det(X \text{ 的第 } i \text{ 行换成导数})$，代入 $x_j' = Ax_j$，逐项消去得 $\mathrm{tr}(A)W$；
3. 积分得 $W(t) = W(t_0)e^{\int_{t_0}^t \mathrm{tr}A(s)\,ds}$。

**题目**：线性系统 $x_i' = \sum_j a_{ij}x_j$（$a_{ij} > 0$），$n$ 个解 $x_1, \ldots, x_n$ 均满足 $x_i(t) \to 0$（$t \to \infty$），证明它们线性相关。
**解析**：
1. 反设线性无关，则它们构成基本解组，张成整个解空间；
2. 由 Perron-Frobenius（$a_{ij} > 0$）谱半径 $\rho(A) > 0$ 是正特征值，对应正特征向量 $v > 0$，$x(t) = e^{\rho(A)t}v$ 是非零解且指数增长（不趋于 0）；
3. 因基本解组张成解空间，存在常数使 $\sum c_i x_i(t) = e^{\rho(A)t}v$；但左边每个 $x_i \to 0$ 故左边 $\to 0$，与右边指数增长矛盾；
4. 故线性相关（亦可由 $\mathrm{tr}(A) > 0 \Rightarrow W$ 指数增长非零，与全趋于 0 矛盾）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
t = sp.symbols('t')

# Liouville: x'=A x, W'=tr(A)W
# tr(A)=0 情形: A=[[0,1],[-1,0]], W 恒为常数
A1 = sp.Matrix([[0, 1], [-1, 0]])
Phi1 = sp.exp(A1*t)
W1 = sp.simplify(sp.det(Phi1))
assert sp.simplify(W1 - 1) == 0
print("OK Liouville: tr(A)=0 -> W 常数 =", W1)

# tr(A)=3 情形: A=[[1,0],[0,2]], W(t)=e^{3t}
A2 = sp.Matrix([[1, 0], [0, 2]])
Phi2 = sp.exp(A2*t)
W2 = sp.det(Phi2)
assert sp.simplify(W2 - sp.exp(3*t)) == 0
print("OK Liouville: W(t) = W(0) e^{tr(A)t} =", W2)

# 一般: 验证 d/dt det(Phi) == tr(A) det(Phi)
A3 = sp.Matrix([[-1, 2], [0, -4]])
Phi3 = sp.exp(A3*t)
W3 = sp.det(Phi3)
trA3 = A3.trace()
assert sp.simplify(sp.diff(W3, t) - trA3*W3) == 0
print("OK Liouville 微分形式: W' = tr(A) W")
```
