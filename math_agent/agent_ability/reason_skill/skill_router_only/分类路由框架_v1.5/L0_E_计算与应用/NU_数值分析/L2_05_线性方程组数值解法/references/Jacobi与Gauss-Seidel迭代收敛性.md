# Jacobi与Gauss-Seidel迭代收敛性

## 板块 1：核心定理与公式闭式
1. **分裂形式**：$A = D - L - U$（$D$ 对角、$-L$ 严格下三角、$-U$ 严格上三角），则
   - **Jacobi**：$x^{(k+1)} = D^{-1}(L+U)x^{(k)} + D^{-1}b$，迭代矩阵 $B_J = D^{-1}(L+U) = I - D^{-1}A$；
   - **Gauss-Seidel**：$x^{(k+1)} = (D-L)^{-1}Ux^{(k)} + (D-L)^{-1}b$，迭代矩阵 $B_{GS} = (D-L)^{-1}U$。
2. **收敛充要条件**：迭代 $x^{(k+1)}=Bx^{(k)}+g$ 对任意初值收敛 $\iff$ 谱半径
   $$\rho(B) = \max_i|\lambda_i(B)| < 1$$
3. **充分条件**：$\|B\|<1$（某矩阵范数）则收敛；严格对角占优（$|a_{ii}|>\sum_{j\ne i}|a_{ij}|$）时 Jacobi 与 GS 都收敛。
4. **GS 与 Jacobi 关系**：对对称正定矩阵，GS 收敛 $\iff A$ 正定；对严格对角占优或不可约弱对角占优矩阵，GS 收敛且一般快于 Jacobi。

## 板块 2：判定条件与触发特征
- 题面给矩阵要求判断 Jacobi/GS 迭代是否收敛；
- 要求写出迭代格式或迭代矩阵；
- 计算谱半径并与 1 比较。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写出迭代矩阵**：Jacobi $B_J = D^{-1}(L+U)$，GS $B_{GS}=(D-L)^{-1}U$；
2. **收敛充要**：误差 $e^{(k+1)}=Be^{(k)}=B^{k+1}e^{(0)}$，收敛 $\iff B^k\to0 \iff \rho(B)<1$（Jordan 标准型论证）；
3. **对角占优**：$|a_{ii}|>\sum_{j\ne i}|a_{ij}|$ 时 $\|B_J\|_\infty = \max_i\sum_{j\ne i}|a_{ij}/a_{ii}|<1$，故 Jacobi 收敛；GS 类似；
4. **比较**：正定三对角等情形可证 $\rho(B_{GS})=\rho(B_J)^2$（如红黑排序）。

## 板块 4：反例与边界陷阱
- **$\|B\|<1$ 是充分非必要**：存在 $\|B\|_\infty>1$ 但 $\rho(B)<1$ 仍收敛的矩阵，判定必须用谱半径；
- **对角元为零**：$a_{ii}=0$ 时 $D^{-1}$ 不存在，Jacobi 无法定义，需先重排；
- **GS 不一定比 Jacobi 快**：一般 GS 快，但存在 Jacobi 收敛而 GS 发散（或反之）的矩阵。

## 板块 5：经典竞赛范例
**题目**：判断方程组 $\begin{cases}4x_1+x_2=6\\x_1+4x_2+x_3=12\\x_2+4x_3=6\end{cases}$ 的 Jacobi 与 GS 迭代是否收敛。
**解析**：
1. $A=\begin{bmatrix}4&1&0\\1&4&1\\0&1&4\end{bmatrix}$ 严格对角占优（$4>1, 4>2, 4>1$）；
2. $B_J = D^{-1}(L+U) = \begin{bmatrix}0&-1/4&0\\-1/4&0&-1/4\\0&-1/4&0\end{bmatrix}$，$\|B_J\|_\infty=0.5<1$；
3. $B_J = -\frac14\begin{bmatrix}0&1&0\\1&0&1\\0&1&0\end{bmatrix}$，中间矩阵特征值为 $0,\pm\sqrt2$，故 $\rho(B_J)=\frac{\sqrt2}{4}\approx0.354<1$；
4. 严格对角占优保证 Jacobi 与 GS 都收敛。

## 板块 6：numpy 验证断言代码
```python
import numpy as np
A = np.array([[4.,1,0],[1,4,1],[0,1,4]])
D = np.diag(np.diag(A))
LpU = D - A
BJ = np.linalg.inv(D) @ LpU
rho = max(abs(np.linalg.eigvals(BJ)))
assert rho < 1
# 迭代求解验证
b = np.array([6.,12,6]); x = np.zeros(3)
for _ in range(200):
    x_new = np.linalg.inv(D) @ (LpU @ x + b)
    if np.linalg.norm(x_new-x, np.inf) < 1e-12: break
    x = x_new
assert np.allclose(A @ x, b, atol=1e-10)
print("✅ Jacobi 收敛性断言成立: rho(BJ)=%.6f, x=%s" % (rho, x))
```
