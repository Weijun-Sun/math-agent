# Cholesky分解与追赶法

## 板块 1：核心定理与公式闭式
1. **Cholesky 分解**：若 $A$ 对称正定（$A=A^T\succ 0$），则存在唯一对角元为正的下三角 $L$ 使
   $$A = LL^T$$
   递推：$l_{kk} = \sqrt{a_{kk}-\sum_{j=1}^{k-1}l_{kj}^2}$，$l_{ik} = \frac{1}{l_{kk}}\left(a_{ik}-\sum_{j=1}^{k-1}l_{ij}l_{kj}\right)$（$i>k$）。
2. **改进平方根法（$LDL^T$）**：对称但不一定正定时，$A=LDL^T$（$L$ 单位下三角、$D$ 对角），无需开方，可推广到不定矩阵。
3. **追赶法（Thomas 算法）**：三对角矩阵
   $$A = \begin{bmatrix}b_1&c_1\\a_2&b_2&c_2\\&\ddots&\ddots&\ddots\\&&a_n&b_n\end{bmatrix}$$
   递推（$u_i$ 为 $U$ 对角）：
   $$u_1=b_1,\quad l_i = a_i/u_{i-1},\quad u_i = b_i - l_i c_{i-1}\ (i=2,\dots,n)$$
   追（$Ly=d$）：$y_1=d_1,\ y_i=d_i-l_iy_{i-1}$；赶（$Ux=y$）：$x_n=y_n/u_n,\ x_i=(y_i-c_ix_{i+1})/u_i$。
4. **追赶法稳定性**：若 $A$ 严格对角占优（$|b_i|>|a_i|+|c_i|$），则 $u_i\ne0$，算法稳定且不选主元。

## 板块 2：判定条件与触发特征
- 题面给出对称正定矩阵要求 Cholesky 分解；
- 给出三对角矩阵要求用追赶法求解；
- 判断矩阵是否正定（顺序主子式 > 0）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **Cholesky**：设 $A=LL^T$，比较 $a_{ik}=\sum_{j=1}^{\min(i,k)}l_{ij}l_{kj}$，从 $k=1$ 到 $n$ 逐列解出 $l_{kk},l_{ik}$；
2. **正定性保证**：由顺序主子式 $>0$ 得 $l_{kk}^2=\Delta_k/\Delta_{k-1}>0$，$l_{kk}$ 为实数；
3. **追赶法**：设 $L$ 单位下双对角、$U$ 上双对角（对角为 $u_i$），比较三对角元素得递推；
4. **稳定性**：严格对角占优下归纳证明 $|u_i|>|c_i|\ge0$ 且 $u_i\ne0$。

## 板块 4：反例与边界陷阱
- **Cholesky 仅适用于对称正定**：对称不定矩阵（如 $\text{diag}(1,-1)$）无法开方分解，须用 $LDL^T$ 或选主元；
- **遗忘平方根**：$l_{kk}$ 取正平方根，若 $a_{kk}-\sum l_{kj}^2\le0$ 说明矩阵非正定，算法终止；
- **追赶法条件**：非对角占优的三对角矩阵追赶法可能遇到 $u_i=0$ 需选主元（如 $A=\begin{bmatrix}0&1\\1&0\end{bmatrix}$）。

## 板块 5：经典竞赛范例
**题目**：对 $A=\begin{bmatrix}4&2\\2&3\end{bmatrix}$ 做 Cholesky 分解并验证正定性。
**解析**：
1. 顺序主子式 $\Delta_1=4>0$，$\Delta_2=\det A=12-4=8>0$，故 $A$ 正定；
2. $l_{11}=\sqrt{4}=2$，$l_{21}=a_{21}/l_{11}=2/2=1$，$l_{22}=\sqrt{3-1^2}=\sqrt2$；
3. $L=\begin{bmatrix}2&0\\1&\sqrt2\end{bmatrix}$，验证 $LL^T=\begin{bmatrix}4&2\\2&3\end{bmatrix}=A$。

## 板块 6：numpy 验证断言代码
```python
import numpy as np
A = np.array([[4.,2],[2,3]])
L = np.linalg.cholesky(A)
assert np.allclose(L @ L.T, A)
# 追赶法解同一三对角方程组 Ax = d
a = np.array([0.,2]); b = np.array([4.,3]); c = np.array([2.,0]); d = np.array([6.,8])
n = 2
u = np.zeros(n); l = np.zeros(n); u[0] = b[0]
for i in range(1,n):
    l[i] = a[i]/u[i-1]; u[i] = b[i] - l[i]*c[i-1]
y = np.zeros(n); y[0] = d[0]
for i in range(1,n): y[i] = d[i] - l[i]*y[i-1]
x = np.zeros(n); x[-1] = y[-1]/u[-1]
for i in range(n-2,-1,-1): x[i] = (y[i] - c[i]*x[i+1])/u[i]
assert np.allclose(A @ x, d)
print("✅ Cholesky 与追赶法断言成立: L=", L.tolist(), " x=", x)
```
