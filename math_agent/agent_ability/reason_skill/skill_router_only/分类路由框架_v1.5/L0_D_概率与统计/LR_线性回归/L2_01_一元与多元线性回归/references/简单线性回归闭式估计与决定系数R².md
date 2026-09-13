# 简单线性回归闭式估计与决定系数R²

## 板块 1：核心定理与公式闭式
1. **简单线性回归模型**：$y_i = \beta_0 + \beta_1 x_i + \varepsilon_i$，$E[\varepsilon_i]=0$，$\mathrm{Var}(\varepsilon_i)=\sigma^2$，$\varepsilon_i$ 两两不相关。
2. **OLS 闭式解**（最小化 $Q=\sum_{i=1}^n (y_i-\beta_0-\beta_1 x_i)^2$）：
   $$b_1 = \frac{S_{xy}}{S_{xx}} = \frac{\sum (x_i-\bar{x})(y_i-\bar{y})}{\sum (x_i-\bar{x})^2}, \qquad b_0 = \bar{y} - b_1 \bar{x}$$
   其中 $S_{xx}=\sum x_i^2 - (\sum x_i)^2/n = \sum (x_i-\bar{x})^2$，$S_{xy}=\sum x_i y_i - (\sum x_i)(\sum y_i)/n$。
3. **正规方程性质（含截距时）**：
   - $\sum_{i=1}^n e_i = 0$（残差和为零）；
   - 拟合直线过均值点：$\hat{y}(\bar{x}) = b_0 + b_1 \bar{x} = \bar{y}$；
   - $\sum_{i=1}^n \hat{y}_i = \sum_{i=1}^n y_i$（残差与拟合值之和相等）。
4. **平方和分解与决定系数**：
   $$\underbrace{\sum (y_i-\bar{y})^2}_{SST} = \underbrace{\sum (\hat{y}_i-\bar{y})^2}_{SSR} + \underbrace{\sum (y_i-\hat{y}_i)^2}_{SSE}, \qquad R^2 = \frac{SSR}{SST} = 1 - \frac{SSE}{SST}$$
5. **误差方差无偏估计**：$s^2 = \frac{SSE}{n-2}$，$s = \sqrt{MSE}$ 为残差标准误。

## 板块 2：判定条件与触发特征
- 题面出现一元回归模型或散点数据，求 $b_0, b_1$ 的显式值或表达式；
- 证明残差和为零、拟合直线过均值点、$\sum \hat{y}_i = \sum y_i$ 等正规方程性质；
- 给出 ANOVA 表/平方和，求 $R^2$ 或解释 $R^2$ 含义；
- 出现"$S_{xx}/S_{xy}$"、"均值点 $(\bar{x}, \bar{y})$"、"决定系数"等关键词。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写目标函数并求偏导**：对 $Q$ 关于 $\beta_0, \beta_1$ 求偏导并令零，得正规方程
   $$n\beta_0 + \beta_1 \sum x_i = \sum y_i, \qquad \beta_0 \sum x_i + \beta_1 \sum x_i^2 = \sum x_i y_i;$$
2. **解方程组**：由第二式减第一式乘 $\bar{x}$，消去 $\beta_0$ 得 $b_1 = S_{xy}/S_{xx}$，回代得 $b_0 = \bar{y} - b_1\bar{x}$；
3. **证明残差性质**：第一条正规方程即 $\sum e_i = 0$；把 $y_i = \bar{y} + b_1(x_i-\bar{x}) + e_i$ 与 $\sum e_i=0$ 结合得 $\sum \hat{y}_i = \sum y_i$；
4. **平方和分解**：$y_i - \bar{y} = (\hat{y}_i - \bar{y}) + e_i$ 两边平方求和，交叉项 $2\sum(\hat{y}_i-\bar{y})e_i = 2\hat{\beta}'(X^T e - \bar{x}\sum e_i) = 0$（因 $X^T e = 0$ 且 $\sum e_i=0$）；
5. **回代计算**：代入数值求 $R^2 = SSR/SST$。

## 板块 4：反例与边界陷阱
- **反例（无截距模型）**：模型 $y_i = \beta_1 x_i + \varepsilon_i$（无截距）时，第一条正规方程消失，$\sum e_i = 0$ 与"过均值点"均不成立。题目若写"回归直线过 $(\bar{x},\bar{y})$"，必须先确认模型含截距；
- **陷阱**：$b_1$ 分子分母写反。验证：$x$ 与 $y$ 正相关时 $b_1$ 应为正，若算出负值即检查 $S_{xy}/S_{xx}$ 的次序；
- **陷阱**：$R^2 = SSR/SST$，不能写成 $SSE/SST$；$R^2 \in [0,1]$，含截距时 $0 \le R^2 \le 1$。

## 板块 5：经典竞赛范例
**题目**：给定数据 $(x_i, y_i)$：$(1,2),(2,3),(3,5)$。求最小二乘拟合直线及 $R^2$。
**破局证明**：
1. 计算：$n=3$，$\sum x_i = 6$，$\sum y_i = 10$，$\sum x_i^2 = 14$，$\sum x_i y_i = 2+6+15=23$，$\bar{x}=2$，$\bar{y}=\tfrac{10}{3}$；
2. $S_{xx} = 14 - 36/3 = 2$，$S_{xy} = 23 - 60/3 = 3$，故 $b_1 = 3/2 = 1.5$，$b_0 = \tfrac{10}{3} - 1.5 \times 2 = \tfrac{10}{3} - 3 = \tfrac{1}{3}$；
3. 拟合直线：$\hat{y} = \tfrac{1}{3} + \tfrac{3}{2}x$。预测值 $\hat{y} = (\tfrac{11}{6}, \tfrac{10}{3}, \tfrac{29}{6})$；
4. $SSE = \sum(y_i-\hat{y}_i)^2 = (2-\tfrac{11}{6})^2 + (3-\tfrac{10}{3})^2 + (5-\tfrac{29}{6})^2 = \tfrac{1}{36}+\tfrac{1}{9}+\tfrac{1}{36} = \tfrac{1}{6}$；
5. $SST = \sum(y_i-\bar{y})^2 = (2-\tfrac{10}{3})^2+(3-\tfrac{10}{3})^2+(5-\tfrac{10}{3})^2 = \tfrac{16}{9}+\tfrac{1}{9}+\tfrac{25}{9} = \tfrac{42}{9} = \tfrac{14}{3}$；$R^2 = 1 - \tfrac{SSE}{SST} = 1 - \tfrac{1/6}{14/3} = 1 - \tfrac{1}{28} = \tfrac{27}{28} \approx 0.964$。

**题目（正规方程性质）**：证明含截距简单回归中 $\sum_{i=1}^n e_i = 0$。
**破局证明**：
1. 对 $\beta_0$ 求偏导：$\frac{\partial Q}{\partial \beta_0} = -2\sum (y_i - b_0 - b_1 x_i) = -2\sum e_i = 0$；
2. 故 $\sum e_i = 0$，即拟合直线过均值点 $\bar{y} = b_0 + b_1\bar{x}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 数据 (1,2),(2,3),(3,5)
x = sp.Matrix([1, 2, 3])
y = sp.Matrix([2, 3, 5])
n = len(x)
Sxx = float(x.dot(x) - x.sum()**2 / n)
Sxy = float(x.dot(y) - x.sum() * y.sum() / n)
b1 = sp.Rational(Sxy, Sxx)          # 3/2
b0 = sp.Rational(y.sum(), n) - b1 * sp.Rational(x.sum(), n)  # 1/3
assert b1 == sp.Rational(3, 2)
assert b0 == sp.Rational(1, 3)
yhat = [b0 + b1 * xi for xi in [1, 2, 3]]
e = [float(yi - yhati) for yi, yhati in zip([2, 3, 5], yhat)]
assert abs(sum(e)) < 1e-12            # 残差和为零
SST = sum((yi - float(y.sum())/n)**2 for yi in [2, 3, 5])
SSE = sum(ei**2 for ei in e)
R2 = 1 - SSE / SST
assert abs(R2 - sp.Rational(27, 28)) < 1e-12   # R^2 = 27/28
print("✅ 简单回归闭式解、残差和为零与 R² 断言成立")
```
