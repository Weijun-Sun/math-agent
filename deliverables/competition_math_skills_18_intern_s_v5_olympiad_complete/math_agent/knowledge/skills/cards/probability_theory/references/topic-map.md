# 概率论专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="events-conditioning"></a>
## 事件、条件概率与Bayes (`events-conditioning`)

- 识别：conditional、Bayes、total probability、independence、event
- 主线：定义事件→划分样本空间→条件化/全概率→Bayes反演
- 必查条件：条件事件概率非零；独立性必须证明或题设给出
- 独立校验：概率在[0,1]，分支互斥完备，后验归一化

<a id="discrete-laws"></a>
## 离散分布与计数模型 (`discrete-laws`)

- 识别：Bernoulli、binomial、geometric、Poisson、hypergeometric
- 主线：明确试验机制、支持集和参数化→写pmf→求目标
- 必查条件：是否放回、独立、成功概率是否恒定；几何分布起点约定
- 独立校验：pmf求和为1，均值方差与极端参数一致

<a id="continuous-laws"></a>
## 连续分布、密度与分位数 (`continuous-laws`)

- 识别：density、CDF、uniform、exponential、normal、gamma、beta
- 主线：先求CDF或归一化常数→积分目标区间→反解分位数
- 必查条件：密度非负且可积；连续变量单点概率为0
- 独立校验：CDF单调右连续、端点0/1、密度积分为1

<a id="joint-conditioning"></a>
## 联合、边缘、条件分布与独立性 (`joint-conditioning`)

- 识别：joint density、marginal、conditional density、covariance
- 主线：画支持域→积分/求和得边缘→除以边缘得条件→因子分解判独立
- 必查条件：条件密度分母正；支持域不能被矩形假设覆盖
- 独立校验：联合归一化、两边缘一致、条件分布积分为1

<a id="transformations"></a>
## 随机变量变换、和与次序统计量 (`transformations`)

- 识别：Jacobian、convolution、min/max、order statistic、sum of variables
- 主线：单调一维用CDF/密度换元；多维分区并用Jacobian；和用卷积
- 必查条件：变换一一对应或分支求和；Jacobian非零；支持域正确
- 独立校验：新密度归一化，反变换和支持边界复核

<a id="moments-transforms"></a>
## 期望、方差、协方差与变换 (`moments-transforms`)

- 识别：expectation、variance、MGF、characteristic function、PGF
- 主线：优先线性期望/LOTUS；独立时分解变换；由导数取矩
- 必查条件：矩或MGF存在；特征函数总存在；方差可加需零协方差
- 独立校验：方差非负，协方差矩阵半正定，变换在0处等于1

<a id="inequalities"></a>
## 概率不等式与集中界 (`inequalities`)

- 识别：Markov、Chebyshev、Jensen、Chernoff、Hoeffding
- 主线：识别非负/矩/独立有界条件→选界→优化自由参数
- 必查条件：每条界的非负性、独立性、矩存在和有界范围逐项核对
- 独立校验：界截断到[0,1]，阈值增大时不应恶化，等号/松弛来源清楚

<a id="limit-theorems"></a>
## 随机变量收敛、LLN与CLT (`limit-theorems`)

- 识别：in probability、a.s.、in distribution、law of large numbers、central limit
- 主线：先写标准化→识别收敛模式→核对独立同分布/矩条件→应用定理
- 必查条件：不同LLN/CLT版本条件不同；分布收敛不自动给矩收敛
- 独立校验：中心化尺度正确，极限CDF在连续点成立，量级为√n或n
