# Sylvester与Frobenius矩阵秩不等式证明骨架

## 板块 1：核心定理与公式闭式
1. **Sylvester 秩不等式 (Sylvester's Rank Inequality)**：
   设 $A \in F^{m \times n}, B \in F^{n \times p}$，则：
   $$\text{rank}(A) + \text{rank}(B) - n \le \text{rank}(AB) \le \min(\text{rank}(A), \text{rank}(B))$$
2. **Frobenius 秩不等式**：
   设 $A \in F^{m \times n}, B \in F^{n \times p}, C \in F^{p \times q}$，则：
   $$\text{rank}(ABC) \ge \text{rank}(AB) + \text{rank}(BC) - \text{rank}(B)$$
3. **加法秩不等式**：
   $$|\text{rank}(A) - \text{rank}(B)| \le \text{rank}(A + B) \le \text{rank}(A) + \text{rank}(B)$$
4. **分块矩阵秩定理**：
   $\text{rank}\begin{pmatrix} A & 0 \\ 0 & B \end{pmatrix} = \text{rank}(A) + \text{rank}(B)$。

## 板块 2：判定条件与触发特征
- 证明矩阵幂零性、幂等性或乘积的秩极值关系；
- 题面出现三个矩阵连续乘积 $ABC$ 证明秩的下界。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造大分块矩阵**：
   构造 $M = \begin{pmatrix} B & 0 \\ I_n & A \end{pmatrix}$ 或 $M = \begin{pmatrix} B & 0 \\ 0 & ABC \end{pmatrix}$；
2. **分块初等行列变换保持秩不变**：
   利用 $\begin{pmatrix} I & 0 \\ -A & I \end{pmatrix} \begin{pmatrix} B & 0 \\ I_n & A \end{pmatrix} \begin{pmatrix} I & -B \\ 0 & I \end{pmatrix} = \begin{pmatrix} 0 & -AB \\ I_n & 0 \end{pmatrix}$；
3. **两端秩比对**：
   $\text{rank}(M) = \text{rank}(B) + \text{rank}(A) = n + \text{rank}(AB) \implies \text{rank}(AB) = \text{rank}(A) + \text{rank}(B) - n$。

## 板块 4：反例与边界陷阱
- **中间维数陷阱**：Sylvester 不等式减去的是**中间相乘的列数 $n$**，不是矩阵行数。

## 板块 5：经典竞赛范例
**题目**：设 $A^2 = A$（幂等矩阵）。证明：$\text{rank}(A) + \text{rank}(I - A) = n$。
**解析**：因为 $A(I - A) = A - A^2 = 0$。由 Sylvester 秩不等式，$\text{rank}(A) + \text{rank}(I - A) - n \le \text{rank}(0) = 0 \implies \text{rank}(A) + \text{rank}(I - A) \le n$。又 $A + (I - A) = I_n \implies n = \text{rank}(I_n) \le \text{rank}(A) + \text{rank}(I - A)$。两式夹逼即得 $\text{rank}(A) + \text{rank}(I - A) = n$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[1, 0, 1], [0, 1, 1], [1, 1, 2]])
B = sp.Matrix([[1, 2], [2, 1], [1, 1]])
n = 3
rank_AB = (A * B).rank()
rank_A = A.rank()
rank_B = B.rank()
assert rank_AB >= rank_A + rank_B - n
print(f"✅ Sylvester 秩不等式验证成功: {rank_AB} >= {rank_A} + {rank_B} - {n}")
```
