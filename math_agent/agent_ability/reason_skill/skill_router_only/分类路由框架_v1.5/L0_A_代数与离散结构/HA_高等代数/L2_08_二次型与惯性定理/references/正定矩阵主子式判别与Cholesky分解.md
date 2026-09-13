# 正定矩阵主子式判别与Cholesky分解

## 板块 1：核心定理与公式闭式
1. **正定矩阵充要条件定理 (Characterization of Positive Definite Matrices)**：
   设 $A \in \mathbb{R}^{n \times n}$ 为实对称矩阵，以下命题等价：
   - **定义**：对任意非零向量 $x \in \mathbb{R}^n \setminus \{0\}$，均有 $x^T A x > 0$；
   - **特征值准则**：$A$ 的所有特征值全为严格正数（$\lambda_i > 0$）；
   - **合同准则**：$A$ 合同于单位矩阵（$A = C^T I_n C = C^T C$，其中 $C$ 可逆）；
   - **Sylvester 顺序主子式准则**：$A$ 的所有顺序主子式均严格大于 0：
     $$\Delta_k = \det A\begin{pmatrix} 1, 2, \dots, k \\ 1, 2, \dots, k \end{pmatrix} > 0 \quad (\forall 1 \le k \le n)$$
2. **Cholesky 分解定理**：
   若 $A$ 为实对称正定矩阵，则存在唯一的具有严格正对角元的主对角下三角矩阵 $L$ 使得：
   $$A = L L^T$$
3. **半正定准则**：$A \ge 0 \iff$ $A$ 的**所有主子式**（共 $2^n - 1$ 个）均 $\ge 0$。

## 板块 2：判定条件与触发特征
- 证明多元二次函数的极小值点（Hessian 矩阵正定）；
- 证明矩阵不等式 $A \ge B > 0 \implies B^{-1} \ge A^{-1} > 0$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **计算顺序主子式**：逐阶计算 $\Delta_1 = a_{11}, \Delta_2 = a_{11}a_{22}-a_{12}^2, \dots, \Delta_n = \det(A)$；
2. **符号检验**：验证 $\Delta_k > 0$；
3. **构造 Cholesky 因子**：通过递推公式逐列求解 $L$ 的元素 $l_{jj} = \sqrt{a_{jj} - \sum_{k=1}^{j-1} l_{jk}^2}$。

## 板块 4：反例与边界陷阱
- **半正定顺序主子式陷阱**：**所有顺序主子式 $\ge 0$ 并不能保证半正定**！例如 $A = \begin{pmatrix} 0 & 0 \\ 0 & -1 \end{pmatrix}$，顺序主子式 $\Delta_1=0, \Delta_2=0 \ge 0$，但 $A$ 为负半定矩阵。半正定必须要求**全部主子式 $\ge 0$**！

## 板块 5：经典竞赛范例
**题目**：设 $A, B$ 为实对称正定矩阵。证明：$AB$ 的特征值全为正实数，且 $\det(A + B) > \det(A) + \det(B)$。
**解析**：
1. $AB = A^{1/2} (A^{1/2} B A^{1/2}) A^{-1/2}$，故 $AB$ 与对称正定矩阵 $A^{1/2} B A^{1/2}$ 相似，特征值必全为严格正实数；
2. $\det(A + B) = \det(A) \det(I + A^{-1/2} B A^{-1/2}) = \det(A) \prod (1 + \lambda_i) > \det(A)(1 + \prod \lambda_i) = \det(A) + \det(B)$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[4, 2], [2, 3]])
# 检验顺序主子式与 Cholesky
assert A[0,0] > 0 and A.det() > 0
L = A.cholesky()
assert L * L.T == A
print("✅ Cholesky 分解 A = L L^T 断言成立:", L)
```
