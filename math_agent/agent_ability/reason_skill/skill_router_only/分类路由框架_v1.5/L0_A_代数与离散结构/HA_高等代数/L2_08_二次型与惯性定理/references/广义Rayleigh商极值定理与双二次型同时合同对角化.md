# 广义Rayleigh商极值定理与双二次型同时合同对角化

## 板块 1：核心定理与公式闭式
1. **双实二次型同时合同对角化定理**：
   设 $A, B \in \mathbb{R}^{n \times n}$ 为实对称矩阵，且**其中至少有一个正定**（设 $A > 0$）。则存在可逆实矩阵 $C \in \text{GL}(n, \mathbb{R})$ 使得：
   $$C^T A C = I_n, \quad C^T B C = \text{diag}(\lambda_1, \lambda_2, \dots, \lambda_n)$$
   其中 $\lambda_1 \le \lambda_2 \le \dots \le \lambda_n$ 为广义特征值方程 $\det(\lambda A - B) = 0$ 的全部实根（即 $A^{-1} B$ 的特征值）。
2. **广义 Rayleigh 商极值定理**：
   对任意非零向量 $x \in \mathbb{R}^n \setminus \{0\}$，广义 Rayleigh 商定义为 $R(x) = \frac{x^T B x}{x^T A x}$。则：
   $$\min_{x \ne 0} \frac{x^T B x}{x^T A x} = \lambda_{\min}(A^{-1}B), \quad \max_{x \ne 0} \frac{x^T B x}{x^T A x} = \lambda_{\max}(A^{-1}B)$$
3. **Courant-Fischer 极小极大原理 (Min-Max Theorem)**：
   $$\lambda_k = \min_{\dim V = k} \max_{x \in V \setminus \{0\}} \frac{x^T B x}{x^T A x} = \max_{\dim W = n-k+1} \min_{x \in W \setminus \{0\}} \frac{x^T B x}{x^T A x}$$

## 板块 2：判定条件与触发特征
- 题面要求在二次曲面 $x^T A x = 1$ 约束下求二次型 $x^T B x$ 的最大值或最小值；
- 振动系统固有频率与广义特征值问题。

## 板块 3：标准推导/证明骨架 (CoT)
1. **白化变换 (Whitening)**：因为 $A > 0$，存在正交阵或 Cholesky 分解使得 $A = (A^{1/2})^T A^{1/2}$；
2. **变量代换化为标准 Rayleigh 商**：令 $y = A^{1/2} x$，则 $\frac{x^T B x}{x^T A x} = \frac{y^T (A^{-1/2} B A^{-1/2}) y}{y^T y}$；
3. **应用实对称谱定理**：对称矩阵 $M = A^{-1/2} B A^{-1/2}$ 在单位球面上极值即为特征值最大/最小值；
4. **拼装合同矩阵**：令 $C = A^{-1/2} Q$（$Q$ 为使 $M$ 对角化的正交矩阵）。

## 板块 4：反例与边界陷阱
- **非正定陷阱**：若 $A$ 和 $B$ 均不定（既非正定也非负定），则**不一定能同时合同对角化**。

## 板块 5：经典竞赛范例
**题目**：设 $A$ 为实对称正定矩阵，$B$ 为实对称矩阵。求 $f(x) = x^T B x$ 在约束 $x^T A x = 1$ 下的极大值。
**解析**：
由广义 Rayleigh 商定理，在 $x^T A x = 1$ 约束下，$x^T B x = \frac{x^T B x}{x^T A x} = R(x)$。其极大值恰为广义特征值问题 $Bx = \lambda Ax \implies A^{-1} B x = \lambda x$ 的最大特征值 $\lambda_{\max}(A^{-1}B)$，达到极值的向量 $x$ 即为对应的广义特征向量。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[2, 0], [0, 1]]) # A > 0
B = sp.Matrix([[1, 1], [1, 3]]) # B 对称
A_inv_B = A.inv() * B
eigenvals = [float(v) for v in A_inv_B.eigenvals().keys()]
lambda_min, lambda_max = min(eigenvals), max(eigenvals)
assert lambda_min <= 0.5 and lambda_max >= 3.0
print(f"✅ 广义 Rayleigh 商极值区间断言严格成立: [{lambda_min:.3f}, {lambda_max:.3f}]")
```
