# Slutsky与Delta方法及高阶渐近

## 板块 1：核心定理与公式闭式
1. **Slutsky 定理**：若 $X_n \xrightarrow{d} X$、$Y_n \xrightarrow{P} c$（常数），则
   $$X_n + Y_n \xrightarrow{d} X + c, \qquad X_n Y_n \xrightarrow{d} cX, \qquad \frac{X_n}{Y_n} \xrightarrow{d} \frac{X}{c}\ (c\neq0)$$
   常与 CLT 联用：$\sqrt{n}(\bar{X}_n-\mu)/\hat\sigma_n \xrightarrow{d}N(0,1)$（因 $\hat\sigma_n\xrightarrow{P}\sigma$）。
2. **Delta 方法（一阶）**：设 $\sqrt{n}(T_n-\theta)\xrightarrow{d}N(0,\sigma^2)$，$g$ 在 $\theta$ 处可微且 $g'(\theta)\neq0$，则
   $$\sqrt{n}\big(g(T_n)-g(\theta)\big)\xrightarrow{d}N\big(0,\;g'(\theta)^2\sigma^2\big)$$
3. **Delta 方法（二阶修正）**：若 $g'(\theta)=0$ 且 $g''(\theta)\neq0$，则 $\sqrt{n}(g(T_n)-g(\theta))$ 退化（依概率为 0），需缩放：
   $$n\big(g(T_n)-g(\theta)\big)\xrightarrow{d}\frac{g''(\theta)}{2}\sigma^2 \chi^2_1, \qquad \text{当 } \sqrt{n}(T_n-\theta)\xrightarrow{d}N(0,\sigma^2)$$
4. **Edgeworth 展开（高阶渐近）**：设 $Z_n=\frac{\sqrt{n}(\bar{X}_n-\mu)}{\sigma}$ 标准化，其分布函数可展开为
   $$F_n(x)=\Phi(x)+\frac{\kappa_3}{6\sigma^3\sqrt{n}}\big(1-x^2\big)\phi(x)+O\big(\tfrac{1}{n}\big)$$
   其中 $\kappa_3$ 为 $X$ 的三阶累积量（偏度指标），$\phi,\Phi$ 为标准正态密度/分布函数。即 CLT 的 $O(1/\sqrt{n})$ 偏度修正。
5. **Berry-Esseen 界**：对 i.i.d. 且 $E|X|^3<\infty$，存在绝对常数 $C\le0.4748$ 使
   $$\sup_x\big|F_n(x)-\Phi(x)\big|\le \frac{C\,\rho}{\sigma^3\sqrt{n}}, \qquad \rho=E|X-\mu|^3$$

## 板块 2：判定条件与触发特征
- 已由 CLT 得 $\sqrt{n}(T_n-\theta)\xrightarrow{d}N(0,\sigma^2)$，需对可微函数 $g(T_n)$ 求渐近分布；
- 题面出现"求 $\sqrt{n}(g(\hat\theta)-g(\theta))$ 的极限分布 / Delta 方法 / Slutsky 定理 / 渐进正态"；
- 出现"用 $S_n$（样本标准差）代替 $\sigma$ 后仍成立"的标准化问题（Slutsky）；
- 题目要求比 CLT 更高精度的近似（偏度修正、Berry-Esseen 界、Edgeworth 展开）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写出 CLT 基准**：确认 $\sqrt{n}(T_n-\theta)\xrightarrow{d}N(0,\sigma^2)$ 及 $\sigma^2$ 的表达式；
2. **判断 $g$ 的导数**：计算 $g'(\theta)$；
   - $g'(\theta)\neq0$：用一阶 Delta 方法，渐近方差乘 $g'(\theta)^2$；
   - $g'(\theta)=0$：改用二阶版本，缩放由 $\sqrt{n}$ 变为 $n$，极限为 $\frac{g''(\theta)}{2}\sigma^2\chi^2_1$；
3. **Slutsky 处理未知参数**：若有未知 $\sigma$ 用相合估计 $\hat\sigma_n$ 替代（$\hat\sigma_n\xrightarrow{P}\sigma$），用 Slutsky 保持极限分布不变；
4. **高阶修正（可选）**：若需更高精度，写出 Edgeworth 展开第一项（含偏度 $\kappa_3$），或给出 Berry-Esseen 的 $O(1/\sqrt{n})$ 一致界；
5. **回代**：写出最终渐近分布闭式（均值方差全部显式）。

## 板块 4：反例与边界陷阱
- **反例（Delta 一阶失效）**：$X_1,\dots,X_n$ i.i.d.，$E[X_1]=\mu\neq0$，$\bar{X}_n$ 满足 CLT。若取 $g(x)=x^2$ 在 $\mu\neq0$ 处 $g'(\mu)=2\mu\neq0$，用一阶 Delta 得 $\sqrt{n}(\bar{X}_n^2-\mu^2)\xrightarrow{d}N(0,4\mu^2\sigma^2)$——正确；但若 $\mu=0$（如对称分布且均值为 0），$g'(0)=0$，此时 $\sqrt{n}\bar{X}_n^2\xrightarrow{d}0$（退化），必须用二阶版本 $n\bar{X}_n^2\xrightarrow{d}\sigma^2\chi^2_1$；
- **陷阱**：Slutsky 中 $Y_n\xrightarrow{P}c$ 必须为常数极限，$Y_n\xrightarrow{d}Y$（非退化）不能替代；
- **陷阱**：$g$ 需在 $\theta$ 邻域可微；$g$ 在 $\theta$ 不连续（如 $g(x)=1/x$ 且 $\theta=0$）时 Delta 方法失效；
- **陷阱**：Edgeworth 展开的 $O(1/\sqrt{n})$ 项在分布不对称时显著，忽略它会低估误差，但在重尾（$E|X|^3=\infty$）时 Berry-Esseen 界也不适用。

## 板块 5：经典竞赛范例
**题目（一阶 Delta）**：设 $X_1,\dots,X_n$ i.i.d.，$E[X_i]=\mu>0$，$\text{Var}(X_i)=\sigma^2$。求 $g(\bar{X}_n)=\log\bar{X}_n$ 的渐近分布。
**破局证明**：
1. CLT：$\sqrt{n}(\bar{X}_n-\mu)\xrightarrow{d}N(0,\sigma^2)$；
2. $g(x)=\log x$，$g'(\mu)=1/\mu\neq0$；
3. Delta 方法：$\sqrt{n}(\log\bar{X}_n-\log\mu)\xrightarrow{d}N\big(0,\sigma^2/\mu^2\big)$。

**题目（二阶 Delta / 方差估计渐近）**：设 $X_1,\dots,X_n$ i.i.d. 服从 $N(\mu,\sigma^2)$，$S_n^2=\frac{1}{n}\sum_{i=1}^n(X_i-\bar{X}_n)^2$ 为有偏方差估计。求 $g(S_n^2)=\sqrt{S_n^2}$ 的渐近分布。
**破局证明**：
1. 对正态样本，$\sqrt{n}(S_n^2-\sigma^2)\xrightarrow{d}N(0,2\sigma^4)$（方差估计的 CLT）；
2. $g(x)=\sqrt{x}$，$g'(\sigma^2)=1/(2\sigma)\neq0$；
3. Delta 方法：$\sqrt{n}(\sqrt{S_n^2}-\sigma)=\sqrt{n}(S_n-\sigma)\xrightarrow{d}N(0,\sigma^2/2)$；
4. Slutsky：用样本标准差估计标准误时，$\sqrt{n}(S_n-\sigma)/\hat\sigma_n\xrightarrow{d}N(0,1/2)$ 形式不变。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
import random, statistics
random.seed(1)
# 数值验证一阶 Delta: log(Xbar) 的渐近方差 = sigma^2/mu^2
# 模拟: X ~ Exp(rate=1) => mu=1, sigma^2=1, 渐近方差应为 1
m, n = 3000, 100
vals = []
for _ in range(m):
    xs = [random.expovariate(1) for _ in range(n)]
    vals.append(__import__('math').log(sum(xs)/n))
var_log = statistics.variance(vals)
assert 0.8 < var_log < 1.2, "Delta: var(log Xbar) 应接近 1"
# 二阶 Delta 数值验证: mu=0, X~N(0,1), n*Xbar^2 -> chi2(1), E[chi2_1]=1
vals2 = []
for _ in range(3000):
    xs = [random.gauss(0, 1) for _ in range(100)]
    xb = sum(xs)/100
    vals2.append(100 * xb**2)
mean_nxb2 = statistics.mean(vals2)
assert 0.8 < mean_nxb2 < 1.2, "二阶 Delta: E[n Xbar^2] 应接近 1"
# sympy 化简: sqrt(x) 在 sigma^2 处导数
x = sp.symbols('x', positive=True)
assert sp.diff(sp.sqrt(x), x).subs(x, 2) == 1/(2*sp.sqrt(2))
print("模拟 var(log Xbar) =", round(var_log, 3), " (理论 1)")
print("模拟 E[n Xbar^2] =", round(mean_nxb2, 3), " (理论 1)")
print("✅ Slutsky/Delta 方法一阶二阶断言成立")
```
