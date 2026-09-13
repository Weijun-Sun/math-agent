# 普通最小二乘法OLS与Gauss-Markov定理

## 板块 1：核心定理与公式闭式
1. **多元线性回归正规方程与 OLS 估计**：
   考虑模型 $Y = X \beta + \epsilon$，其中 $E[\epsilon] = 0, \text{Var}(\epsilon) = \sigma^2 I_n$。
   最小化残差平方和 $S(\beta) = \|Y - X\beta\|^2$ 得**正规方程**：
   $$X^T X \hat{\beta} = X^T Y \implies \hat{\beta}_{\text{OLS}} = (X^T X)^{-1} X^T Y$$
2. **Gauss-Markov 定理**：
   在同方差与无自相关假定下，$\hat{\beta}_{\text{OLS}}$ 是参数 $\beta$ 的**最佳线性无偏估计 (BLUE)**，即对任意其他线性无偏估计 $\tilde{\beta} = C Y$，均有：
   $$\text{Cov}(\tilde{\beta}) - \text{Cov}(\hat{\beta}) \ge 0 \quad (\text{半正定矩阵关系})$$
3. **帽子矩阵 (Hat Matrix) 与几何投影**：
   预测值 $\hat{Y} = X \hat{\beta} = X (X^T X)^{-1} X^T Y = H Y$。
   - $H$ 为对称幂等矩阵（$H^T = H = H^2$），$\text{tr}(H) = \text{rank}(X) = p + 1$；
   - 残差向量 $e = Y - \hat{Y} = (I - H) Y$，与预测值严格正交：$X^T e = 0, \hat{Y}^T e = 0$；
   - 误差方差无偏估计：$s^2 = \frac{\|e\|^2}{n - p - 1} = \frac{e^T e}{n - p - 1}$。

## 板块 2：判定条件与触发特征
- 题面给出正规设计矩阵 $X$ 与响应向量 $Y$，求最小二乘估计与置信区间；
- 证明残差平方和分解公式 $\text{SST} = \text{SSR} + \text{SSE}$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **对残差平方和展开**：$S(\beta) = Y^T Y - 2 \beta^T X^T Y + \beta^T X^T X \beta$；
2. **对向量 $\beta$ 求导**：$\frac{\partial S}{\partial \beta} = -2 X^T Y + 2 X^T X \beta = 0$；
3. **求逆得到 OLS 闭式解**；
4. **计算协方差矩阵**：$\text{Var}(\hat{\beta}) = (X^T X)^{-1} X^T (\sigma^2 I) X (X^T X)^{-1} = \sigma^2 (X^T X)^{-1}$。

## 板块 4：反例与边界陷阱
- **多重共线性陷阱**：若设计矩阵列线性相关（$\text{rank}(X) < p+1$），$X^T X$ 不可逆，此时正规方程有无穷多解，需用岭回归 (Ridge Regression) $\hat{\beta} = (X^T X + \lambda I)^{-1} X^T Y$ 或广义逆解决。

## 板块 5：经典竞赛范例
**题目**：证明平方和分解恒等式 $\sum (y_i - \bar{y})^2 = \sum (\hat{y}_i - \bar{y})^2 + \sum (y_i - \hat{y}_i)^2$（即 $\text{SST} = \text{SSR} + \text{SSE}$）。
**解析**：
1. $y_i - \bar{y} = (\hat{y}_i - \bar{y}) + (y_i - \hat{y}_i)$；
2. 两边平方求和：$\sum (y_i - \bar{y})^2 = \sum (\hat{y}_i - \bar{y})^2 + \sum (y_i - \hat{y}_i)^2 + 2 \sum (\hat{y}_i - \bar{y}) e_i$；
3. 交叉项 $\sum (\hat{y}_i - \bar{y}) e_i = \hat{Y}^T e - \bar{y} \sum e_i$。由正规方程第一行 $1^T e = 0 \implies \sum e_i = 0$，且 $\hat{Y}^T e = (X\hat{\beta})^T e = \hat{\beta}^T (X^T e) = 0$；
4. 交叉项恒等于 0，故 $\text{SST} = \text{SSR} + \text{SSE}$ 严格成立。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
X = sp.Matrix([[1, 1], [1, 2], [1, 3]])
Y = sp.Matrix([2, 3, 5])
beta_hat = (X.T * X).inv() * X.T * Y
H = X * (X.T * X).inv() * X.T
e = (sp.eye(3) - H) * Y
assert X.T * e == sp.zeros(2, 1) # 残差与设计矩阵正交
print("✅ OLS 估计与残差正交性断言成立: beta =", beta_hat.T)
```
