# Neyman-Pearson引理与UMP检验

## 板块 1：核心定理与公式闭式
1. **Neyman-Pearson 引理**：检验 $H_0:\theta=\theta_0$ vs $H_1:\theta=\theta_1$（简单对简单）。设似然比 $\Lambda(x) = \frac{f_1(x)}{f_0(x)}$，则水平 $\alpha$ 的最优势检验取形式
   $$\varphi^*(x) = \begin{cases} 1 & \Lambda(x) > k \\ \gamma & \Lambda(x) = k \\ 0 & \Lambda(x) < k \end{cases}$$
   其中 $k$、$\gamma$ 由 $E_0[\varphi^*(X)] = \alpha$ 决定。
2. **逐点不等式证明**：$(\varphi^* - \varphi)(f_1 - k f_0) \ge 0$ 对几乎所有 $x$，积分得 $E_1\varphi^* \ge E_1\varphi$，故 $\varphi^*$ 最优势。
3. **单调似然比 (MLR)**：密度族 $\{f_\theta\}$ 关于统计量 $T(x)$ 有 MLR，若 $\theta_2 > \theta_1$ 时 $\frac{f_{\theta_2}(x)}{f_{\theta_1}(x)}$ 是 $T(x)$ 的**不减函数**。
4. **Karlin-Rubin 定理**：MLR 族检验 $H_0:\theta \le \theta_0$ vs $H_1:\theta > \theta_0$，拒绝域 $\{T > c\}$ 是水平 $\alpha$ 的 **UMP 检验**，其中 $P_{\theta_0}(T > c) = \alpha$。
5. **随机化检验（离散）**：离散样本下精确水平可能无整数解 $c$，用 $\varphi = \mathbf 1_{\{\Lambda > k\}} + \gamma\,\mathbf 1_{\{\Lambda = k\}}$，$\gamma = \frac{\alpha - P_0(\Lambda > k)}{P_0(\Lambda = k)}$。

## 板块 2：判定条件与触发特征
- 题面问"最优势（MP）/ 一致最优势（UMP）检验 / Neyman-Pearson 引理"；
- 简单假设 $\theta_0$ vs $\theta_1$，要求证明或构造最优检验；
- 单参数分布 + 单调似然比，求 UMP 检验形式；
- 离散分布（二项/泊松）要求精确水平，出现随机化系数 $\gamma$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写似然比**：$\Lambda(x) = \frac{f_1(x)}{f_0(x)}$，化简成只含充分统计量的形式；
2. **判单调性**：对 $\Lambda$ 取对数、求导，看是否关于某 $T$ 单调（MLR 判据）；
3. **定拒绝域方向**：$\Lambda$ 关于 $T$ 不减 → 拒绝域 $\{T > c\}$（或 $\{\Lambda > k\}$）；
4. **定临界值 $c$（或 $k, \gamma$）**：连续用 $P_{\theta_0}(T>c)=\alpha$；离散用 $P_0(\Lambda>k) \le \alpha \le P_0(\Lambda\ge k)$ 加 $\gamma$ 修正；
5. **最优性说明**：简单对简单引 NP 引理；MLR 复合备择引 Karlin-Rubin，断言 UMP。

## 板块 4：反例与边界陷阱
- **反例（离散随机化缺失）**：$X \sim \mathrm{Bin}(1, p)$，$H_0: p = 0.4$ vs $H_1: p = 0.6$。若直接取"拒绝当 $X=1$"，$P_0(X=1) = 0.4$，达不到 $\alpha = 0.5$；若取"拒绝当 $X \ge 0$"则水平 1。必须随机化：$k$ 取 1、0 之间，$\gamma = \frac{0.5 - 0.4}{0.6 - 0.4}$ 之类分配概率才能达到 $\alpha=0.5$ 的精确水平；
- **陷阱**：复合备择下拒绝域若依赖 $\theta_1$ 则不是 UMP——UMP 要求拒绝域对**所有** $\theta_1$ 相同；
- **陷阱**：支撑集随 $\theta$ 变化时，$\Lambda$ 在 $H_0$ 密度为 0 的区域取 $+\infty$，需分段写出（这些区域必拒绝）；
- **陷阱**：把拒绝方向写反——MLR 递增对应 $\{T>c\}$，递减对应 $\{T<c\}$。

## 板块 5：经典竞赛范例
**题目**：$X_1, \dots, X_n \overset{\text{i.i.d.}}{\sim} \mathcal{N}(\mu, 1)$，检验 $H_0:\mu=0$ vs $H_1:\mu=1$。求水平 $\alpha$ 的最优势检验。
**解析**：
1. 似然比 $\Lambda = \frac{\exp(-\frac12\sum (x_i-1)^2)}{\exp(-\frac12\sum x_i^2)} = \exp(\sum x_i - \frac n2)$，关于 $\bar X$ 单调递增；
2. 拒绝域 $\{\bar X > c\}$，由 $P_0(\bar X > c) = P(Z > c\sqrt n) = \alpha$ 得 $c = z_{1-\alpha}/\sqrt n$；
3. 故最优势检验为"拒绝当 $\bar X > z_{1-\alpha}/\sqrt n$"。

**题目（MLR 求 UMP）**：$X \sim \mathrm{Poisson}(\lambda)$，检验 $H_0:\lambda \le 1$ vs $H_1:\lambda > 1$。
**解析**：
1. $\frac{f_{\lambda_2}(x)}{f_{\lambda_1}(x)} = \left(\frac{\lambda_2}{\lambda_1}\right)^x e^{-(\lambda_2-\lambda_1)}$ 关于 $x$ 单调递增（$\lambda_2 > \lambda_1$），故有 MLR；
2. 由 Karlin-Rubin，UMP 检验为拒绝 $\{X > c\}$，$P_1(X > c) = \alpha$（离散时需随机化）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 验证 NP 拒绝域数值: N(μ,1), n=16, α=0.05
from math import sqrt
n, alpha = 16, 0.05
z = 1.645   # z_{0.95} ≈ 1.645 (单侧)
c = z / sqrt(n)
assert abs(c - 0.41125) < 1e-3
# 验证随机化检验 γ 公式: α=0.5, 拒绝 X=1 时水平 0.4
# 设 P0(Λ>k)=0.4, P0(Λ=k)=0.2, 需要 γ=(0.5-0.4)/0.2=0.5
P_gt, P_eq = 0.4, 0.2
gamma = (0.5 - P_gt) / P_eq
assert gamma == 0.5
# 验证 Poisson MLR 单调性: (λ2/λ1)^x e^{-(λ2-λ1)} 关于 x 增
x = sp.symbols('x', integer=True, nonnegative=True)
ratio = sp.Rational(2,1)**x * sp.exp(-1)
diff = sp.simplify(ratio.subs(x, x+1) - ratio)
assert diff > 0  # 对任意 x ≥ 0 递增
print("✅ NP 临界值、随机化 γ 与 MLR 单调性断言成立")
```
