# Sylvester惯性定理与正负惯性指数判别

## 板块 1：核心定理与公式闭式
1. **Sylvester 惯性定理 (Sylvester's Law of Inertia)**：
   设实二次型 $f(x) = x^T A x$ 经任意非退化实线性变换化为规范形：
   $$f = y_1^2 + \dots + y_p^2 - y_{p+1}^2 - \dots - y_{p+q}^2$$
   则正项项数 $p$（正惯性指数）与负项项数 $q$（负惯性指数）由二次型矩阵 $A$ 唯一确定，**与所选用的具体可逆线性变换完全无关**。
   - 秩定理：$\text{rank}(A) = p + q$；
   - 符号差定义：$s = p - q$。
2. **实对称矩阵合同分类定理**：
   两个 $n$ 阶实对称矩阵 $A$ 与 $B$ 合同（$A \simeq B$）**当且仅当它们具有完全相同的正惯性指数 $p$ 和负惯性指数 $q$**。

## 板块 2：判定条件与触发特征
- 题面要求判断两个含参数的对称矩阵是否合同；
- 证明某线性空间上正定子空间的最大维数。

## 板块 3：标准推导/证明骨架 (CoT)
1. **最大维数极值刻画法**：
   $p = \max \{ \dim W \mid W \le \mathbb{R}^n, \forall x \in W \setminus \{0\}, x^T A x > 0 \}$；
2. **反证法证明唯一性**：设存在两种规范形且正项数 $p_1 < p_2$，构造正定子空间与负半定子空间的维数交集非零导出矛盾；
3. **特征值符号等价性**：$p$ 等于 $A$ 的**严格正特征值个数**，$q$ 等于 $A$ 的**严格负特征值个数**。

## 板块 4：反例与边界陷阱
- **数域依赖性**：在复数域 $\mathbb{C}$ 上，负号可以通过虚数单位 $i$ 吸收（$i^2 = -1$），故在 $\mathbb{C}$ 上只有秩是不变量，正负惯性指数只在**实数域 $\mathbb{R}$ 上有意义**！

## 板块 5：经典竞赛范例
**题目**：设 $A, B$ 为 $n$ 阶实对称正定矩阵。证明：分块矩阵 $M = \begin{pmatrix} A & C \\ C^T & -B \end{pmatrix}$ 的正惯性指数必为 $n$，负惯性指数必为 $n$。
**解析**：
作分块合同变换：令 $P = \begin{pmatrix} I & 0 \\ -C^T A^{-1} & I \end{pmatrix}$，则 $P M P^T = \begin{pmatrix} A & 0 \\ 0 & -B - C^T A^{-1} C \end{pmatrix}$。因为 $A > 0$（$n$ 个正特征值），且 $B > 0, A^{-1} > 0 \implies B + C^T A^{-1} C > 0 \implies - (B + C^T A^{-1} C) < 0$（$n$ 个负特征值）。由 Sylvester 惯性定理，合同变换保持惯性指数不变，故 $M$ 的正惯性指数为 $n$，负惯性指数为 $n$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[2, 0], [0, 3]])
B = sp.Matrix([[1, 0], [0, 4]])
C = sp.Matrix([[1, 1], [0, 1]])
M = sp.BlockMatrix([[A, C], [C.T, -B]]).as_explicit()
eigenvals = M.eigenvals()
pos = sum(mult for val, mult in eigenvals.items() if val > 0)
neg = sum(mult for val, mult in eigenvals.items() if val < 0)
assert pos == 2 and neg == 2
print("✅ 分块矩阵惯性指数断言成立: p=2, q=2")
```
