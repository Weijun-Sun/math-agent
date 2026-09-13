# Laplace展开定理与伴随矩阵代数恒等式

## 板块 1：核心定理与公式闭式
1. **Laplace 展开定理**：
   在 $n$ 阶行列式 $D$ 中任意选定 $k$ 行（$1 \le k \le n-1$），则 $D$ 等于这 $k$ 行所组成的一切 $k$ 阶子式 $M_i$ 与其对应代数余子式 $A_i$ 的乘积之和：
   $$D = \sum_i M_i A_i, \quad A_i = (-1)^{(i_1+\dots+i_k) + (j_1+\dots+j_k)} \bar{M}_i$$
2. **伴随矩阵基本恒等式**：
   $$A A^* = A^* A = \det(A) I_n$$
3. **伴随矩阵的秩定理 (Rank Formula of Adjugate Matrix)**：
   $$\text{rank}(A^*) = \begin{cases} n, & \text{rank}(A) = n \\ 1, & \text{rank}(A) = n - 1 \\ 0, & \text{rank}(A) \le n - 2 \end{cases}$$
4. **伴随矩阵的代数性质**：
   - $\det(A^*) = (\det A)^{n-1}$；
   - $(A^*)^* = (\det A)^{n-2} A \quad (n \ge 2)$；
   - $(AB)^* = B^* A^*$；
   - $(A^T)^* = (A^*)^T$。

## 板块 2：判定条件与触发特征
- 题面给出 $A^* = A$ 或 $A^* = A^{-1}$，求解矩阵 $A$ 的特征值或行列式；
- 证明涉及 $A^*$ 秩的零空间性质（当 $\text{rank}(A)=n-1$ 时，$A^*$ 的列向量构成了 $Ax=0$ 的基础解系）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **利用 $A A^* = \det(A) I$ 两端取行列式**：$\det(A) \det(A^*) = (\det A)^n \implies \det(A^*) = (\det A)^{n-1}$（非奇异时）；
2. **秩的分类讨论法**：
   - $\text{rank}(A)=n \implies A^*$ 可逆，$\text{rank}(A^*)=n$；
   - $\text{rank}(A)=n-1 \implies \exists$ 非零 $n-1$ 阶子式 $\implies A^* \ne 0 \implies \text{rank}(A^*) \ge 1$；结合 Sylvester 秩不等式 $\text{rank}(A) + \text{rank}(A^*) - n \le \text{rank}(AA^*) = 0 \implies \text{rank}(A^*) \le 1$，故 $\text{rank}(A^*)=1$；
   - $\text{rank}(A) \le n-2 \implies$ 所有 $n-1$ 阶子式为 $0 \implies A^* = 0 \implies \text{rank}(A^*)=0$。

## 板块 4：反例与边界陷阱
- **常数倍陷阱**：$(kA)^* = k^{n-1} A^*$（切不可写成 $k A^*$）；
- **二阶矩阵特殊性**：当 $n=2$ 时，$(A^*)^* = (\det A)^0 A = A$。

## 板块 5：经典竞赛范例
**题目**：设 $A$ 为 $n$ 阶实方阵且 $\text{rank}(A) = n-1$。证明：存在非零向量 $x, y \in \mathbb{R}^n$ 使得 $A^* = x y^T$。
**解析步骤**：
1. 因为 $\text{rank}(A) = n-1$，由秩定理知 $\text{rank}(A^*) = 1$；
2. 任意秩为 1 的矩阵必可表示为一个非零列向量与非零行向量的外积形式，即 $A^* = x y^T$；
3. 且由 $A A^* = 0 \implies A x y^T = 0 \implies A x = 0$（即 $x$ 为 $Ax=0$ 的基础解系）；由 $A^* A = 0 \implies y^T A = 0$（即 $y$ 为 $A^T y = 0$ 的基础解系）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[1, 2, 3], [2, 4, 6], [1, 1, 1]]) # rank = 2 = n-1
Adj = A.adjugate()
assert A.rank() == 2 and Adj.rank() == 1
assert A * Adj == sp.zeros(3, 3)
print("✅ 伴随矩阵秩为 1 且 A * Adj == 0 严格成立")
```
