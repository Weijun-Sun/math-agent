# Cayley-Hamilton定理与极小多项式计算

## 板块 1：核心定理与公式闭式
1. **Cayley-Hamilton 定理**：
   设 $A \in F^{n \times n}$，其特征多项式为 $f(\lambda) = \det(\lambda I_n - A) = \lambda^n - \text{tr}(A)\lambda^{n-1} + \dots + (-1)^n \det(A)$，则：
   $$f(A) = A^n - \text{tr}(A)A^{n-1} + \dots + (-1)^n \det(A) I_n = 0$$
2. **极小多项式定理**：
   使 $m(A) = 0$ 的次数最低的首一多项式 $m_A(\lambda)$ 称为 $A$ 的极小多项式。
   - $m_A(\lambda) \mid f(\lambda)$，且 $m_A(\lambda)$ 与 $f(\lambda)$ 在代数闭包上拥有**完全相同的根（特征值）**；
   - **对角化充要条件**：$A$ 可相似对角化当且仅当 $m_A(\lambda)$ 在数域 $F$ 上可分解为**互异一次因式的乘积**（即 $m_A(\lambda) = \prod_{i=1}^k (\lambda - \lambda_i)$ 无重根）。
3. **矩阵函数计算**：若 $g(x) = q(x) m_A(x) + r(x)$（$\deg r < \deg m_A$），则 $g(A) = r(A)$。

## 板块 2：判定条件与触发特征
- 题面给出高次幂矩阵多项式 $A^{100}$ 或求 $e^{At}$；
- 证明矩阵可逆条件下的逆元表达式 $A^{-1} = P(A)$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **求特征多项式**：计算 $f(\lambda) = \det(\lambda I - A)$；
2. **候选因式分解**：列出 $f(\lambda)$ 的所有无重根/降幂因式作为候选 $m(\lambda)$；
3. **验证零矩阵**：代入最小候选验证 $m(A) = 0$；
4. **带余除法降幂**：计算待求多项式除以 $m_A(\lambda)$ 的余式并代入 $A$。

## 板块 4：反例与边界陷阱
- **伪证明陷阱**：切不可写出“把 $\lambda = A$ 代入 $\det(\lambda I - A) = \det(A - A) = \det(0) = 0$”（这是极其严重的伪证明，$\det$ 是标量而非矩阵多项式）。

## 板块 5：经典竞赛范例
**题目**：设 $A \in \mathbb{R}^{3 \times 3}$ 满足 $A^3 + A = 0$。证明：$A$ 与矩阵 $\begin{pmatrix} 0 & 0 & 0 \\ 0 & 0 & -1 \\ 0 & 1 & 0 \end{pmatrix}$ 相似。
**解析**：
$A(A^2 + I) = 0 \implies m_A(\lambda) \mid \lambda(\lambda^2 + 1) = \lambda(\lambda - i)(\lambda + i)$。在复数域上无重根，故 $A$ 在 $\mathbb{C}$ 上可对角化，特征值为 $0, i, -i$。在实数域上的实 Jordan 标准形恰为所给块对角矩阵。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[1, 2], [3, 4]])
charpoly = A.charpoly().as_expr()
# 验证 Cayley-Hamilton 定理
assert A**2 - A.trace()*A + A.det()*sp.eye(2) == sp.zeros(2, 2)
print("✅ Cayley-Hamilton 定理断言成功: A^2 - tr(A)A + det(A)I = 0")
```
