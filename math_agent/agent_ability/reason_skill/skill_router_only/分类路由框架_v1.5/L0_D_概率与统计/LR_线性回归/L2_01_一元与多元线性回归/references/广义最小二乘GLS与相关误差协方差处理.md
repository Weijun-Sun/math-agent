# 广义最小二乘GLS与相关误差协方差处理

## 板块 1：核心定理与公式闭式
1. **GLS 模型**：$Y = X\beta + \varepsilon$，其中 $E[\varepsilon] = 0$，$\mathrm{Cov}(\varepsilon) = \sigma^2 \Omega$，$\Omega$ 为已知正定矩阵。
2. **GLS 估计量（协方差加权最小二乘）**：
   $$\hat{\beta}_{\text{GLS}} = (X^T \Omega^{-1} X)^{-1} X^T \Omega^{-1} Y, \qquad \mathrm{Cov}(\hat{\beta}_{\text{GLS}}) = \sigma^2 (X^T \Omega^{-1} X)^{-1}$$
3. **白化变换（Whiten）**：取可逆矩阵 $P$ 满足 $P^T P = \Omega^{-1}$（如 $P = \Omega^{-1/2}$），左乘模型 $\tilde{Y} = P Y$，$\tilde{X} = P X$，$\tilde{\varepsilon} = P \varepsilon$，则
   $$\mathrm{Cov}(\tilde{\varepsilon}) = P(\sigma^2\Omega)P^T = \sigma^2 P \Omega P^T = \sigma^2 I$$
   于是白化后的模型满足经典 Gauss-Markov 假定，OLS 即 BLUE。
4. **GLS 是 BLUE（Gauss-Markov 推广）**：在 $\mathrm{Cov}(\varepsilon)=\sigma^2\Omega$ 下，对任意线性无偏估计 $\tilde{\beta} = D Y$（$DX = I$），令 $C = D - A$，其中 $A = (X^T\Omega^{-1}X)^{-1}X^T\Omega^{-1}$，则 $CX = 0$，且
   $$\mathrm{Cov}(\tilde{\beta}) = \sigma^2 D \Omega D^T = \sigma^2 A\Omega A^T + \sigma^2 C\Omega C^T \ge \mathrm{Cov}(\hat{\beta}_{\text{GLS}})$$
   交叉项 $A\Omega C^T = (X^T\Omega^{-1}X)^{-1}X^T C^T = 0$（因 $CX = 0$）。

## 板块 2：判定条件与触发特征
- 题面给出误差协方差 $\sigma^2\Omega$（$\Omega$ 已知正定、相关误差），求 BLUE；
- 出现 "$X^T\Sigma^{-1}$"、"GLS"、"correlated errors"、"generalized least squares" 等关键词；
- 高斯回归中求含 $\Sigma^{-1}$ 的统计量（加权估计、充分统计量）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **白化**：选 $P$ 使 $P^T P = \Omega^{-1}$，令 $\tilde{Y} = P Y$，$\tilde{X} = P X$，验证 $\mathrm{Cov}(P\varepsilon) = \sigma^2 I$；
2. **对白化模型做 OLS**：$\hat{\beta} = (\tilde{X}^T \tilde{X})^{-1}\tilde{X}^T \tilde{Y}$，代回原变量：
   $$\hat{\beta} = (X^T P^T P X)^{-1} X^T P^T P Y = (X^T\Omega^{-1}X)^{-1}X^T\Omega^{-1}Y;$$
3. **协方差**：$\mathrm{Cov}(\hat{\beta}_{\text{GLS}}) = (X^T\Omega^{-1}X)^{-1}X^T\Omega^{-1}(\sigma^2\Omega)\Omega^{-1}X(X^T\Omega^{-1}X)^{-1} = \sigma^2 (X^T\Omega^{-1}X)^{-1}$；
4. **BLUE 证明**：任意无偏 $D Y$ 满足 $DX = I$，令 $C = D - A$ 得 $CX = 0$，展开协方差并消交叉项，得到 $\mathrm{Cov}(D Y) = \mathrm{Cov}(\hat{\beta}_{\text{GLS}}) + \sigma^2 C\Omega C^T \ge \mathrm{Cov}(\hat{\beta}_{\text{GLS}})$（因 $\Omega$ 正定、$C\Omega C^T$ 半正定）；
5. **退化检查**：当 $\Omega = I$ 时 GLS 退化为 OLS。

## 板块 4：反例与边界陷阱
- **反例（Ω≠I 时误用 OLS）**：若 $Y = X\beta + \varepsilon$，$\mathrm{Cov}(\varepsilon) = \sigma^2\Omega$ 且 $\Omega \neq I$，直接套 OLS 得到 $\hat{\beta}_{\text{OLS}} = (X^TX)^{-1}X^TY$ 虽仍无偏但不是 BLUE，方差大于 GLS。相关误差时最优估计必须是 $\Omega^{-1}$ 加权；
- **陷阱**：白化方向写反——$P^T P = \Omega^{-1}$ 与 $P\Omega P^T = I$ 互为表里，构造 $P$ 时勿把 $\Omega$ 与 $\Omega^{-1}$ 对调；
- **陷阱**：化简协方差阵时丢掉 $\sigma^2$ 因子；$\mathrm{Cov}(\hat{\beta}_{\text{GLS}}) = \sigma^2 (X^T\Omega^{-1}X)^{-1}$ 中 $\sigma^2$ 不能省。

## 板块 5：经典竞赛范例
**题目**：模型 $Y = X\beta + \varepsilon$，$\mathrm{Cov}(\varepsilon) = \sigma^2 \Omega$，其中 $X = \begin{pmatrix}1 & 1\\ 1 & 2\\ 1 & 3\end{pmatrix}$，$\Omega = \mathrm{diag}(1, 2, 3)$，$Y = (2, 3, 5)^T$。求 GLS 估计。
**破局证明**：
1. $\Omega^{-1} = \mathrm{diag}(1, \tfrac12, \tfrac13)$；$X^T\Omega^{-1} = \begin{pmatrix}1 & 1 & 1\\ 1 & 2 & 3\end{pmatrix}\begin{pmatrix}1&0&0\\ 0&\tfrac12&0\\ 0&0&\tfrac13\end{pmatrix} = \begin{pmatrix}1 & \tfrac12 & \tfrac13\\ 1 & 1 & 1\end{pmatrix}$；
2. $X^T\Omega^{-1}X = \begin{pmatrix}1 & \tfrac12 & \tfrac13\\ 1 & 1 & 1\end{pmatrix}\begin{pmatrix}1 & 1\\ 1 & 2\\ 1 & 3\end{pmatrix} = \begin{pmatrix}\tfrac{11}{6} & 3\\ 3 & 6\end{pmatrix}$，$\det = \tfrac{11}{6}\cdot 6 - 3^2 = 11 - 9 = 2$；
3. 逆矩阵 $(X^T\Omega^{-1}X)^{-1} = \tfrac{1}{2}\begin{pmatrix}6 & -3\\ -3 & \tfrac{11}{6}\end{pmatrix}$；
4. $X^T\Omega^{-1}Y = \begin{pmatrix}1 & \tfrac12 & \tfrac13\\ 1 & 1 & 1\end{pmatrix}(2,3,5)^T = (2 + \tfrac32 + \tfrac53,\; 2+3+5)^T = (\tfrac{31}{6},\; 10)^T$；
5. $\hat{\beta}_{\text{GLS}} = \tfrac12\begin{pmatrix}6 & -3\\ -3 & \tfrac{11}{6}\end{pmatrix}\begin{pmatrix}\tfrac{31}{6}\\ 10\end{pmatrix} = \begin{pmatrix}\tfrac12 \cdot (31 - 30)\\[2pt] \tfrac12 \cdot (-\tfrac{31}{2} + \tfrac{55}{3})\end{pmatrix} = \begin{pmatrix}\tfrac12\\[2pt] \tfrac{17}{12}\end{pmatrix}$；
6. 对比 OLS：$b_0 = \tfrac13,\ b_1 = \tfrac32$，可见 **GLS 与 OLS 不同**——$\Omega \neq I$ 时 OLS 不是 BLUE，GLS 用 $\Omega^{-1}$ 加权给低方差观测（$\sigma^2$ 小的观测）更大权重。

**题目（BLUE 证明骨架）**：证明上述 GLS 估计是所有线性无偏估计中方差最小的。
**破局证明**：
1. 任意线性无偏估计 $D Y$ 满足 $DX = I$；记 $A = (X^T\Omega^{-1}X)^{-1}X^T\Omega^{-1}$ 为 GLS 系数阵；
2. 令 $C = D - A$，则 $CX = DX - AX = I - I = 0$；
3. $\mathrm{Cov}(D Y) = \sigma^2 D\Omega D^T = \sigma^2 (A + C)\Omega(A + C)^T = \sigma^2(A\Omega A^T + A\Omega C^T + C\Omega A^T + C\Omega C^T)$；
4. 交叉项 $A\Omega C^T = (X^T\Omega^{-1}X)^{-1}X^T\Omega^{-1}\Omega C^T = (X^T\Omega^{-1}X)^{-1}X^T C^T = 0$（因 $CX = 0 \Rightarrow X^T C^T = 0$），另一交叉项同理；
5. 故 $\mathrm{Cov}(D Y) = \sigma^2 A\Omega A^T + \sigma^2 C\Omega C^T \ge \sigma^2 (X^T\Omega^{-1}X)^{-1}$，GLS 为 BLUE。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
X = sp.Matrix([[1, 1], [1, 2], [1, 3]])
Y = sp.Matrix([2, 3, 5])
Omega = sp.diag(1, 2, 3)
A = (X.T * Omega.inv() * X).inv() * X.T * Omega.inv()
beta_gls = A * Y
assert beta_gls == sp.Matrix([sp.Rational(1, 2), sp.Rational(17, 12)])  # GLS 估计
beta_ols = (X.T * X).inv() * X.T * Y
assert beta_ols == sp.Matrix([sp.Rational(1, 3), sp.Rational(3, 2)])     # OLS 对照
assert beta_gls != beta_ols                                             # Ω≠I 时 GLS ≠ OLS
# 白化检验: P = Omega^{-1/2}, Cov(P eps) = sigma^2 I
P = Omega.inv() ** sp.Rational(1, 2)
assert sp.simplify(P * Omega * P.T) == sp.eye(3)   # P Ω P' = I
# BLUE 结构: 任意无偏估计 D (DX=I) 的方差差为半正定 C Ω C'
C = sp.Matrix([[1, -2, 1], [0, 0, 0]])        # 满足 C X = 0 的非平凡矩阵
assert sp.simplify(C * X) == sp.zeros(2, 2)
D = A + C
assert sp.simplify(D * X) == sp.eye(2)         # D X = I, 无偏估计
assert sp.simplify(C * Omega * C.T) == sp.diag(12, 0)          # CΩC' 半正定
assert sp.diag(12, 0).is_positive_semidefinite is True
print("✅ GLS 估计与白化变换断言成立: beta_GLS =", beta_gls.T)
```
