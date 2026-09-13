# p值与功效函数计算

## 板块 1：核心定理与公式闭式
1. **p 值定义**：在 $H_0$ 下，观测到比当前样本更极端结果的概率。对右侧检验（拒绝域 $\{T > c\}$）：
   $$p = P_{\theta_0}(T \ge t_{\text{obs}})$$
2. **概率积分变换 (PIT)**：$T$ 在 $H_0$ 下分布函数连续 $F_{\theta_0}$，则随机 p 值
   $$P = 1 - F_{\theta_0}(T) \sim \mathrm{U}(0,1) \implies E_{\theta_0}[P] = \tfrac12$$
3. **功效函数**：$\beta(\theta) = P_\theta(\text{拒绝 } H_0) = P_\theta(T \in R)$，在备择 $\theta$ 下计算；$1-\beta(\theta_1)$ 即第二类错误概率。
4. **正态功效闭式**：检验 $H_0:\mu=\mu_0$ vs $H_1:\mu>\mu_0$，$\sigma$ 已知，拒绝域 $\bar X > \mu_0 + z_{1-\alpha}\sigma/\sqrt n$：
   $$\beta(\mu) = 1 - \Phi\!\left(z_{1-\alpha} + \frac{\mu_0 - \mu}{\sigma/\sqrt n}\right)$$
5. **最小样本量**：要求功效 $\ge 1-\beta$ 在 $\mu = \mu_1$ 处：
   $$n \ge \left(\frac{(z_{1-\alpha} + z_{1-\beta})\sigma}{\mu_1 - \mu_0}\right)^2$$

## 板块 2：判定条件与触发特征
- 题面求"p 值 / 随机 p 值的分布或期望 / $E[P(X)]$"；
- 出现"功效函数 / 检验功效 / 达到功效的最小样本量"；
- 出现"概率积分变换 / U(0,1) / p 值期望 1/2"；
- 在备择假设下计算拒绝概率。

## 板块 3：标准推导/证明骨架 (CoT)
1. **定拒绝方向与统计量**：明确 $T$ 大/小拒绝，写出 p 值 $p = P_{\theta_0}(T \ge t_{\text{obs}})$；
2. **PIT（若求 p 值分布）**：$P = 1 - F_{\theta_0}(T)$，连续分布下 $P \sim \mathrm{U}(0,1)$、$E_{\theta_0}[P] = 1/2$；若真实参数 $\theta \ne \theta_0$，用真实分布重算（如 $E_\theta[e^{-X/\theta_0}]$）；
3. **功效（备择下算）**：把 $T$ 在备择 $\theta$ 下的分布写出来（如 $\bar X \sim \mathcal{N}(\mu_1, \sigma^2/n)$），$\beta(\mu_1) = P_{\mu_1}(T > c)$；
4. **标准化**：$T > c$ 转为 $Z > \frac{c - \mu_1}{\sigma/\sqrt n}$，查标准正态表；
5. **反解最小 n**：由 $\beta(\mu_1) \ge 1-\beta$ 解不等式、向上取整。

## 板块 4：反例与边界陷阱
- **反例（备择下 p 值不再均匀）**：$X \sim \mathrm{Exp}(\theta)$，检验 $H_0:\theta = \theta_0$。p 值 $P = e^{-X/\theta_0}$。$E_{\theta_0}[P] = 1/2$，但在真实 $\theta$ 下 $E_\theta[P] = \frac{\theta_0}{\theta + \theta_0} \ne 1/2$——**PIT 只在 $H_0$ 下成立**；
- **陷阱**：功效计算误用 $H_0$ 的分布——必须在备择参数下求拒绝概率；
- **陷阱**：PIT 用于离散分布（离散时 $F(T)$ 不服从均匀）；
- **陷阱**：求最小样本量忘向上取整；功效不等式方向写反（$\beta \ge 1-\beta^*$ 而非 $\le$）。

## 板块 5：经典竞赛范例
**题目**：$X_1,\dots,X_n \overset{\text{i.i.d.}}{\sim} \mathcal{N}(\mu, 1)$，检验 $H_0:\mu = 0$ vs $H_1:\mu > 0$，$n = 25$，$\alpha = 0.05$。求在 $\mu = 0.5$ 处的功效。
**解析**：
1. 拒绝域 $\bar X > z_{0.95}/\sqrt n = 1.645/5 = 0.329$；
2. 备择下 $\bar X \sim \mathcal{N}(0.5, 1/25)$，$Z = \frac{\bar X - 0.5}{0.2} \sim \mathcal{N}(0,1)$；
3. $\beta(0.5) = P(\bar X > 0.329) = P\!\left(Z > \frac{0.329-0.5}{0.2}\right) = P(Z > -0.855) = \Phi(0.855) \approx 0.804$。

**题目（最小 n）**：同上检验，要求 $\mu = 0.5$ 处功效 $\ge 0.9$，求最小 $n$。
**解析**：
1. $\beta^* = 0.9 \Rightarrow z_{0.9} = 1.282$；$z_{0.95} = 1.645$；
2. $n \ge \left(\frac{(1.645 + 1.282)\times 1}{0.5}\right)^2 = (5.854)^2 = 34.27$；
3. 取上整 $n = 35$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
from math import sqrt, erf
Phi = lambda z: 0.5*(1+erf(z/sqrt(2)))
# 验证功效数值: n=25, α=0.05, μ=0.5, σ=1
z_alpha = 1.645
c = z_alpha / sqrt(25)
beta = 1 - Phi((c - 0.5)/(1/sqrt(25)))
assert abs(beta - 0.804) < 1e-3
# 验证最小样本量
n_need = ((1.645 + 1.282) / 0.5)**2
import math
assert abs(n_need - 34.27) < 0.01 and math.ceil(n_need) == 35
# 验证 PIT: E[P] = 1/2 在 H0 下 (数值: P 均匀的均值)
# 泊松 p 值在 H0 下的期望用模拟验证
import random
random.seed(0)
Pvals = []
for _ in range(20000):
    x = random.expovariate(1.0)          # Exp(1) 样本, H0: θ=1
    p = math.exp(-x)                     # 右侧检验 p 值 = P(X ≥ x) = 1 - F(x) = e^{-x}
    Pvals.append(p)
assert abs(sum(Pvals)/len(Pvals) - 0.5) < 0.02
print("✅ 功效、最小 n 与 PIT 均匀性断言成立")
```
