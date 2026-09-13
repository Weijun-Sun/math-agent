# lambda矩阵Smith标准形与初等变换

## 板块 1：核心定理与公式闭式
1. **Smith 标准形定理 (Smith Normal Form)**：
   设 $A(\lambda) \in F[\lambda]^{m \times n}$ 且 $\text{rank}(A(\lambda)) = r$。则存在可逆 $\lambda$ 矩阵 $P(\lambda), Q(\lambda)$，使得：
   $$P(\lambda) A(\lambda) Q(\lambda) = \begin{pmatrix} d_1(\lambda) & & & & \\ & d_2(\lambda) & & & \\ & & \ddots & & \\ & & & d_r(\lambda) & \\ & & & & 0 \end{pmatrix}$$
   其中 $d_i(\lambda)$ 为首一多项式，且满足严格整除链：$d_1(\lambda) \mid d_2(\lambda) \mid \dots \mid d_r(\lambda)$。
2. **不变因子与行列式因子公式**：
   记 $D_k(\lambda)$ 为 $A(\lambda)$ 的所有 $k$ 阶子式的首一最大公因式（行列式因子），则：
   $$d_1(\lambda) = D_1(\lambda), \quad d_k(\lambda) = \frac{D_k(\lambda)}{D_{k-1}(\lambda)} \quad (k=2, 3, \dots, r)$$

## 板块 2：判定条件与触发特征
- 题面要求求特征矩阵 $\lambda I - A$ 的 Smith 标准形或不变因子；
- 证明两矩阵相似的充要条件（特征矩阵具有完全相同的不变因子或初等因子）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **辗转相除法化简左上角**：通过初等行列变换使得 $(1,1)$ 位置多项式次数最低，并整除第一行第一列所有元素；
2. **消去首行首列其余元素**：化为 $\begin{pmatrix} d_1(\lambda) & 0 \\ 0 & A_1(\lambda) \end{pmatrix}$；
3. **归纳递推化简子矩阵**：重复上述步骤直到完全对角化。

## 板块 4：反例与边界陷阱
- **非可逆变换陷阱**：在 $\lambda$ 矩阵中，乘以非零多项式 $c(\lambda)$ **不是初等变换**，只有乘以非零常数 $c \in F^*$ 才是初等变换。

## 板块 5：经典竞赛范例
**题目**：设 $A = \begin{pmatrix} 1 & 0 \\ 0 & 1 \end{pmatrix}$ 与 $B = \begin{pmatrix} 1 & 1 \\ 0 & 1 \end{pmatrix}$。通过初等因子判断 $A$ 与 $B$ 是否相似。
**解析**：
$\lambda I - A = \begin{pmatrix} \lambda-1 & 0 \\ 0 & \lambda-1 \end{pmatrix} \implies D_1 = \lambda-1, D_2 = (\lambda-1)^2 \implies d_1 = \lambda-1, d_2 = \lambda-1$，初等因子为 $\lambda-1, \lambda-1$；
$\lambda I - B = \begin{pmatrix} \lambda-1 & -1 \\ 0 & \lambda-1 \end{pmatrix} \implies D_1 = 1, D_2 = (\lambda-1)^2 \implies d_1 = 1, d_2 = (\lambda-1)^2$，初等因子为 $(\lambda-1)^2$；
初等因子组不同，故 $A$ 与 $B$ 不相似。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
lam = sp.Symbol('lambda')
A = sp.Matrix([[lam-1, -1], [0, lam-1]])
# 检验行列式因子 D1=1, D2=(lam-1)^2
d1 = sp.gcd(sp.gcd(A[0,0], A[0,1]), sp.gcd(A[1,0], A[1,1]))
d2 = A.det()
assert d1 == 1 and sp.factor(d2) == (lam - 1)**2
print("✅ 行列式因子与不变因子计算断言精确成立")
```
