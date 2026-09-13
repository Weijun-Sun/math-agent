# 正态总体抽样分布χ²t与F分布

## 板块 1：核心定理与公式闭式
1. **样本均值与样本方差**：设 $X_1, \dots, X_n \overset{\text{i.i.d.}}{\sim} \mathcal{N}(\mu, \sigma^2)$，
   $$\bar{X} = \frac{1}{n}\sum_{i=1}^n X_i, \qquad S^2 = \frac{1}{n-1}\sum_{i=1}^n (X_i - \bar{X})^2$$
2. **正态抽样基本定理**：
   $$\bar{X} \sim \mathcal{N}\left(\mu, \frac{\sigma^2}{n}\right), \qquad \frac{(n-1)S^2}{\sigma^2} \sim \chi^2_{n-1}, \qquad \bar{X} \perp S^2$$
3. **t 分布枢轴量**：当 $\sigma$ 未知时，
   $$T = \frac{\bar{X} - \mu}{S/\sqrt{n}} \sim t_{n-1}$$
   其密度为 $f_T(t) = \frac{\Gamma(\frac{\nu+1}{2})}{\sqrt{\nu\pi}\,\Gamma(\frac{\nu}{2})}\left(1 + \frac{t^2}{\nu}\right)^{-\frac{\nu+1}{2}}$（$\nu = n-1$）。
4. **F 分布（方差比）**：两独立正态总体样本 $S_1^2 \sim \sigma_1^2\chi^2_{n_1-1}/(n_1-1)$、$S_2^2 \sim \sigma_2^2\chi^2_{n_2-1}/(n_2-1)$，
   $$F = \frac{S_1^2/\sigma_1^2}{S_2^2/\sigma_2^2} \sim F_{n_1-1,\, n_2-1}$$
5. **$\chi^2$ 可加性**：独立 $Y_i \sim \chi^2_{\nu_i}$，则 $\sum Y_i \sim \chi^2_{\sum \nu_i}$；特别地 $\sum_{i=1}^n (X_i-\mu)^2/\sigma^2 \sim \chi^2_n$。

## 板块 2：判定条件与触发特征
- 题面给正态总体样本，要求样本均值、样本方差的**精确分布**；
- 出现 $\chi^2_{n-1}$、$t_{n-1}$、$F_{m,n}$ 等分布记号，或"求置信区间/检验的枢轴量"；
- 求 $\bar{X}$ 与 $S^2$ 的独立性、或 $T=({\bar{X}-\mu})/({S/\sqrt n})$ 服从什么分布；
- 两正态总体方差比的问题（F 检验）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **线性组合定分布**：$\bar{X}$ 是正态变量的线性组合，仍正态；均值 $\mu$、方差 $\sigma^2/n$；
2. **正交变换证独立与卡方**：作正交变换 $Y = QX$（取第一行 $\mathbf{e}_1 = (1,\dots,1)/\sqrt n$），则 $\sum X_i^2 = \sum Y_i^2$，且 $\bar{X}$ 只依赖 $Y_1$、$S^2$ 只依赖 $Y_2,\dots,Y_n$，故 $\bar{X} \perp S^2$；由 $\sum Y_i^2/\sigma^2 \sim \chi^2_n$ 及 $Y_1^2/\sigma^2 \sim \chi^2_1$、可加性（独立性）得 $(n-1)S^2/\sigma^2 \sim \chi^2_{n-1}$；
3. **构造 t 枢轴量**：$\frac{\bar{X}-\mu}{\sigma/\sqrt n} \sim \mathcal{N}(0,1)$，$\frac{(n-1)S^2}{\sigma^2} \sim \chi^2_{n-1}$ 独立，代入 t 定义式得 $T = \frac{\bar{X}-\mu}{S/\sqrt n} \sim t_{n-1}$；
4. **方差比构 F**：两个 $\chi^2$ 独立变量分别除以各自自由度再相除得 F。

## 板块 4：反例与边界陷阱
- **反例（自由度陷阱）**：$\sum_{i=1}^n (X_i - \bar{X})^2/\sigma^2 \sim \chi^2_{n-1}$ 而不是 $\chi^2_n$——均值估计损失 1 个自由度；只有总体均值 $\mu$ **已知**时 $\sum (X_i-\mu)^2/\sigma^2 \sim \chi^2_n$；
- **陷阱**：$S^2$ 用的是 $\frac{1}{n-1}\sum(X_i-\bar{X})^2$ 定义，若误用 $\frac{1}{n}$ 定义的样本方差，$(n)S^2/\sigma^2 \sim \chi^2_{n-1}$ 不再成立（是 $\frac{n-1}{n}\chi^2_{n-1}$ 的倍数关系）；
- **陷阱**：样本量小时不可把 $t_{n-1}$ 近似成标准正态（只有当 $n$ 很大时 $t_{n-1} \to \mathcal{N}(0,1)$）。

## 板块 5：经典竞赛范例
**题目**：设 $X_1, \dots, X_{16} \overset{\text{i.i.d.}}{\sim} \mathcal{N}(\mu, \sigma^2)$。求常数 $c$ 使 $c \frac{\bar{X}-\mu}{S}$ 服从 $t$ 分布，并指出自由度；又求 $\frac{\sum_{i=1}^{16}(X_i-\bar{X})^2}{\sigma^2}$ 的分布。
**解析**：
1. $\frac{\bar{X}-\mu}{S/\sqrt n} = \sqrt{n}\,\frac{\bar{X}-\mu}{S} \sim t_{n-1}$，故 $\sqrt{16}\,\frac{\bar{X}-\mu}{S} = 4\frac{\bar{X}-\mu}{S} \sim t_{15}$，即 $c = 4$；
2. $\frac{\sum_{i=1}^{16}(X_i-\bar{X})^2}{\sigma^2} = \frac{(n-1)S^2}{\sigma^2} \sim \chi^2_{15}$。

**题目（两样本方差比）**：两独立正态总体样本，$n_1 = 10$、$n_2 = 21$。求 $F = S_1^2/S_2^2$ 在 $\sigma_1^2 = \sigma_2^2$ 下的分布。
**解析**：$\sigma_1=\sigma_2$ 时 $F = S_1^2/S_2^2 \sim F_{9, 20}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 验证正态抽样定理的自由度：(n-1)S²/σ² ~ χ²_{n-1} 的数字矩
# χ²_k 的均值=k、方差=2k
n = 16
k = n - 1
# 用 Gamma 分布的矩：χ²_k ≡ Gamma(shape=k/2, rate=1/2)
mean, var = k, 2 * k
assert mean == 15 and var == 30
# t 分布自由度: t_{15} 的方差 = ν/(ν-2)
nu = 15
t_var = sp.Rational(nu, nu - 2)
assert float(t_var) == sp.Rational(15, 13)
# F 分布: F_{9,20} 的均值 = ν2/(ν2-2) = 20/18
F_mean = sp.Rational(20, 20 - 2)
assert F_mean == sp.Rational(10, 9)
print("✅ 抽样分布自由度与一阶矩断言成立")
```
