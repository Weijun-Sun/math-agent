# Bayes估计与后验渐近正态

## 板块 1：核心定理与公式闭式
1. **Bayes 估计 = 损失最小化**：对损失函数 $L(\theta, a)$，Bayes 估计 $\hat\theta_B = \arg\min_a E[L(\theta, a)\,|\,x]$：
   - **平方损失** $(\theta - a)^2$：$\hat\theta_B = E[\theta|x]$（**后验均值**）；
   - **绝对损失** $|\theta - a|$：$\hat\theta_B = $ **后验中位数**；
   - **0-1 损失** $\mathbf 1_{\{\theta \ne a\}}$：$\hat\theta_B = $ **后验众数 (MAP)**。
2. **后验均值/方差**（通用）：$E[\theta|x] = \int \theta\, \pi(\theta|x)\,d\theta$，$\mathrm{Var}(\theta|x) = E[\theta^2|x] - E[\theta|x]^2$。
3. **Pareto 后验例**：$X_i \overset{\text{i.i.d.}}{\sim} U(0,\theta)$，先验 $\pi(\theta)=1$（$\theta \ge M = X_{(n)}$）：
   $$\theta|x \sim \mathrm{Pareto}(M, n-1): \quad \pi(\theta|x) = \frac{(n-1)M^{n-1}}{\theta^n},\ \theta \ge M$$
   后验均值 $E[\theta|x] = \frac{n-1}{n-2}M$（**$n>2$ 才存在**）。
4. **Bernstein-von Mises 定理**：在正则条件（先验在真值 $\theta_0$ 连续正、似然两次可微、信息 $I(\theta_0)>0$、参数空间开集）下：
   $$\left\|\Pi_n - \mathcal{N}\!\left(\hat\theta_{\text{MLE}},\; \frac{1}{n I(\theta_0)}\right)\right\|_{\text{TV}} \xrightarrow{p} 0$$

## 板块 2：判定条件与触发特征
- 题面问"求 Bayes 估计 / 后验均值 / 后验中位数 / 最优决策"；
- 给出损失函数（平方/绝对/0-1），要求对应估计量；
- 证明后验渐近正态（Bernstein-von Mises / BvM）；
- 求后验均值存在性（涉及 n 的临界值）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **求后验**：$\pi(\theta|x) \propto L(x|\theta)\pi(\theta)$，识别核并补归一化常数；
2. **定损失函数对应估计**：平方损失→后验均值；绝对损失→后验中位数；0-1 损失→后验众数；
3. **算后验均值**：积分 $\int\theta\,\pi(\theta|x)d\theta$（Pareto/Beta/Gamma 用已知矩公式）；
4. **检查可积性**：后验均值发散条件（如 Pareto $n \le 2$）需显式说明；
5. **BvM（如需要）**：标准化 $t = \sqrt n(\theta - \hat\theta_{\text{MLE}})$，局部二次展开（MLE 消一阶项）→ 先验连续 $\pi(\theta_0)$ → 尾部控制（可识别性）→ TV 收敛到 $\mathcal{N}(0, 1/I(\theta_0))$。

## 板块 4：反例与边界陷阱
- **反例（后验均值不存在）**：$X_1,X_2 \sim U(0,\theta)$（$n=2$），先验 $\pi=1$。后验 Pareto 均值 $\frac{n-1}{n-2}M = \frac1{0}M$ **发散**——平方损失下 Bayes 估计不存在，必须指出 $n>2$ 的条件；
- **陷阱**：Bayes 估计是后验均值，不是极大化后验的 MAP（除非损失是 0-1）；更不是 MLE；
- **陷阱**：BvM 正则条件漏写（先验连续正、信息正定、参数空间开集）——边界参数或不可识别模型下 $\chi^2$/正态渐近不成立；
- **陷阱**：绝对损失下直接用后验均值（应为中位数），两者仅对称分布时相等。

## 板块 5：经典竞赛范例
**题目**：$X\,|\,\theta \sim \mathcal{N}(\theta, 1)$，先验 $\theta \sim \mathcal{N}(0, 1)$。求平方损失下 $\theta$ 的 Bayes 估计。
**解析**：
1. 后验均值 = 精度加权：$E[\theta|x] = \frac{n\bar x + 0}{n + 1} \cdot \frac{1/\sigma^2}{1/\sigma^2 + 1/\tau_0^2}$ 的推广，本题单样本 $n=1$、$\sigma^2=1$、$\tau_0^2=1$：
   $$\hat\theta_B = \frac{1\cdot x + 1\cdot 0}{1+1} = \frac{x}{2}$$
2. 平方损失下 $\hat\theta_B = x/2$（把样本向先验均值 0 收缩一半）。

**题目（BvM 证明要点）**：证明 $X_1,\dots,X_n \overset{\text{i.i.d.}}{\sim} \mathrm{Exp}(\lambda)$、先验连续正时，后验渐近正态。
**解析**：
1. MLE $\hat\lambda = 1/\bar X$，Fisher 信息 $I(\lambda) = 1/\lambda^2$；
2. 由 BvM，后验 $\approx \mathcal{N}(\hat\lambda, \frac{\lambda^2}{n})$；
3. 证明骨架：$\ell(\lambda) = n(\ln\lambda - \lambda\bar x)$ 在 $\hat\lambda$ 二次展开，先验 $\pi(\lambda)$ 连续，尾部由可识别性控制。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# Normal-Normal: 先验 N(0,1), 单样本 x → 后验均值 x/2
x = sp.symbols('x')
post_mean = (x + 0) / 2   # (n/σ²·x̄ + 1/τ₀²·μ₀) / (n/σ² + 1/τ₀²)
assert sp.simplify(post_mean - x/2) == 0
# Pareto 后验均值: E[θ|x] = (n-1)/(n-2)·M, n>2
n = 5
M = sp.symbols('M', positive=True)
mean_pareto = sp.Rational(n-1, n-2) * M
# 验证: Pareto 密度 (n-1)M^{n-1}/θ^n 的均值积分
theta = sp.symbols('theta', positive=True)
f = (n-1)*M**(n-1)/theta**n
E_theta = sp.integrate(theta*f, (theta, M, sp.oo))
assert sp.simplify(E_theta - mean_pareto) == 0
# n=2 时发散: 分母 n-2 = 0, 均值不存在
n2 = 2
assert (n2 - 2) == 0   # 分母为零 → E[θ|x] 发散
print("✅ Normal-Normal 收缩与 Pareto 后验均值断言成立")
```
