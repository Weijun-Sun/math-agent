# 偏F检验与MallowsCp及惩罚回归变量选择

## 板块 1：核心定理与公式闭式
1. **偏 F 检验（嵌套模型）**：设简化模型 (reduced) ⊂ 完整模型 (full)，被删变量数为 $q = p_{full} - p_{reduced}$，则
   $$F = \frac{(SSE_R - SSE_F)/q}{SSE_F/df_F} \sim F_{q,\; df_F}, \qquad df_F = n - p_{full}, \quad df_R = n - p_{reduced}$$
   拒绝 $H_0$（被删系数全为零）说明该组变量应保留。
2. **Mallows $C_p$**（$\hat\sigma^2$ 用全模型估计）：
   $$C_p = \frac{SSE_p}{\hat\sigma^2} - (n - 2p)$$
   全模型恒有 $C_F = p$；当简化模型正确（$\beta_2^* = 0$）时 $E[C_R] = p_1$（$p_1$ 为简化模型参数数）。选择 $C_p \approx p$ 且最小的模型。
3. **岭回归 (Ridge)**：$\min_\beta \|Y - X\beta\|^2 + \lambda\|\beta\|^2$，闭式解（$\lambda > 0$ 时 $X^TX + \lambda I$ 正定可逆）
   $$\hat\beta_\lambda = (X^TX + \lambda I)^{-1} X^T Y, \qquad E[\hat\beta_\lambda] = (X^TX+\lambda I)^{-1}X^TX\beta \neq \beta \ (\text{有偏}),$$
   $$\mathrm{Cov}(\hat\beta_\lambda) = \sigma^2 (X^TX+\lambda I)^{-1}X^TX(X^TX+\lambda I)^{-1}$$
   SVD 收缩：$X = U\Sigma V^T$，$\hat\beta_\lambda = \sum_j \frac{\sigma_j}{\sigma_j^2 + \lambda}(u_j^T y) v_j$，对 OLS 分量乘因子 $\sigma_j^2/(\sigma_j^2+\lambda) < 1$。
4. **Lasso 次梯度 KKT**：$\min_\beta \tfrac12\|Y - X\beta\|^2 + \lambda\|\beta\|_1$，最优解满足 $0 \in \partial f(\hat\beta)$：
   - $\hat\beta_j \ne 0$：$X_j^T(Y - X\hat\beta) = \lambda\,\mathrm{sgn}(\hat\beta_j)$；
   - $\hat\beta_j = 0$：$|X_j^T(Y - X\hat\beta)| \le \lambda$（**注意是 $\le$ 不是 $=$**，因 $\partial|0| = [-1,1]$）。
   凸性使 KKT 条件既必要也充分。

## 板块 2：判定条件与触发特征
- 题面出现"删除一组变量是否合理 / reduced vs full / extra sum of squares" → 偏 F；
- 出现"Mallows $C_p$ / 模型选择" → 比较 $C_p$ 与 $p$；
- 目标函数带 $\lambda$ 惩罚（Ridge 的 $\|\beta\|^2$ / Lasso 的 $\|\beta\|_1$）→ 罚回归；
- "整体显著、单 t 不显著"的删除决策 → 先偏 F 联合检验，勿凭单 t 直接删。

## 板块 3：标准推导/证明骨架 (CoT)
1. **偏 F**：确认嵌套关系（reduced ⊂ full）→ 数 $q = p_{full} - p_{reduced}$、$df_F = n - p_{full}$ → 算 $F = \frac{(SSE_R-SSE_F)/q}{SSE_F/df_F}$ → 与 $F_{q,df_F}$ 临界值比较；
2. **$C_p$**：全模型估 $\hat\sigma^2$ → 各模型算 $C_p = SSE_p/\hat\sigma^2 - (n-2p)$ → 选 $C_p$ 接近 $p$ 且较小者；
3. **Ridge**：展开 $L(\beta) = Y^TY - 2\beta^TX^TY + \beta^T(X^TX+\lambda I)\beta$ → 梯度 $-2X^TY + 2(X^TX+\lambda I)\beta = 0$ → 用内积证正定：$v^T(X^TX+\lambda I)v = \|Xv\|^2 + \lambda\|v\|^2 > 0$ → 闭式解；
4. **Lasso**：写 $\partial(\tfrac12\|\cdot\|^2) = -X^T(Y - X\beta)$、$\partial\|\beta\|_1 = \prod_j \partial|\beta_j|$ → 由 $0 \in \partial f(\hat\beta)$ 得 $X^T(Y-X\hat\beta) = \lambda s$，$s_j \in \partial|\hat\beta_j|$ → 分三情形：非零取 sgn、零取 $\le\lambda$、凸性给充要；
5. **性质题（Ridge 问性质必答三件套）**：期望（有偏 $A\beta$，$A = (X^TX+\lambda I)^{-1}X^TX$）、协方差 $\sigma^2 A X^TX A^T$、MSE $= \|E[\hat\beta_\lambda]-\beta\|^2 + \mathrm{tr Cov}$——$\lambda$ 增大方差降、偏差升，存在 $\lambda>0$ 使 MSE 更小。

## 板块 4：反例与边界陷阱
- **反例（Lasso 零分量）**：把 $\hat\beta_j = 0$ 的条件写成 $X_j^T(Y - X\hat\beta) = \lambda$（等号）是错的。正确是 $|X_j^T(Y - X\hat\beta)| \le \lambda$，因为 $\partial|0| = [-1,1]$ 是区间而非单点；等号只在取到边界时成立；
- **陷阱（偏 F 自由度）**：$q = p_{full} - p_{reduced}$ 必须为正，分子自由度 $q$、分母自由度 $df_F = n - p_{full}$；平行线/交互项检验中交互项个数是 $k-1$ 而非 $k$；
- **陷阱（$C_p$ 的 $\hat\sigma^2$ 来源）**：必须用全模型估计 $\sigma^2$；全模型 $C_p = p$ 恒成立，简化模型正确时 $E[C_R] = p_1$；
- **陷阱（Ridge 正定论证）**：证明 $X^TX+\lambda I$ 可逆必须用内积 $v^T(\cdot)v = \|Xv\|^2 + \lambda\|v\|^2 > 0$（依赖 $\lambda > 0$），不能只写"行列式大于零"；
- **陷阱（Ridge 有偏性）**：$E[\hat\beta_\lambda] = A\beta \neq \beta$ 当 $\lambda > 0$（压缩向 0），写答案时不要把它误写成无偏。

## 板块 5：经典竞赛范例
**题目（偏 F）**：完整模型 $p_{full} = 5$，$n = 200$，$SSE_F = 1000$；删除 3 个变量后 $SSE_R = 1120$。检验这 3 个变量是否应删除。
**破局证明**：
1. $q = 3$，$df_F = 200 - 5 = 195$；$SSE_R - SSE_F = 120$；
2. $F = \frac{120/3}{1000/195} = \frac{40}{5.128} = 7.80 \sim F_{3,195}$；
3. 查表 $F_{0.01}(3,195) \approx 3.88$，$7.80 > 3.88$ → 拒绝 $H_0$，这 3 个变量应保留。

**题目（$C_p$ 期望）**：真实模型 $\beta_2^* = 0$，全模型含 $p$ 个参数、简化模型含 $p_1 < p$ 个。证明平均意义下 $C_p$ 偏好简化模型。
**破局证明**：
1. 全模型：$C_F = SSE_F/\hat\sigma^2 - (n-2p) = (n-p) - (n-2p) = p$（因 $SSE_F/\hat\sigma^2 = n-p$ 恒等）；
2. 简化模型（正确模型）：$E[SSE_R] = \sigma^2(n-p_1)$，故 $E[C_R] = (n-p_1) - (n-2p_1) = p_1$；
3. 因 $p_1 < p$：$E[C_R] = p_1 < p = C_F$ → 平均意义偏好简化模型。

**题目（Ridge 闭式）**：$X^TX = \begin{pmatrix}3 & 0\\ 0 & 3\end{pmatrix}$，$X^Ty = (6, 9)^T$，$\lambda = 1$。求 $\hat\beta_\lambda$ 并与 OLS 比较。
**破局证明**：
1. $X^TX + \lambda I = \begin{pmatrix}4 & 0\\ 0 & 4\end{pmatrix}$，逆 $\frac14 I$；
2. $\hat\beta_\lambda = \frac14 (6,9)^T = (1.5,\; 2.25)^T$；
3. OLS：$\hat\beta = \frac13(6,9)^T = (2,\; 3)^T$；Ridge 收缩比为 $3/(3+1) = 0.75$，$(1.5, 2.25) = 0.75 \times (2,3)$，一致。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# Ridge 闭式解与收缩比 (正交设计)
XpX = sp.diag(3, 3); Xty = sp.Matrix([6, 9]); lam = 1
beta_ridge = (XpX + lam * sp.eye(2)).inv() * Xty
assert beta_ridge == sp.Matrix([sp.Rational(3, 2), sp.Rational(9, 4)])
beta_ols = XpX.inv() * Xty
shrink = sp.Rational(3, 4)
assert sp.simplify(beta_ridge - shrink * beta_ols).norm() == 0   # 收缩比 d/(d+λ)
# Lasso 零分量条件: |X_j'(Y - Xβ)| ≤ λ, 非零分量 = λ·sgn
X = sp.Matrix([[1, 1], [1, 2], [1, 3]]); Y = sp.Matrix([2, 3, 5]); lam2 = 2
beta_l = sp.Matrix([0, sp.Rational(3, 2)])   # 真解: beta1=0, beta2=3/2
r = Y - X * beta_l
c1 = float(X[:, 0].T * r)                     # X1'(Y - Xβ)
assert abs(c1) <= lam2                        # beta1=0 分量满足 ≤λ
assert float(X[:, 1].T * r) == lam2           # beta2≠0 分量满足 =λ·sgn
# 且 Lasso 解与 OLS 对比: OLS=(1/3, 3/2), Lasso 把 beta1 压为 0
beta_ols2 = (X.T * X).inv() * X.T * Y
assert beta_ols2 == sp.Matrix([sp.Rational(1, 3), sp.Rational(3, 2)])
# 偏 F 自由度核对
n, p_full, p_red = 200, 5, 2
q, dfF = p_full - p_red, n - p_full
assert (q, dfF) == (3, 195)
print("✅ Ridge 收缩、Lasso 零分量 ≤λ 与偏 F 自由度断言成立")
```
