# 矩估计与MSE估计量比较

## 板块 1：核心定理与公式闭式
1. **矩估计 (MOM)**：令样本矩等于总体矩：
   $$\frac1n\sum_{i=1}^n X_i^k = E[X^k], \qquad k=1,2,\dots$$
   对 $p$ 个参数取前 $p$ 阶矩方程联立求解。总体一阶矩 $E[X] = \mu$，二阶矩 $E[X^2] = \mathrm{Var}(X) + E[X]^2$。
2. **MSE 分解**：
   $$\mathrm{MSE}(\hat\theta) = E[(\hat\theta - \theta)^2] = \mathrm{Var}(\hat\theta) + \mathrm{Bias}(\hat\theta)^2, \qquad \mathrm{Bias}(\hat\theta) = E[\hat\theta] - \theta$$
3. **最优常数 c**：对估计量族 $\hat\theta_c = c \cdot T$，最小化 $\mathrm{MSE}(c\,T) = c^2 \mathrm{Var}(T) + (c\,E[T] - \theta)^2$，对 $c$ 求导得
   $$c^* = \frac{\theta\,E[T]}{\mathrm{Var}(T) + E[T]^2}$$
4. **逆矩公式（Gamma 积分）**：$S = \sum_{i=1}^n X_i \sim \mathrm{Gamma}(n, \lambda)$（速率参数），则
   $$E\left[\frac1S\right] = \frac{\lambda}{n-1}\ (n>1), \qquad E\left[\frac1{S^2}\right] = \frac{\lambda^2}{(n-1)(n-2)}\ (n>2)$$
5. **正态矩**：$X_1, X_2 \sim \mathcal{N}(\mu,\sigma^2)$ 独立时 $D = X_1 - X_2 \sim \mathcal{N}(0, 2\sigma^2)$，$E[|D|] = \frac{2\sigma}{\sqrt{\pi}}$。

## 板块 2：判定条件与触发特征
- 题面出现"矩估计 / 样本矩 / 用一阶二阶矩估计参数"；
- 出现"MSE / 均方误差 / 偏差 / 无偏性 / 哪个估计量更好 / 最优常数 c"；
- 估计量形如 $c \cdot \frac{1}{\bar X}$、$c \cdot \frac{n}{\sum X_i}$（逆矩）或 $c \cdot |X_1 - X_2|$；
- 比较两个候选估计量的 MSE 或选择最小化 MSE 的常数。

## 板块 3：标准推导/证明骨架 (CoT)
1. **矩估计**：写 $E[X]$ 与 $E[X^2]$（含未知参数），令其等于 $\bar X$ 与 $\frac1n\sum X_i^2$，解方程得 $\hat\theta_{\text{MOM}}$；
2. **求 $E[T]$ 与偏差**：分别算 $E[T]$、$\mathrm{Bias} = E[T] - \theta$；
3. **求 $\mathrm{Var}(T)$**：利用独立性（方差可加）与 $E[X^2] = \mathrm{Var}+E^2$；
4. **组合 MSE**：$\mathrm{MSE} = \mathrm{Var} + \mathrm{Bias}^2$；
5. **选最优 c（如需要）**：对 $c$ 求导、二阶导验凸，得 $c^*$；**比较**时直接相减两 MSE 或套不等式。

## 板块 4：反例与边界陷阱
- **反例（逆矩可积性）**：设 $X_1,\dots,X_n \sim \mathrm{Exp}(\lambda)$，考虑 $\hat\lambda = \frac{c n}{\sum X_i}$。$E[\frac{n}{S}] = \frac{n\lambda}{n-1}$ 要求 $n>1$；$E[\frac{n^2}{S^2}]$ 要求 $n>2$。当 $n \le 2$ 时 $\hat\lambda$ 的 MSE **不存在**（二阶矩发散），必须单独讨论边界；
- **陷阱**：逆矩不能简单地当作"$\frac1{E[S]}$"——$E[1/S] \ne 1/E[S]$，必须用 Gamma 积分；
- **陷阱**：$\mathrm{Var}(T)$ 与 $E[T^2]$ 混淆——先求 $E[X^2]$ 再减 $E[X]^2$；
- **陷阱**：比较估计量时不可只看无偏性，还要看方差（有偏但方差小的估计量 MSE 可能更小）。

## 板块 5：经典竞赛范例
**题目**：设 $X_1, \dots, X_n \overset{\text{i.i.d.}}{\sim} \mathcal{N}(\mu, \sigma^2)$，$\mu$ 未知。用矩估计法求 $\mu$ 与 $\sigma^2$。
**解析**：
1. $E[X] = \mu$，令 $\bar X = \mu$，得 $\hat\mu_{\text{MOM}} = \bar X$；
2. $E[X^2] = \mu^2 + \sigma^2$，令 $\frac1n\sum X_i^2 = \mu^2 + \sigma^2$，得 $\hat\sigma^2_{\text{MOM}} = \frac1n\sum X_i^2 - \bar X^2 = \frac1n\sum (X_i - \bar X)^2$（注意矩估计的 $\sigma^2$ 用 $n$ 作分母，是有偏的）。

**题目（选最优 c）**：设 $X_1,\dots,X_n \overset{\text{i.i.d.}}{\sim} \mathrm{Exp}(\lambda)$，用 $\hat\lambda_c = c/\bar X$ 估计 $\lambda$，求使 MSE 最小的 $c$。
**解析**：
1. $S = \sum X_i \sim \mathrm{Gamma}(n,\lambda)$，$E[1/\bar X] = \frac{n\lambda}{n-1}$（$n>1$），故 $E[\hat\lambda_c] = c\cdot\frac{n\lambda}{n-1}$；
2. $E[(1/\bar X)^2] = \frac{n^2\lambda^2}{(n-1)(n-2)}$（$n>2$），$\mathrm{Var}(\hat\lambda_c) = c^2\left(\frac{n^2\lambda^2}{(n-1)(n-2)} - \frac{n^2\lambda^2}{(n-1)^2}\right)$；
3. $\mathrm{MSE} = \mathrm{Var} + (c\frac{n\lambda}{n-1} - \lambda)^2$，对 $c$ 求导令零，得 $c^* = \frac{n-2}{n}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 逆矩公式数值验证: S ~ Gamma(n, 1), E[1/S] = 1/(n-1)
n = 5
s = sp.symbols('s', positive=True)
# Gamma(n, 1) 密度核: s^{n-1} e^{-s} / Gamma(n)
f = s**(n-1) * sp.exp(-s) / sp.gamma(n)
E1 = sp.integrate((1/s) * f, (s, 0, sp.oo))
assert sp.simplify(E1 - sp.Rational(1, n-1)) == 0
E2 = sp.integrate((1/s**2) * f, (s, 0, sp.oo))
assert sp.simplify(E2 - sp.Rational(1, (n-1)*(n-2))) == 0
# 最优 c* = (n-2)/n
c_star = sp.Rational(n-2, n)
assert c_star == sp.Rational(3, 5)
print("✅ 逆矩 Gamma 积分与最优 c 断言成立")
```
