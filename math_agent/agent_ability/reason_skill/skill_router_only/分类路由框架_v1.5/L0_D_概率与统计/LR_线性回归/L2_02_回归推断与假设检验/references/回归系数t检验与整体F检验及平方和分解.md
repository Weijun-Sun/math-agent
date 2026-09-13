# 回归系数t检验与整体F检验及平方和分解

## 板块 1：核心定理与公式闭式
1. **回归系数 t 检验**：对 $H_0: \beta_j = 0$，检验统计量为
   $$t = \frac{\hat\beta_j}{s\sqrt{v_{jj}}}, \qquad s^2 = \frac{SSE}{n-p},\quad v_{jj} = [(X^TX)^{-1}]_{jj}$$
   在正态性假定下 $t \sim t_{n-p}$，双侧 $|t| > t_{1-\alpha/2, n-p}$ 拒绝 $H_0$。
2. **t² 与 F 的关系（单系数）**：单系数假设 $H_0: \beta_j = 0$ 是"一般线性假设" $e_j^T\beta = 0$ 的特例，对应的 F 统计量
   $$F = \frac{(e_j^T\hat\beta)^2}{e_j^T(X^TX)^{-1}e_j} \Big/ s^2 = \frac{\hat\beta_j^2}{v_{jj}s^2} = t^2, \qquad F \sim F_{1,n-p}$$
   即单系数检验下 $t^2 = F_{1,n-p}$。
3. **整体显著性 F 检验**：$H_0: \beta_1 = \beta_2 = \cdots = \beta_{p-1} = 0$（不含截距），
   $$F = \frac{SSR/(p-1)}{SSE/(n-p)} = \frac{MSR}{MSE} \sim F_{p-1, n-p}$$
4. **平方和分解（含截距）**：
   $$\underbrace{\sum (y_i-\bar{y})^2}_{SST} = \underbrace{\sum (\hat{y}_i-\bar{y})^2}_{SSR} + \underbrace{\sum (y_i-\hat{y}_i)^2}_{SSE}, \qquad R^2 = \frac{SSR}{SST} = 1 - \frac{SSE}{SST}$$
   自由度：$df_{SST} = n-1$，$df_{SSR} = p-1$，$df_{SSE} = n-p$，且 $n-1 = (p-1)+(n-p)$。
5. **尺度不变性**：$Y^* = cY$ 时 $\hat\beta^*_j = c\hat\beta_j$，$SE(\hat\beta^*_j) = |c|\,SE(\hat\beta_j)$，故 $t^* = \mathrm{sgn}(c)\,t$，$|t|$ 与双侧 $p$ 值不变。

## 板块 2：判定条件与触发特征
- 题面出现"检验 $\beta_j$ 是否显著 / t 检验 / F 检验"；
- 证明单系数检验的 $t^2 = F$ 关系；
- 给出 ANOVA 表或要求补全平方和、自由度、均方；
- 讨论"整体回归是否显著"、$R^2$ 显著性。

## 板块 3：标准推导/证明骨架 (CoT)
1. **定检验对象**：单系数（t 或 $t^2=F$）还是整体（F）？单系数检验的 $F$ 自由度是 $(1, n-p)$；
2. **写统计量**：$t = \hat\beta_j / (s\sqrt{v_{jj}})$，其中 $v_{jj}$ 取自 $(X^TX)^{-1}$ 对角线，$s^2 = MSE = SSE/(n-p)$；
3. **证 t²=F**：单系数约束可写成 $e_j^T\beta = 0$，其 F 统计量分子是 $(\hat\beta_j)^2/(v_{jj})$，分母是 $s^2$，恰为 $t^2$；
4. **整体 F 用 ANOVA 分解**：由 $SST = SSR + SSE$，$F = MSR/MSE \sim F_{p-1,n-p}$；
5. **尺度变换**：追踪 $\hat\beta_j$ 与 $SE$ 的倍数，分子分母同倍数相消得 $t^* = \mathrm{sgn}(c)t$。

## 板块 4：反例与边界陷阱
- **反例（多重共线性）**：整体 F 显著（$p < 0.001$）但所有单个 t 都不显著——这不是"模型无用"，而是自变量高度相关的教科书信号（VIF 高），因为 t 检验度量的是"边际贡献"、被共线性稀释；
- **陷阱**：t²=F 证明中分母漏 $v_{jj}$。正确形式 $t^2 = \hat\beta_j^2/(v_{jj}s^2)$，若写成 $\hat\beta_j^2/s^2$ 则与 $F_{1,n-p}$ 不符；
- **陷阱**：自由度用错。$t \sim t_{n-p}$、整体 $F \sim F_{p-1,n-p}$，不是 $t_{n-1}$ 或 $F_{p,n-p}$；
- **陷阱**：尺度变换时 $SE$ 是 $|c|$ 倍而非 $c$ 倍（标准差非负）。

## 板块 5：经典竞赛范例
**题目（t²=F）**：在简单回归 $y_i = \beta_0 + \beta_1 x_i + \varepsilon_i$ 中，证明对 $H_0:\beta_1=0$ 的 t 检验满足 $t^2 = F$。
**破局证明**：
1. $t = \frac{\hat\beta_1}{s\sqrt{v_{11}}}$，$v_{11} = 1/S_{xx}$，$s^2 = SSE/(n-2)$；
2. 对应 F 统计量（单约束）$F = \frac{(\hat\beta_1)^2/v_{11}}{s^2} = \frac{\hat\beta_1^2}{v_{11}s^2} = t^2$；
3. 分布 $t^2 \sim F_{1, n-2}$，两者检验结论完全一致。

**题目（ANOVA 补全）**：一元回归 $n=10$，$SST = 200$，$SSE = 40$。求 $R^2$、MSR、MSE 与整体 F。
**破局证明**：
1. $R^2 = 1 - SSE/SST = 1 - 40/200 = 0.8$；
2. $SSR = SST - SSE = 160$；$df_{SSR} = p-1 = 1$，$df_{SSE} = n-p = 8$；
3. $MSR = 160/1 = 160$，$MSE = 40/8 = 5$，$F = 160/5 = 32$，$\sim F_{1,8}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# t² = F 关系: 简单回归 x=(1,2,3), y=(2,3,5)
X = sp.Matrix([[1, 1], [1, 2], [1, 3]])
Y = sp.Matrix([2, 3, 5])
n, p = 3, 2
beta = (X.T * X).inv() * X.T * Y
e = Y - X * beta
SSE = float((e.T * e)[0, 0])
s2 = SSE / (n - p)
v11 = float((X.T * X).inv()[1, 1])
t = float(beta[1]) / (s2 * v11) ** 0.5
F = float(beta[1])**2 / (v11 * s2)
assert abs(t**2 - F) < 1e-12            # t² = F
# 平方和分解 SST = SSR + SSE
ybar = float(Y.sum() / n)
SST = sum(float((yi - ybar)**2) for yi in Y)yhat = X * beta
SSR = sum(float((yhi - ybar)**2) for yhi in yhat)
assert abs(SST - (SSR + SSE)) < 1e-12   # SST = SSR + SSE
R2 = SSR / SST
assert abs(R2 - sp.Rational(27, 28)) < 1e-12
print("✅ t²=F 与平方和分解断言成立: t²=F=%.4f, R²=%.4f" % (F, R2))
```
