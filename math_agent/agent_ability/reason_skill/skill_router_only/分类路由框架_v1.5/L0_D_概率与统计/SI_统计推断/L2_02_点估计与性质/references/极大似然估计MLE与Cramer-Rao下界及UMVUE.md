# 极大似然估计MLE与Cramer-Rao下界及UMVUE

## 板块 1：核心定理与公式闭式
1. **极大似然估计 (Maximum Likelihood Estimation, MLE)**：
   设样本 $X_1, \dots, X_n$ 的似然函数为 $L(\theta) = \prod_{i=1}^n f(x_i; \theta)$。对数似然方程为：
   $$\frac{\partial \ln L(\theta)}{\partial \theta} = 0 \implies \hat{\theta}_{\text{MLE}}$$
   - **渐近正态性**：$\sqrt{n}(\hat{\theta}_{\text{MLE}} - \theta) \xrightarrow{d} \mathcal{N}(0, I_1(\theta)^{-1})$。
2. **Fisher 信息量与 Cramer-Rao 不等式**：
   单样本 Fisher 信息量为 $I_1(\theta) = E\left[ \left( \frac{\partial \ln f(X; \theta)}{\partial \theta} \right)^2 \right] = -E\left[ \frac{\partial^2 \ln f(X; \theta)}{\partial \theta^2} \right]$。
   - **Cramer-Rao 下界 (CRLB)**：对参数 $\theta$ 的任意无偏估计量 $\hat{\theta}$，其方差必满足：
     $$\text{Var}(\hat{\theta}) \ge \frac{1}{n I_1(\theta)}$$
     达到下界的无偏估计量称为**有效估计量 (Efficient Estimator)**。
3. **Lehmann-Scheffé 定理与 UMVUE**：
   若 $T(X)$ 为参数 $\theta$ 的**完备充分统计量**，且 $g(T)$ 是 $\theta$ 的无偏估计（$E[g(T)] = \theta$），则 $g(T)$ 必为 $\theta$ 的**唯一一致最小方差无偏估计 (UMVUE)**。

## 板块 2：判定条件与触发特征
- 题面要求求正态分布、指数分布或泊松分布参数的 MLE 并验证无偏性与有效性；
- 证明某统计量是否达到 Cramer-Rao 方差下界。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写出似然函数并取对数**：$\ell(\theta) = \sum_{i=1}^n \ln f(x_i; \theta)$；
2. **求导并令导数为 0**：解方程求出驻点 $\hat{\theta}$；
3. **计算 Fisher 信息量**：$I(\theta) = -n E[\frac{\partial^2 \ln f}{\partial \theta^2}]$；
4. **计算估计量方差比对 CRLB**。

## 板块 4：反例与边界陷阱
- **边界参数无法求导陷阱**：均匀分布 $U(0, \theta)$ 的似然函数在边界不连续，**不能通过令导数为 0 求解**！其 MLE 为最大次序统计量 $\hat{\theta}_{\text{MLE}} = X_{(n)} = \max(X_1, \dots, X_n)$。

## 板块 5：经典竞赛范例
**题目**：设 $X_1, \dots, X_n \sim \text{Exp}(\lambda)$（概率密度 $f(x) = \lambda e^{-\lambda x}, x > 0$）。求 $\lambda$ 的 MLE 及 Cramer-Rao 下界。
**解析**：
1. 对数似然函数：$\ln L(\lambda) = n \ln \lambda - \lambda \sum_{i=1}^n x_i$；
2. 导数：$\frac{d \ln L}{d \lambda} = \frac{n}{\lambda} - \sum x_i = 0 \implies \hat{\lambda}_{\text{MLE}} = \frac{n}{\sum X_i} = \frac{1}{\bar{X}}$；
3. Fisher 信息量：$\frac{d^2 \ln f}{d \lambda^2} = -\frac{1}{\lambda^2} \implies I_1(\lambda) = \frac{1}{\lambda^2}$；
4. Cramer-Rao 下界为 $\text{CRLB} = \frac{1}{n I_1(\lambda)} = \frac{\lambda^2}{n}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
lam, x = sp.symbols('lambda x', positive=True)
log_f = sp.log(lam * sp.exp(-lam * x))
fisher_info = -log_f.diff(lam, 2)
assert fisher_info == 1 / lam**2
print("✅ 指数分布 Fisher 信息量断言成立: I(lambda) = 1/lambda^2")
```
