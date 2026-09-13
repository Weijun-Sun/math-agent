# Poisson回归与对数线性模型及偏差分析

## 板块 1：核心定理与公式闭式
1. **Poisson 回归模型**：计数响应 $Y_i \sim \mathrm{Poisson}(\mu_i)$，Log 连接（规范连接）
   $$\log\mu_i = x_i^T\beta \quad \Rightarrow \quad \mu_i = e^{x_i^T\beta}$$
   均值等于方差：$E[Y_i] = \mathrm{Var}(Y_i) = \mu_i$，方差函数 $V(\mu) = \mu$。
2. **对数似然与得分**：
   $$\ell(\beta) = \sum_{i=1}^n \left[y_i x_i^T\beta - e^{x_i^T\beta} - \log(y_i!)\right]$$
   得分方程 $\sum_i (y_i - e^{x_i^T\beta})x_i = X^T(y - \mu) = 0$，用 IRLS 迭代求解（权重 $w_i = \mu_i$）。
3. **系数解释（率比）**：$\mu$ 是比率/期望计数。$x_j$ 增 1 个单位，$\mu$ 乘以 $e^{\beta_j}$：
   $$\mathrm{Rate\ Ratio}_j = e^{\beta_j} = \frac{\mu(x_j+1)}{\mu(x_j)}$$
4. **偏差 (Deviance)**：饱和模型与当前模型的对数似然差的两倍
   $$D = 2\sum_{i=1}^n \left[y_i \log\frac{y_i}{\hat\mu_i} - (y_i - \hat\mu_i)\right]$$
   嵌套模型比较：$D_{reduced} - D_{full} \overset{\text{approx}}{\sim} \chi^2_q$（$q$ 为参数数差）。Poisson 偏差统计量渐近等价于 Pearson 统计量 $X^2 = \sum (y_i-\hat\mu_i)^2/\hat\mu_i$。
5. **过离散 (Overdispersion)**：Poisson 要求 $\mathrm{Var} = \mu$；若实际方差大于均值（过离散），用 $\hat\phi = X^2/df$ 修正标准误，或改用 Quasi-Poisson / 负二项回归。检验：$X^2/df \gg 1$ 提示过离散。

## 板块 2：判定条件与触发特征
- 题面出现计数数据（事故数、病例数、点击数），要求建模 → Poisson 回归；
- 对数线性模型、列联表计数、$\log\mu = X\beta$；
- 解释系数为率比 $e^{\hat\beta}$；
- 用偏差差检验模型是否可简化；讨论过离散。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写模型**：$\log\mu_i = x_i^T\beta$，$\mu_i = e^{x_i^T\beta}$，$Y_i \sim \mathrm{Poisson}(\mu_i)$；
2. **写对数似然**：$\ell(\beta) = \sum [y_i x_i^T\beta - e^{x_i^T\beta}]$（略去 $\log(y_i!)$ 常数）；
3. **得分方程**：$X^T(y - \mu) = 0$，非线性，IRLS 迭代（权重 $\mu_i$）；
4. **系数解释**：$e^{\hat\beta_j}$ 为率比；$\hat\beta_j > 0$ 表示 $x_j$ 增 1 使期望计数乘以 $>1$；
5. **检验**：算两嵌套模型偏差 $D_R$、$D_F$，差 $D_R - D_F \sim \chi^2_q$；检查 $X^2/df$ 是否提示过离散。

## 板块 4：反例与边界陷阱
- **反例（等离散假定的检验）**：若数据方差远大于均值（如观测 $y = (0, 10, 0, 12, 1)$，均值 $\approx 4.6$ 而样本方差远大于均值），直接套 Poisson 回归会低估标准误、夸大显著性——需 $\hat\phi = X^2/df$ 修正或负二项；
- **陷阱**：$\log(0) = -\infty$，当观测含 $y_i = 0$ 时偏差公式中 $y_i\log\frac{y_i}{\hat\mu_i}$ 一项取 0（约定 $0\log 0 = 0$），不能直接对 0 取对数；
- **陷阱**：$\mu_i = e^{x_i^T\beta}$ 保证了计数非负，若误用恒等连接 $\eta = \mu$ 则预测可能为负；
- **陷阱**：Poisson 回归的检验用偏差差（$\chi^2$），不是普通线性回归的 $F$ 检验；偏差差的渐近性要求 $\mu_i$ 不能太小。

## 板块 5：经典竞赛范例
**题目**：Poisson 回归拟合事故数，$\log\hat\mu = 1.2 + 0.3 \cdot x$（$x$ 为车辆数/千）。求 $x = 2$ 处的期望事故数，并解释 $0.3$。
**破局证明**：
1. $\log\hat\mu = 1.2 + 0.3 \times 2 = 1.8$，$\hat\mu = e^{1.8} \approx 6.05$；
2. $\exp(0.3) \approx 1.35$——车辆数每增加 1（千），期望事故数乘以约 1.35 倍；
3. 核对：$x=1$ 时 $\hat\mu = e^{1.5} \approx 4.48$，$6.05/4.48 \approx 1.35$，与率比一致。

**题目（偏差差检验）**：全模型含 3 个协变量，$D_F = 25.4$，$df_F = 47$；删除 2 个变量后 $D_R = 33.1$。检验被删变量是否显著。
**破局证明**：
1. $D_R - D_F = 33.1 - 25.4 = 7.7$，$q = 2$，$\sim \chi^2_2$；
2. 查表 $\chi^2_{0.05}(2) = 5.99$，$7.7 > 5.99$ → 拒绝 $H_0$，被删的 2 个变量显著，应保留；
3. 残余偏差 $D_F = 25.4$ 对 $df_F = 47$ 的拟合优度检查：$D/df \approx 0.54$，无明显过离散。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 预测计数与率比
x = 2; b0 = sp.Rational(6, 5); b1 = sp.Rational(3, 10)
mu_hat = sp.exp(b0 + b1 * x)
assert abs(sp.N(mu_hat) - 6.05) < 0.01          # e^1.8 ≈ 6.05
RR = sp.N(sp.exp(b1))
assert abs(RR - 1.35) < 0.01                    # 率比 e^0.3 ≈ 1.35
assert abs(sp.N(mu_hat) / sp.N(sp.exp(b0 + b1 * 1)) - RR) < 1e-12   # 率比自洽
# 偏差差检验: D_R - D_F ≈ chi2_q, 与临界值比较
D_R, D_F, q = 33.1, 25.4, 2
D_diff = D_R - D_F
assert abs(D_diff - 7.7) < 1e-12
chi2_crit = 5.99                               # chi2_{0.05}(2)
assert D_diff > chi2_crit                      # 显著, 应保留变量
print("✅ Poisson 率比与偏差差检验断言成立: μ̂=%.3f, RR=%.3f, ΔD=%.1f>%.2f" % (float(mu_hat), float(RR), D_diff, chi2_crit))
```
