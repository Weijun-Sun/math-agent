# Gram-Schmidt正交化与正交补投影定理

## 板块 1：核心定理与公式闭式
1. **Gram-Schmidt 正交化递推公式**：
   设 $\alpha_1, \dots, \alpha_m$ 为内积空间中的线性无关向量组。正交化向量组 $\beta_1, \dots, \beta_m$ 定义为：
   $$\beta_1 = \alpha_1$$
   $$\beta_k = \alpha_k - \sum_{j=1}^{k-1} \frac{\langle \alpha_k, \beta_j \rangle}{\langle \beta_j, \beta_j \rangle} \beta_j \quad (k=2, 3, \dots, m)$$
   单位化得到标准正交基 $e_k = \frac{\beta_k}{\|\beta_k\|}$。
2. **正交补投影定理 (Orthogonal Decomposition Theorem)**：
   若 $W$ 为有限维内积空间 $V$ 的子空间，则：
   $$V = W \oplus W^\perp, \quad \dim(V) = \dim(W) + \dim(W^\perp)$$
3. **正交投影与最佳逼近定理**：
   对任意 $v \in V$，$v = w + w^\perp$（$w \in W, w^\perp \in W^\perp$）。正交投影 $w = P_W(v)$ 满足：
   $$\|v - P_W(v)\| = \min_{u \in W} \|v - u\|$$

## 板块 2：判定条件与触发特征
- 题面要求求函数在子空间上的最佳平方逼近多项式（Legendre 多项式）；
- 求解超定线性方程组的最小二乘解 $\min \|Ax - b\|^2 \implies A^T A x = A^T b$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **依次构造正交向量**：减去在已有正交基上的分量投影；
2. **验证正交性与张成等价性**：归纳证明 $\text{span}(\beta_1, \dots, \beta_k) = \text{span}(\alpha_1, \dots, \alpha_k)$；
3. **QR 分解组装**：将正交化过程矩阵化表示为 $A = QR$（$Q$ 列正交，$R$ 上三角且对角元为正）。

## 板块 4：反例与边界陷阱
- **投影公式分母陷阱**：在未单位化的正交基上做投影时，分母必须除以 $\|\beta_j\|^2 = \langle \beta_j, \beta_j \rangle$。

## 板块 5：经典竞赛范例
**题目**：在内积空间 $C[-1, 1]$（内积定义为 $\langle f, g \rangle = \int_{-1}^1 f(x)g(x)dx$）中，将向量组 $1, x, x^2$ 正交化。
**解析**：
$\beta_1 = 1$；
$\beta_2 = x - \frac{\int_{-1}^1 x\cdot 1 dx}{\int_{-1}^1 1 dx} 1 = x - 0 = x$；
$\beta_3 = x^2 - \frac{\int_{-1}^1 x^2\cdot 1 dx}{\int_{-1}^1 1 dx} 1 - \frac{\int_{-1}^1 x^2\cdot x dx}{\int_{-1}^1 x^2 dx} x = x^2 - \frac{2/3}{2} - 0 = x^2 - \frac{1}{3}$。
（此即 Legendre 多项式的正交基）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
v1 = sp.Matrix([1, 1, 0])
v2 = sp.Matrix([1, 0, 1])
# Gram-Schmidt 正交化
ortho = sp.GramSchmidt([v1, v2], orthonormal=True)
assert ortho[0].dot(ortho[1]) == 0
assert ortho[0].norm() == 1 and ortho[1].norm() == 1
print("✅ Gram-Schmidt 标准正交化断言严格成立")
```
