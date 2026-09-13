# 分块矩阵初等变换与Schur补降维公式

## 板块 1：核心定理与公式闭式
1. **Schur 补定义与行列式展开定理**：
   设分块方阵 $M = \begin{pmatrix} A & B \\ C & D \end{pmatrix}$：
   - 若 $A$ 可逆，定义 $A$ 的 Schur 补为 $S_A = D - C A^{-1} B$，则：
     $$\det(M) = \det(A) \det(D - C A^{-1} B)$$
   - 若 $D$ 可逆，定义 $D$ 的 Schur 补为 $S_D = A - B D^{-1} C$，则：
     $$\det(M) = \det(D) \det(A - B D^{-1} C)$$
2. **可交换分块行列式引理**：
   - 若 $C$ 与 $D$ 可交换（$CD = DC$），则 $\det\begin{pmatrix} A & B \\ C & D \end{pmatrix} = \det(AD - BC)$；
   - 若 $A$ 与 $C$ 可交换（$AC = CA$），则 $\det\begin{pmatrix} A & B \\ C & D \end{pmatrix} = \det(DA - CB)$。
3. **分块初等变换分解 (Block LDU Decomposition)**：
   $$\begin{pmatrix} I & 0 \\ -C A^{-1} & I \end{pmatrix} \begin{pmatrix} A & B \\ C & D \end{pmatrix} \begin{pmatrix} I & -A^{-1} B \\ 0 & I \end{pmatrix} = \begin{pmatrix} A & 0 \\ 0 & D - C A^{-1} B \end{pmatrix}$$

## 板块 2：判定条件与触发特征
- 题面给出高阶分块方阵，直接按行/列展开极为繁琐；
- 矩阵包含 $I + x y^T$（低秩扰动矩阵）求行列式 $\det(I_n + A B) = \det(I_m + B A)$ (Weinstein-Aronszajn 恒等式)。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造分块初等消元矩阵**：左乘 $\begin{pmatrix} I & 0 \\ -C A^{-1} & I \end{pmatrix}$ 将左下角 $C$ 化为零子块；
2. **两边取行列式**：利用三角分块矩阵行列式等于对角块行列式乘积；
3. **若 $A$ 不可逆时的摄动技巧 (Perturbation Method)**：
   令 $A(\epsilon) = A + \epsilon I$，当 $\epsilon > 0$ 充分小时 $A(\epsilon)$ 可逆，在连续性下令 $\epsilon \to 0^+$ 证明极限等式。

## 板块 4：反例与边界陷阱
- **非对易陷阱**：若 $C$ 与 $D$ 不可交换，$\det\begin{pmatrix} A & B \\ C & D \end{pmatrix} \ne \det(AD - BC)$（例如 $A=0, B=I, C=I, D=0$，$\det(M) = (-1)^n \ne \det(-I) = (-1)^n$，但当 $n$ 阶矩阵非对易时极易失误）。

## 板块 5：经典竞赛范例
**题目**：设 $u, v \in \mathbb{R}^n$ 为列向量，$\alpha \in \mathbb{R}$。证明：$\det(I_n + \alpha u v^T) = 1 + \alpha v^T u$。
**解析步骤**：
1. 构造 $(n+1) \times (n+1)$ 阶分块矩阵 $M = \begin{pmatrix} 1 & -v^T \\ \alpha u & I_n \end{pmatrix}$；
2. 依据左上角 $A = 1$ 的 Schur 补：$\det(M) = 1 \cdot \det(I_n - \alpha u (-v^T)) = \det(I_n + \alpha u v^T)$；
3. 依据右下角 $D = I_n$ 的 Schur 补：$\det(M) = \det(I_n) \cdot (1 - (-v^T) I_n^{-1} (\alpha u)) = 1 + \alpha v^T u$；
4. 两者相等，得证。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
n = 3
A = sp.Matrix([[2, 1, 0], [1, 2, 1], [0, 1, 2]])
B = sp.Matrix([[1, 0], [0, 1], [1, 1]])
C = sp.Matrix([[0, 1, 0], [1, 0, 1]])
D = sp.Matrix([[3, 1], [1, 3]])
M = sp.BlockMatrix([[A, B], [C, D]]).as_explicit()
det_M = M.det()
det_schur = A.det() * (D - C * A.inv() * B).det()
assert sp.simplify(det_M - det_schur) == 0
print("✅ Schur 补分块行列式断言精确相等:", det_M)
```
