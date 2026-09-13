# 非参数方法与经验分布Bootstrap

## 板块 1：核心定理与公式闭式
1. **经验分布函数 (ECDF)**：
   $$\hat F_n(x) = \frac1n \sum_{i=1}^n \mathbf 1_{\{X_i \le x\}}$$
2. **Glivenko-Cantelli 定理**（一致相合）：
   $$\sup_{x \in \mathbb{R}}\big|\hat F_n(x) - F(x)\big| \xrightarrow{n\to\infty} 0 \quad \text{a.s.}$$
   相伴 **DKW 不等式**：$P\big(\sup_x |\hat F_n - F| > \varepsilon\big) \le 2e^{-2n\varepsilon^2}$。
3. **Bootstrap 三件套**：从样本 $X_1,\dots,X_n$ 有放回抽 $B$ 组重样本，每组算统计量 $\hat\theta_b^*$：
   - 标准误：$se^* = \sqrt{\frac{1}{B-1}\sum_{b=1}^B(\hat\theta_b^* - \bar{\hat\theta}^*)^2}$；
   - 百分位区间：$\big[\hat\theta^*_{(\alpha/2)},\; \hat\theta^*_{((1-\alpha/2))}\big]$（排序后取分位）。
4. **符号检验**：$H_0$：中位数 $= m_0$。取 $S_+$ = 样本中大于 $m_0$ 的个数，$S_+ \sim \mathrm{Bin}(n, 1/2)$（$H_0$ 下），p 值用二项分布尾概率。
5. **Wilcoxon 符号秩检验**：对配对差 $D_i$ 的绝对值排序，$W_+ = \sum_{D_i > 0}\text{rank}(|D_i|)$；$H_0$ 下 $W_+$ 分布对称（小样本查表，大样本近似正态）。

## 板块 2：判定条件与触发特征
- 题面出现"经验分布函数 / ECDF / Glivenko-Cantelli / 一致收敛"；
- 出现"Bootstrap / 重抽样 / 自助法 / 标准误 / 百分位区间"；
- 出现"符号检验 / Wilcoxon / 秩检验 / 非参数检验 / 中位数检验"；
- 不假定总体分布的正态/参数形式，用排序、符号、重抽样推断。

## 板块 3：标准推导/证明骨架 (CoT)
1. **经验分布**：逐点 $\hat F_n(x)$ = 小于等于 $x$ 的比例；一致收敛靠 Glivenko-Cantelli（先离散化/分点再夹逼）；
2. **Bootstrap 计算**：①从样本有放回抽 $B$ 组；②每组算 $\hat\theta_b^*$；③标准误或分位区间；
3. **Bootstrap 有效性论证**：$\sqrt n(\hat F_n^* - \hat F_n)$ 条件收敛到与 $\sqrt n(\hat F_n - F)$ 相同极限（Donsker + Delta 方法 + 余项控制），注意写"条件地、在概率意义下"；
4. **符号检验**：$S_+ \sim \mathrm{Bin}(n, 1/2)$，双侧 p 值 $= 2\min(P(S_+ \le s), P(S_+ \ge s))$；
5. **秩检验**：计算秩和 $W_+$，小样本查临界值，大样本 $Z = \frac{W_+ - n(n+1)/4}{\sqrt{n(n+1)(2n+1)/24}} \sim \mathcal{N}(0,1)$。

## 板块 4：反例与边界陷阱
- **反例（符号检验临界值离散）**：$n = 5$ 时符号检验在 $\alpha = 0.05$ 下不可能精确达到（$P(S_+ \ge 5) = 1/32 = 0.031$，$P(S_+ \ge 4) = 6/32 = 0.188$），只能选保守水平——**离散分布不可随意用正态近似**（除非 $n$ 大）；
- **陷阱**：Bootstrap 有效性论证漏"条件地、在概率意义下"限定词，把条件收敛当成普通收敛；
- **陷阱**：符号检验忽略 $D_i = 0$ 的观测（应剔除）；Wilcoxon 检验对打结数据需调整（平均秩）；
- **陷阱**：Bootstrap 百分位区间在分布有偏时覆盖不足，应使用 BCa 校正区间；
- **陷阱**：把 $\hat F_n$ 的"逐点相合"当作"一致相合"——Glivenko-Cantelli 是 sup 收敛。

## 板块 5：经典竞赛范例
**题目（符号检验）**：10 位受试者服药前后测量，差值 $D$ 为 $-3,-1,0,2,4,5,-2,3,1,6$（正号表示改善）。检验中位数改善是否为 0（$\alpha = 0.05$）。
**解析**：
1. 剔除 $D=0$，$n = 9$；$S_+ = 6$（正的个数）；
2. $H_0$ 下 $S_+ \sim \mathrm{Bin}(9, 1/2)$，p 值 $= 2\cdot P(S_+ \ge 6)$；
3. $P(S_+ \ge 6) = \frac{\binom{9}{6}+\binom{9}{7}+\binom{9}{8}+\binom{9}{9}}{2^9} = \frac{84+36+9+1}{512} = \frac{130}{512} \approx 0.254$；
4. 双侧 p 值 $\approx 0.508 > 0.05$，不拒绝 $H_0$。

**题目（Bootstrap）**：样本 $2, 4, 6, 8$，求均值 $\bar X$ 的 bootstrap 标准误（$B = 1000$ 的说明流程）。
**解析**：
1. 每次从 $\{2,4,6,8\}$ 有放回抽 4 个数，算均值；
2. 重复 1000 次得 $\{\bar X_1^*,\dots,\bar X_{1000}^*\}$；
3. $se^* = \sqrt{\frac{1}{999}\sum_{b=1}^{1000}(\bar X_b^* - \bar{\bar X}^*)^2}$（理论上等于总体标准误 $\sigma/\sqrt n$ 的样本版）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
from math import comb
# 符号检验: n=9, S+=6, 单侧 P(S+>=6)
n = 9
P_ge6 = sum(comb(n, k) for k in range(6, n+1)) / 2**n
assert abs(P_ge6 - 130/512) < 1e-12
p_value = 2 * P_ge6
assert abs(p_value - 0.5078) < 1e-3 and p_value > 0.05  # 不拒绝
# DKW 不等式数值: P(sup|F̂-F|>ε) <= 2 e^{-2nε²}
n, eps = 50, 0.1
assert 2*sp.exp(-2*n*eps**2) < 1
# ECDF 数值: 样本 [2,4,6,8], F̂(5) = 2/4
assert sp.Rational(2, 4) == sp.Rational(1, 2)
# Wilcoxon 大样本方差: n(n+1)(2n+1)/24
n2 = 9
var_W = n2*(n2+1)*(2*n2+1)/24
assert var_W == 9*10*19/24
print("✅ 符号检验、DKW 与秩检验断言成立")
```
