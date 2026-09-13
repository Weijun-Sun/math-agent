# Cauchy-Binet二项展开公式与子式乘积

## 板块 1：核心定理与公式闭式
1. **Cauchy-Binet 展开定理**：
   设 $A$ 为 $m \times n$ 矩阵，$B$ 为 $n \times m$ 矩阵。
   - 若 $m > n$，则 $\det(AB) = 0$；
   - 若 $m = n$，则 $\det(AB) = \det(A)\det(B)$；
   - 若 $m < n$，则 $\det(AB)$ 等于 $A$ 的所有 $m$ 阶子式与其在 $B$ 中对应行标构成的 $m$ 阶子式乘积之和：
     $$\det(AB) = \sum_{1 \le j_1 < j_2 < \dots < j_m \le n} A\begin{pmatrix} 1, 2, \dots, m \\ j_1, j_2, \dots, j_m \end{pmatrix} B\begin{pmatrix} j_1, j_2, \dots, j_m \\ 1, 2, \dots, m \end{pmatrix}$$
2. **Lagrange 恒等式推论 ($m=2$)**：
   $$\left( \sum_{i=1}^n a_i^2 \right)\left( \sum_{i=1}^n b_i^2 \right) - \left( \sum_{i=1}^n a_i b_i \right)^2 = \sum_{1 \le i < j \le n} (a_i b_j - a_j b_i)^2 \ge 0$$
3. **Gram 矩阵与欧氏体积**：
   $\det(A^T A) = \sum_\alpha (\det A_\alpha)^2 \ge 0$，当且仅当 $A$ 列满秩时 $\det(A^T A) > 0$。

## 板块 2：判定条件与触发特征
- 题面要求计算由列向量内积构成的 Gram 行列式 $\det(\langle v_i, v_j \rangle)$；
- 证明 Cauchy-Schwarz 不等式的多维代数广义形式。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造分块初等变换矩阵**：
   在 $(m+n) \times (m+n)$ 阶分块矩阵 $M = \begin{pmatrix} I_n & 0 \\ A & I_m \end{pmatrix}\begin{pmatrix} I_n & B \\ 0 & 0 \end{pmatrix}$ 上应用初等变换；
2. **Laplace 展开求双重表示**：分别按前 $n$ 列和后 $m$ 列进行 Laplace 展开，两式比对即得 Cauchy-Binet 定理。

## 板块 4：反例与边界陷阱
- **行列不对称**：$\det(BA)$ 与 $\det(AB)$ 阶数不同，当 $m < n$ 时 $\det(AB)$ 通常非零，而 $\det(BA) = 0$（因 $\text{rank}(BA) \le m < n$）。

## 板块 5：经典竞赛范例
**题目**：设 $x_1, \dots, x_n$ 与 $y_1, \dots, y_n$ 为实数。证明：
$\det \begin{pmatrix} \sum x_i^2 & \sum x_i y_i \\ \sum x_i y_i & \sum y_i^2 \end{pmatrix} = \sum_{1 \le i < j \le n} (x_i y_j - x_j y_i)^2$。
**解析**：取 $A = \begin{pmatrix} x_1 & x_2 & \dots & x_n \\ y_1 & y_2 & \dots & y_n \end{pmatrix}_{2 \times n}$，$B = A^T$。由 Cauchy-Binet 公式直接展开即得。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[1, 2, 3], [0, 1, 1]]) # 2x3
B = sp.Matrix([[1, 0], [2, 1], [1, 1]]) # 3x2
det_AB = (A * B).det()
# Cauchy-Binet 展开求和
cb_sum = 0
for cols in [(0, 1), (0, 2), (1, 2)]:
    A_sub = A[:, cols].det()
    B_sub = B[cols, :].det()
    cb_sum += A_sub * B_sub
assert det_AB == cb_sum
print("✅ Cauchy-Binet 展开等式精确成立:", det_AB)
```
