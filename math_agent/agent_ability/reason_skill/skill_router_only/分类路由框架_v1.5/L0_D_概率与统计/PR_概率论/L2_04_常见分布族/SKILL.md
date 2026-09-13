# 常见分布族调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`PR_概率论`
- **二级子域名称**：`常见分布族`
- **教材对应单元**：`常见分布族（离散族与连续族）`
- **核心关键词**：伯努利, 二项分布, 泊松分布, 几何分布, 负二项分布, 均匀分布, 指数分布, 正态分布, 伽马分布, 贝塔分布, 无记忆性, 正态线性组合

## 二、基础通法清单 (Base Methods)
- **离散分布族判别与参数识别（Bernoulli/Binomial/Poisson/Geometric/NB）**
- **连续分布族判别与参数识别（Uniform/Exponential/Normal/Gamma/Beta）**
- **无记忆性应用（P(X>s+t|X>s)=P(X>t) 判几何/指数）**
- **分布族参数与矩计算（PMF/PGF/CDF/MGF 求均值方差）**
- **正态分布的线性组合稳定性（独立正态和的均值和方差叠加）**
- **极限关系与近似（Poisson≈Binomial 大 n 小 p、指数/Gamma 特例）**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 几何分布两种定义（首成所需试验次数 / 首成前失败次数）计数起点不同，期望分别为 $1/p$ 与 $(1-p)/p$，需看清题面；
- 泊松分布 $P(X=k)=e^{-\lambda}\lambda^k/k!$ 的方差等于均值 $\lambda$，不要把标准差写成 $\lambda$；
- 指数分布 $E(X)=\tfrac{1}{\lambda}$，其无记忆性要求 $s,t\ge 0$，参数是速率 $\lambda$ 而非均值；
- 正态 $X\sim N(\mu,\sigma^2)$ 中 $\sigma^2$ 是方差，$\sigma$ 是标准差，标准化 $Z=(X-\mu)/\sigma$ 用 $\sigma$ 而非 $\sigma^2$；
- 伽马分布的形状参数 $\alpha$ 与尺度参数 $\beta$ 两种参数化约定（$\Gamma(\alpha,\beta)$ vs $\Gamma(\alpha, \theta)$）不能混用，均值 $\alpha\beta$ 与 $\alpha\theta$ 对应关系要分清；
- 贝塔分布均值 $\tfrac{\alpha}{\alpha+\beta}$ 只在 $\alpha,\beta>0$ 时成立，勿把支撑误当 $[0,\infty)$。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`离散分布族判定与概率计算.md`](references/离散分布族判定与概率计算.md) | Bernoulli/Binomial/Poisson/Geometric/NB 参数识别与概率求和 | 独立重复试验、次品率、到达计数、首次成功、负二项第 r 次成功 |
| [`连续分布族与无记忆性应用.md`](references/连续分布族与无记忆性应用.md) | Uniform/Exponential/Normal/Gamma/Beta 参数识别与无记忆性 | 均匀区间、寿命与等待、正态对称区间、Gamma/Beta 参数化 |
| [`分布族参数矩计算与正态线性组合.md`](references/分布族参数矩计算与正态线性组合.md) | 均值方差矩计算、正态独立和/差/线性组合、正态近似 | E[X] Var[X]、独立正态和、3σ 区间、大数近似、矩母函数求矩 |


## 三、实战技能卡列表 (References)
- [分布族参数矩计算与正态线性组合](references/分布族参数矩计算与正态线性组合.md)
- [常见分布族核心定理与标准化推导](references/常见分布族核心定理与标准化推导.md)
- [离散分布族判定与概率计算](references/离散分布族判定与概率计算.md)
- [连续分布族与无记忆性应用](references/连续分布族与无记忆性应用.md)
