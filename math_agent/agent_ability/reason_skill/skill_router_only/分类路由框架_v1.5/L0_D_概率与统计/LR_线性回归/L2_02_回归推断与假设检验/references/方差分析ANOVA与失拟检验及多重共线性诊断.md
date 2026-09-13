# 方差分析ANOVA与失拟检验及多重共线性诊断

## 板块 1：核心定理与公式闭式
1. **单因素 ANOVA 平方和分解**：$N$ 个观测分 $k$ 组，组 $i$ 含 $n_i$ 个观测，总偏差可正交分解
   $$\underbrace{\sum_{i=1}^k\sum_{j=1}^{n_i} (Y_{ij} - \bar{Y}_{\cdot\cdot})^2}_{SST} = \underbrace{\sum_{i=1}^k n_i (\bar{Y}_{i\cdot} - \bar{Y}_{\cdot\cdot})^2}_{SSBetween} + \underbrace{\sum_{i=1}^k\sum_{j=1}^{n_i} (Y_{ij} - \bar{Y}_{i\cdot})^2}_{SSWithin}$$
   自由度 $N-1 = (k-1) + (N-k)$；$F = \frac{SSBetween/(k-1)}{SSWithin/(N-k)} \sim F_{k-1, N-k}$。交叉项为零依赖"组内残差和为零" $\sum_j (Y_{ij}-\bar{Y}_{i\cdot}) = 0$。
2. **失拟检验 (Lack of Fit)**：线性回归 $m(x) = \beta_0 + \beta_1 x$ 在 $k$ 个 $x$ 处各有 $n_i$ 次重复观测时，$SSE$ 分解为纯误差与失拟
   $$SSE_{linear} = \underbrace{\sum_i\sum_j (Y_{ij} - \bar{Y}_{i\cdot})^2}_{SS_{PE}} + \underbrace{\sum_i n_i (\bar{Y}_{i\cdot} - \hat{Y}_i)^2}_{SS_{LOF}}, \qquad F = \frac{SS_{LOF}/(k-2)}{SS_{PE}/(N-k)} \sim F_{k-2, N-k}$$
   自由度 $df_{PE} = N - k$，$df_{LOF} = (N-2) - (N-k) = k-2$。
3. **Cochran 定理**：若 $z \sim N_n(0, I)$，$Q_i = z^T A_i z$（$A_i$ 对称），且 $\sum_i A_i = I$、$\sum_i \mathrm{rank}(A_i) = n$，则 $Q_i \sim \chi^2_{\mathrm{rank}(A_i)}$ 且相互独立。平方和分解的独立卡方性即由此保证。
4. **多重共线性与 VIF**：$x_j$ 对其余自变量回归的 $R_j^2$，方差膨胀因子
   $$VIF_j = \frac{1}{1 - R_j^2}, \qquad \mathrm{Var}(\hat\beta_j) = \frac{\sigma^2}{(1-R_j^2)S_{jj}}$$
   $VIF_j > 10$ 提示严重共线性。整体 F 显著而单 t 全不显著是共线性的经典信号（t 检验的是边际贡献）。

## 板块 2：判定条件与触发特征
- 题面出现"单因素 ANOVA / SSBetween / SSWithin / F 分布"的分解与证明；
- 重复观测下检验线性模型是否充分（pure error / lack of fit / 失拟）；
- 证明二次型之和的独立卡方分解（Cochran 定理）；
- 讨论"整体 F 显著但单 t 都不显著"、VIF、中心化缓解共线性。

## 板块 3：标准推导/证明骨架 (CoT)
1. **分解平方和**：写 $Y_{ij} - \bar{Y}_{\cdot\cdot} = (\bar{Y}_{i\cdot} - \bar{Y}_{\cdot\cdot}) + (Y_{ij} - \bar{Y}_{i\cdot})$，平方求和，交叉项 $2\sum_i \sum_j (\bar{Y}_{i\cdot} - \bar{Y}_{\cdot\cdot})(Y_{ij} - \bar{Y}_{i\cdot}) = 0$（因 $\sum_j (Y_{ij} - \bar{Y}_{i\cdot}) = 0$）；
2. **数自由度**：$df_{SST} = N-1$，$df_{SSB} = k-1$，$df_{SSW} = N-k$，三者满足加法关系；
3. **卡方/F 论证**：正态同方差下 $SSW/\sigma^2 \sim \chi^2_{N-k}$ 且与 $SSB$ 独立（Cochran），$F = MSB/MSW \sim F_{k-1,N-k}$；
4. **失拟**：把 $SSE_{linear}$ 再拆为 $SS_{PE} + SS_{LOF}$，$F = MS_{LOF}/MS_{PE} \sim F_{k-2,N-k}$，前提是线性模型 + 每组独立同分布重复；
5. **共线性**：整体 F 显著而单 t 不显著 → 算 VIF 确认，中心化、删相关变量或岭回归处理，不要凭单 t 直接删整组。

## 板块 4：反例与边界陷阱
- **反例（失拟自由度）**：$k=5$ 个 $x$ 处重复观测，$df_{LOF} = (N-2)-(N-k) = k-2 = 3$，不是 $k-1$；纯误差 $df_{PE} = N-k$。若只有 1 个 $x$ 有重复（其余 $n_i=1$），则 $SS_{PE}$ 自由度为 0，失拟检验无法进行；
- **陷阱**：ANOVA 交叉项为零依赖组内残差和为零；Cochran 定理必须先证 $\sum A_i = I$ 再证投影直和，顺序不能反；
- **陷阱**：多重共线性场景把"整体显著、单个不显著"误判为"模型没用"或直接删变量——正确做法是偏 F 联合检验（LR03）或 VIF 诊断。

## 板块 5：经典竞赛范例
**题目（单因素 ANOVA）**：三组数据，$N = 15$，$k = 3$，$SSBetween = 120$，$SSWithin = 60$。求 F 统计量。
**破局证明**：
1. $df_{SSB} = 2$，$df_{SSW} = 12$；$MSB = 120/2 = 60$，$MSW = 60/12 = 5$；
2. $F = 60/5 = 12 \sim F_{2,12}$。

**题目（失拟检验）**：$k = 4$ 个 $x$ 处各有 $n_i = 10$ 次重复（$N = 40$），线性拟合 $SS_{LOF} = 1.0933$，$SS_{PE} = 16.6667$。检验线性模型是否充分。
**破局证明**：
1. $df_{LOF} = k-2 = 2$，$df_{PE} = N-k = 36$；
2. $MS_{LOF} = 1.0933/2 = 0.54665$，$MS_{PE} = 16.6667/36 = 0.46296$；
3. $F = 0.54665/0.46296 = 1.181$，查 $F_{0.05}(2,36) = 3.259$，$1.181 < 3.259$ → 不拒绝，线性模型充分。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 单因素 ANOVA: 三组数据
g1 = [2, 3, 2, 4]; g2 = [6, 5, 7, 6]; g3 = [10, 9, 11, 10]
groups = [g1, g2, g3]
k = 3; N = sum(len(g) for g in groups)
allv = [x for g in groups for x in g]
mean_all = sp.Rational(sum(allv), N)
SSB = sum(len(g) * (sp.Rational(sum(g), len(g)) - mean_all)**2 for g in groups)
SSW = sum(sum((x - sp.Rational(sum(g), len(g)))**2 for x in g) for g in groups)
SST = sum((x - mean_all)**2 for x in allv)
assert sp.simplify(SST - (SSB + SSW)) == 0     # SST = SSB + SSW
F = sp.simplify((SSB/(k-1)) / (SSW/(N-k)))
assert F == sp.Rational(211, 3)              # F = 211/3 ≈ 70.33, ~F_{2,9}
# 失拟检验自由度
k2, N2 = 4, 40
df_PE, df_LOF = N2 - k2, k2 - 2
assert (df_PE, df_LOF) == (36, 2)
print("✅ ANOVA 分解与失拟自由度断言成立: F=%.2f" % float(F))
```
