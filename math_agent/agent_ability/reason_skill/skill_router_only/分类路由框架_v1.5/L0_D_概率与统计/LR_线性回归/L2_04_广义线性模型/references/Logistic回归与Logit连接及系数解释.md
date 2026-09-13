# Logistic回归与Logit连接及系数解释

## 板块 1：核心定理与公式闭式
1. **Logistic 回归模型**：对二分类响应 $Y_i \in \{0,1\}$，记 $\pi_i = P(Y_i = 1 | x_i)$，模型为
   $$\log\frac{\pi_i}{1-\pi_i} = x_i^T \beta \quad (\text{Logit 连接}), \qquad \pi_i = \frac{e^{x_i^T\beta}}{1 + e^{x_i^T\beta}} = \sigma(x_i^T\beta)$$
   $\sigma$ 为 Sigmoid 函数。等价地，$Y_i \sim \mathrm{Bernoulli}(\pi_i)$，$E[Y_i] = \pi_i$。
2. **比值比 (Odds Ratio)**：$\mathrm{odds} = \frac{\pi}{1-\pi} = e^{x^T\beta}$。$x_j$ 增加一个单位（其余不变），odds 乘以 $\exp(\beta_j)$：
   $$OR_j = \frac{\mathrm{odds}(x_j+1)}{\mathrm{odds}(x_j)} = e^{\beta_j}$$
3. **最大似然估计**：对数似然
   $$\ell(\beta) = \sum_{i=1}^n \left[y_i x_i^T\beta - \log\left(1 + e^{x_i^T\beta}\right)\right]$$
   得分方程（似然方程）$X^T(y - \pi) = 0$ 是非线性方程，用 Newton-Raphson / 迭代加权最小二乘 (IRLS) 数值求解，迭代权重 $w_i = \pi_i(1-\pi_i)$。
4. **Fisher 信息与标准误**：$I(\beta) = X^T W X$，$W = \mathrm{diag}(\pi_i(1-\pi_i))$，故 $\mathrm{Cov}(\hat\beta) \approx (X^T\hat W X)^{-1}$。
5. **预测概率回变换**：给定新点 $x_0$，$\hat\pi_0 = \sigma(x_0^T\hat\beta) = \frac{e^{x_0^T\hat\beta}}{1+e^{x_0^T\hat\beta}}$。

## 板块 2：判定条件与触发特征
- 题面出现二分类响应（成功/失败、患病/健康、0/1），要求建 Logistic 模型；
- 解释 Logistic 回归系数（注意是 log-odds 尺度）或求比值比 $e^{\hat\beta}$；
- 给定 $x_0$ 求预测概率 $\hat\pi_0$；
- 出现"Logit / logistic / odds ratio / Bernoulli / 逻辑斯蒂"等关键词。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写模型**：$\log\frac{\pi_i}{1-\pi_i} = x_i^T\beta$，即 $\pi_i = \sigma(x_i^T\beta)$；
2. **写对数似然**：$\ell(\beta) = \sum [y_i x_i^T\beta - \log(1+e^{x_i^T\beta})]$；
3. **求得分**：$\frac{\partial\ell}{\partial\beta} = X^T(y - \pi) = 0$——非线性，需 IRLS 迭代；
4. **系数解释**：$e^{\hat\beta_j}$ 是 $x_j$ 增 1 的 odds 倍率；$\hat\beta_j > 0$ 表示 $x_j$ 增加提高成功概率；
5. **预测**：$\hat\pi_0 = \sigma(x_0^T\hat\beta)$，必要时给出置信区间（在 log-odds 尺度构造再回变换）。

## 板块 4：反例与边界陷阱
- **反例（系数直接当概率变化）**：$\hat\beta_1 = 0.7$ 不是说"概率增加 0.7"，而是"odds 乘以 $e^{0.7} \approx 2.01$"。概率的实际变化取决于基线 $\pi$：从 0.1 到 0.18（$\Delta \approx 0.08$），从 0.9 到 0.95（$\Delta \approx 0.05$），不是常数；
- **陷阱**：二分类响应不能直接跑普通线性回归（OLS 会给概率预测越出 $[0,1]$、且异方差），必须用 Logistic（或 Probit）等 GLM；
- **陷阱**：Logit 与 Probit 连接不可混用；Logistic 的 $\beta$ 与 Probit 的 $\beta$ 数值不可直接比较（Probit 约是 Logit 的 1.6 倍）；
- **陷阱**：分离现象（数据完全可分）时 MLE 无有限解，系数发散到 $\pm\infty$，需 Firth 惩罚或正则化。

## 板块 5：经典竞赛范例
**题目**：Logistic 回归拟合得 $\hat\beta_0 = -1.5$，$\hat\beta_1 = 0.5$（$x$ 为单变量）。求 $x = 3$ 处的预测概率，并解释 $\beta_1$。
**破局证明**：
1. 线性预测子：$\eta = -1.5 + 0.5 \times 3 = 0$；
2. $\hat\pi = \sigma(0) = \frac{e^0}{1+e^0} = 0.5$；
3. $\exp(\hat\beta_1) = e^{0.5} \approx 1.648$——$x$ 每增加 1 个单位，成功 odds 乘以约 1.648 倍；
4. 概率视角：$x=2$ 时 $\eta = -0.5$，$\hat\pi = \sigma(-0.5) \approx 0.378$；$x=3$ 时 $\hat\pi = 0.5$；$x=4$ 时 $\eta = 0.5$，$\hat\pi \approx 0.622$。可见概率增量 ($0.122$) 不等于 $\beta_1$ ($0.5$)。

**题目（MLE 得分方程）**：$n=2$，$x = (0, 1)$，$y = (0, 1)$，无截距模型 $\log\frac{\pi_i}{1-\pi_i} = \beta x_i$。写出得分方程。
**破局证明**：
1. 对数似然 $\ell(\beta) = 0\cdot\beta\cdot0 + 1\cdot\beta\cdot1 - [\log(1+e^0) + \log(1+e^\beta)] = \beta - \log 2 - \log(1+e^\beta)$；
2. 得分方程 $\ell'(\beta) = 1 - \frac{e^\beta}{1+e^\beta} = \frac{1}{1+e^\beta} = 0$，无有限解——数据完全分离（$x=0$ 全失败、$x=1$ 全成功），MLE 发散到 $\infty$，需正则化。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x0 = 3; b0 = sp.Rational(-3, 2); b1 = sp.Rational(1, 2)
eta = b0 + b1 * x0
pi_hat = sp.simplify(sp.exp(eta) / (1 + sp.exp(eta)))
assert pi_hat == sp.Rational(1, 2)                     # sigma(0) = 0.5
# 比值比: exp(beta1) ≈ 1.648
OR = sp.N(sp.exp(b1))
assert abs(OR - 1.6487) < 0.001
# 概率增量不等于 beta1
import math
pi2 = 1 / (1 + math.exp(-(-1.5 + 0.5 * 2)))
pi3 = 1 / (1 + math.exp(-(-1.5 + 0.5 * 3)))
pi4 = 1 / (1 + math.exp(-(-1.5 + 0.5 * 4)))
assert abs(pi3 - pi2 - 0.122) < 0.002
assert abs(pi4 - pi3 - 0.122) < 0.002
assert abs(b1) > abs(pi3 - pi2)                        # |β₁| > 概率增量
print("✅ Logistic 预测概率与比值比断言成立: π(x=3)=%.3f, OR=%.3f" % (float(pi_hat), float(OR)))
```
