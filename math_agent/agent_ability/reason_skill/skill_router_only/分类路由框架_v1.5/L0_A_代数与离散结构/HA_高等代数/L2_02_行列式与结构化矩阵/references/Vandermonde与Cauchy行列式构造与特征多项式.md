# Vandermonde与Cauchy行列式构造与特征多项式

## 板块 1：核心定理与公式闭式
1. **Vandermonde 行列式**：
   $$V(x_1, x_2, \dots, x_n) = \begin{vmatrix} 1 & 1 & \dots & 1 \\ x_1 & x_2 & \dots & x_n \\ \vdots & \vdots & \ddots & \vdots \\ x_1^{n-1} & x_2^{n-1} & \dots & x_n^{n-1} \end{vmatrix} = \prod_{1 \le j < i \le n} (x_i - x_j)$$
2. **广义带权/缺行 Vandermonde 行列式**：
   若将第 $k$ 行替换为 $x_i^n$，则行列式值为 $\prod_{j < i} (x_i - x_j) \cdot e_1(x_1, \dots, x_n)$（其中 $e_1$ 为初等对称多项式）。
3. **Cauchy 分式行列式**：
   $$\det\left( \frac{1}{x_i + y_j} \right)_{n \times n} = \frac{\prod_{1 \le j < i \le n} (x_i - x_j)(y_i - y_j)}{\prod_{i=1}^n \prod_{j=1}^n (x_i + y_j)}$$

## 板块 2：判定条件与触发特征
- 矩阵元素具有 $x_i^{j-1}$ 幂次形态或 $\frac{1}{x_i + y_j}$ 分式形态；
- 循环矩阵 (Circulant Matrix) 行列式计算 $\det(C) = \prod_{j=0}^{n-1} P(\omega^j)$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造多项式法**：将某一行变量替换为自由变量 $x$，将行列式视为关于 $x$ 的多项式 $P(x)$；
2. **寻找多项式零点**：根据行列式两行相同为 0，确定 $P(x)$ 的根为 $x_1, \dots, x_{n-1}$；
3. **比较最高次项系数**：由数学归纳法递推求出多项式首项，得出连乘积闭式。

## 板块 4：反例与边界陷阱
- **下标顺序陷阱**：公式中为 $j < i$ 时取 $(x_i - x_j)$（即大下标减小下标），若颠倒会导致符号相差 $(-1)^{n(n-1)/2}$。

## 板块 5：经典竞赛范例
**题目**：计算 $n$ 阶三对角行列式 $D_n = \det\begin{pmatrix} a+b & ab & 0 & \dots \\ 1 & a+b & ab & \dots \\ 0 & 1 & a+b & \dots \end{pmatrix}$。
**解析**：按第一行展开得二阶常系数齐次线性递推：$D_n = (a+b)D_{n-1} - ab D_{n-2}$，特征方程 $r^2 - (a+b)r + ab = 0 \implies r = a, b$。当 $a \ne b$ 时通解为 $D_n = \frac{a^{n+1} - b^{n+1}}{a - b}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x1, x2, x3 = sp.symbols('x1 x2 x3')
V = sp.Matrix([[1, 1, 1], [x1, x2, x3], [x1**2, x2**2, x3**2]])
det_calc = V.det()
det_form = (x2 - x1) * (x3 - x1) * (x3 - x2)
assert sp.simplify(det_calc - det_form) == 0
print("✅ Vandermonde 行列式断言严格成立:", det_calc)
```
