# QR迭代与Householder变换

## 板块 1：核心定理与公式闭式
1. **Householder 变换**：反射矩阵
   $$H = I - 2\frac{vv^T}{v^T v},\qquad v = x + \sigma\|x\|_2 e_1,\ \sigma = \operatorname{sign}(x_1)$$
   满足 $Hx = -\sigma\|x\|_2 e_1$，且 $H$ 正交对称（$H^TH=I,\ H=H^T$）。
2. **QR 分解**：$A\in\mathbb{R}^{m\times n}$ 可分解为 $A=QR$（$Q$ 正交、$R$ 上三角），用 $n-1$ 个 Householder 变换 $H_{n-1}\cdots H_1 A = R$，$Q = H_1\cdots H_{n-1}$。
3. **QR 迭代**：$A_0=A$，迭代
   $$A_k = Q_k R_k,\quad A_{k+1} = R_k Q_k$$
   因 $A_{k+1}=Q_k^T A_k Q_k$，所有 $A_k$ 与 $A$ 相似（保特征值）。若特征值模两两不同，$A_k$ 收敛到上三角（实 Schur 形），对角元收敛到特征值。
4. **带位移 QR（加速）**：$A_k-\mu_k I = Q_k R_k$，$A_{k+1} = R_k Q_k + \mu_k I$，位移 $\mu_k$ 接近特征值时可立方收敛。

## 板块 2：判定条件与触发特征
- 题面要求用 Householder 变换做 QR 分解；
- 要求描述/分析 QR 迭代收敛性；
- 求上 Hessenberg 化以加速 QR 迭代。

## 板块 3：标准推导/证明骨架 (CoT)
1. **Householder 构造**：取 $v = x-\alpha e_1$，要求 $Hx=\alpha e_1$，由 $Hx = x - 2\frac{v^Tx}{v^Tv}v$ 解得 $\alpha=\mp\|x\|_2$；
2. **QR 分解**：对第 $k$ 列构造 $H_k$ 使 $k+1\dots m$ 分量归零，逐列得 $R$；
3. **QR 迭代保特征值**：$A_{k+1}=R_kQ_k=Q_k^T(Q_kR_k)Q_k=Q_k^TA_kQ_k$，正交相似；
4. **收敛**：$Q_k\cdots Q_1\to Q$，$A_k\to Q^TAQ$（上三角）。

## 板块 4：反例与边界陷阱
- **Householder 符号选取**：取 $\sigma=\operatorname{sign}(x_1)$（$x_1=0$ 时取 $+1$）避免 $v$ 中灾难性抵消，取错符号精度受损；
- **QR 迭代对非对称矩阵收敛到实 Schur 形而非对角**：复特征值对应 $2\times2$ 块，不是严格上三角；
- **未先 Hessenberg 化**：直接 QR 迭代每步 $O(n^3)$，先化 Hessenberg 后每步 $O(n^2)$，可大幅加速。

## 板块 5：经典竞赛范例
**题目**：用 Householder 变换求 $x=(3,4)^T$ 的反射使 $Hx$ 落在 $e_1$ 方向。
**解析**：
1. $\|x\|_2=5$，$\sigma=\operatorname{sign}(3)=1$；
2. $v = x + 5e_1 = (8,4)^T$；
3. $H = I - 2\frac{vv^T}{v^Tv} = I - \frac{2}{80}\begin{bmatrix}64&32\\32&16\end{bmatrix} = \begin{bmatrix}-3/5&-4/5\\-4/5&3/5\end{bmatrix}$；
4. $Hx = \begin{bmatrix}-3/5&-4/5\\-4/5&3/5\end{bmatrix}\begin{bmatrix}3\\4\end{bmatrix} = \begin{bmatrix}-5\\0\end{bmatrix} = -5e_1$。

## 板块 6：numpy 验证断言代码
```python
import numpy as np
x = np.array([3.,4])
v = x + np.sign(x[0])*np.linalg.norm(x)*np.array([1.,0])
H = np.eye(2) - 2*np.outer(v,v)/(v@v)
assert np.allclose(H @ x, [-5, 0])
assert np.allclose(H @ H, np.eye(2))  # 正交
# QR 迭代求对称矩阵特征值
A = np.array([[2.,1],[1,2]])
for _ in range(100):
    Q, R = np.linalg.qr(A)
    A = R @ Q
assert abs(A[0,0]-3.0) < 1e-8 and abs(A[1,1]-1.0) < 1e-8
print("✅ Householder 与 QR 迭代断言成立: 特征值=%.6f, %.6f" % (A[0,0], A[1,1]))
```
