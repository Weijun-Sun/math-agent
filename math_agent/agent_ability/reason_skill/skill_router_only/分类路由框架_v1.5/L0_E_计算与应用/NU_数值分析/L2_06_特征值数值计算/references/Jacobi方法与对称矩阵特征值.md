# Jacobi方法与对称矩阵特征值

## 板块 1：核心定理与公式闭式
1. **Givens 旋转**：正交旋转矩阵 $J(p,q,\theta)$ 在 $(p,q)$ 平面旋转 $\theta$，其余对角为 1，用于消去对称矩阵 $A$ 的非对角元 $a_{pq}$。
2. **Jacobi 方法**：选 $|a_{pq}|=\max_{i<j}|a_{ij}|$，取 $\theta$ 使 $\tan 2\theta = \frac{2a_{pq}}{a_{pp}-a_{qq}}$，则 $A'=J^TAJ$ 使 $a'_{pq}=0$。逐次消去非对角元，$A^{(k)}$ 收敛到对角阵 $\Lambda=\text{diag}(\lambda_1,\dots,\lambda_n)$。
3. **旋转角公式**：令 $\tau = \frac{a_{qq}-a_{pp}}{2a_{pq}}$，$t = \frac{\operatorname{sign}(\tau)}{|\tau|+\sqrt{1+\tau^2}}$，则 $c=\cos\theta=\frac{1}{\sqrt{1+t^2}}$，$s=\sin\theta=ct$。
4. **非对角元平方和递减**：每次旋转后 $\operatorname{off}(A')^2 = \operatorname{off}(A)^2 - 2a_{pq}^2$（$\operatorname{off}^2=\sum_{i<j}a_{ij}^2$），保证收敛。

## 板块 2：判定条件与触发特征
- 题面给实对称矩阵要求用 Jacobi 方法求全部特征值；
- 要求推导旋转角或验证一次旋转消去 $a_{pq}$；
- 说明 Jacobi 方法为何收敛到对角阵。

## 板块 3：标准推导/证明骨架 (CoT)
1. **一次旋转**：$A'=J^TAJ$ 只影响 $p,q$ 行列，直接计算
   $$a'_{pq} = a_{pq}(\cos^2\theta-\sin^2\theta) + (a_{pp}-a_{qq})\sin\theta\cos\theta = 0$$
   得 $\tan2\theta = \frac{2a_{pq}}{a_{pp}-a_{qq}}$；
2. **验证递减**：$p,q$ 行列平方和不变且 $a'_{pq}=0$，故 $\operatorname{off}(A')^2 = \operatorname{off}(A)^2 - 2a_{pq}^2$；
3. **收敛**：非对角元平方和单调递减有下界 0，故 $\operatorname{off}(A^{(k)})\to0$，$A^{(k)}\to\Lambda$；
4. **特征值不变**：正交相似不改变特征值。

## 板块 4：反例与边界陷阱
- **仅适用于实对称矩阵**：Jacobi 方法依赖对称性保证旋转后结构保持，非对称矩阵只能上三角化；
- **$\tau$ 很大时的溢出/抵消**：用稳定公式 $t=\operatorname{sign}(\tau)/(|\tau|+\sqrt{1+\tau^2})$ 避免 $a_{pq}$ 很小时的数值问题；
- **收敛慢**：特征值密集时收敛慢，且每步搜索最大非对角元代价 $O(n^2)$。

## 板块 5：经典竞赛范例
**题目**：用一次 Jacobi 旋转对角化 $A=\begin{bmatrix}1&1\\1&1\end{bmatrix}$。
**解析**：
1. $a_{pp}=a_{qq}=1$，$a_{pq}=1$，$\tau=0$，$\tan2\theta=\infty\implies2\theta=\pi/2$，$\theta=\pi/4$；
2. $c=s=1/\sqrt2$，旋转矩阵 $J=\frac{1}{\sqrt2}\begin{bmatrix}1&1\\-1&1\end{bmatrix}$；
3. $J^TAJ=\begin{bmatrix}2&0\\0&0\end{bmatrix}$，特征值 $\lambda_1=2,\lambda_2=0$。

## 板块 6：numpy 验证断言代码
```python
import numpy as np
A = np.array([[1.,1],[1,1]])
theta = np.pi/4
c, s = np.cos(theta), np.sin(theta)
J = np.array([[c,s],[-s,c]])
D = J.T @ A @ J
assert np.allclose(D, [[2,0],[0,0]], atol=1e-12)
assert np.allclose(np.sort(np.linalg.eigvalsh(A)), [0,2])
print("✅ Jacobi 旋转断言成立: D =", D.tolist())
```
