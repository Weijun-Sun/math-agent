# QR分解与最小二乘

## 板块 1：核心定理与公式闭式
1. **QR 分解求解最小二乘**：设 $A=QR$（$Q$ 正交，$R$ 上三角），则
   $$\|Ax-b\|_2 = \|Q^T(Ax-b)\|_2 = \left\|\begin{bmatrix}R\\0\end{bmatrix}x - \begin{bmatrix}Q_1^Tb\\Q_2^Tb\end{bmatrix}\right\|_2$$
   故最小二乘解为
   $$x^* = R^{-1}Q_1^Tb$$
   残差 $\|r\|_2 = \|Q_2^Tb\|_2$。
2. **优点**：不需显式形成 $A^TA$，条件数 $\kappa_2(R)=\kappa_2(A)$，远优于正规方程的 $\kappa_2(A)^2$。
3. **实现**：用 Householder 或 Givens 正交变换将 $A$ 化为 $\begin{bmatrix}R\\0\end{bmatrix}$，同时作用于 $b$。
4. **MGS 与改进 Gram-Schmidt**：对 $A$ 的列正交化得 $Q,R$，改进 Gram-Schmidt（MGS）数值稳定性优于经典 GS。

## 板块 2：判定条件与触发特征
- 题面要求用 QR 分解求最小二乘解；
- 要求比较 QR 法与正规方程法的数值稳定性；
- 给病态矩阵要求选稳定算法。

## 板块 3：标准推导/证明骨架 (CoT)
1. **正交不变性**：$Q$ 正交保持 2-范数，$\|Ax-b\|=\|Q^T(Ax-b)\|$；
2. **分块**：$Q=[Q_1\ Q_2]$，$Q^TA=\begin{bmatrix}R\\0\end{bmatrix}$，$Q^Tb=\begin{bmatrix}Q_1^Tb\\Q_2^Tb\end{bmatrix}$；
3. **极小化**：残差平方和 $=\|Rx-Q_1^Tb\|_2^2+\|Q_2^Tb\|_2^2$，第二项与 $x$ 无关，第一项取 0（$R$ 可逆），得 $x^*=R^{-1}Q_1^Tb$；
4. **残差**：$\|r\|_2=\|Q_2^Tb\|_2$。

## 板块 4：反例与边界陷阱
- **$A$ 列不满秩**：$R$ 奇异，需用列主元 QR（带置换 $P$）确定秩并求基本解；
- **Householder 优于 Gram-Schmidt**：经典 Gram-Schmidt 数值上可能丢失正交性，应使用 MGS 或 Householder；
- **忽略 $Q_2$**：残差必须用 $Q_2^Tb$ 计算。

## 板块 5：经典竞赛范例
**题目**：用 QR 分解求 $Ax=b$（$A=(1,1,1)^T$，$b=(1,2,3)^T$）的最小二乘解。
**解析**：
1. $A=QR$，取 $Q_1=(1,1,1)^T/\sqrt3$，$R=\sqrt3$；
2. $Q_1^Tb=\frac{1+2+3}{\sqrt3}=\frac{6}{\sqrt3}=2\sqrt3$；
3. $x^*=R^{-1}Q_1^Tb=\frac{2\sqrt3}{\sqrt3}=2$；
4. 与正规方程结果一致。

## 板块 6：numpy 验证断言代码
```python
import numpy as np
A = np.array([[1.],[1],[1]])
b = np.array([1.,2,3])
Q, R = np.linalg.qr(A)
x = np.linalg.solve(R, Q.T @ b)
assert abs(x[0] - 2.0) < 1e-12
r = b - A @ x
assert abs(np.linalg.norm(r) - np.sqrt(2)) < 1e-12
print("✅ QR 最小二乘断言成立: x = %.1f, ||r||=%.6f" % (x[0], np.linalg.norm(r)))
```
