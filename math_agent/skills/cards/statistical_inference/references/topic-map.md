# 统计推断专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="sampling-sufficiency"></a>
## 抽样分布、充分性与完备性 (`sampling-sufficiency`)

- 识别：sufficient、complete statistic、factorization、ancillary
- 主线：写联合密度/pmf→因子分解找统计量→按定义判充分/完备
- 必查条件：支撑集是否依参数决定因子分解形式；完备性要求对所有参数
- 独立校验：统计量分布可复算，条件分布不含参数

<a id="point-estimation"></a>
## 矩估计与最大似然 (`point-estimation`)

- 识别：method of moments、maximum likelihood、score
- 主线：写参数空间和likelihood→取log→求内部临界点并检查边界/不可微点
- 必查条件：样本机制与支撑集正确；MLE在重参数下不变但需处理多值
- 独立校验：候选在参数空间，比较边界似然，score期望条件核对

<a id="estimator-quality"></a>
## 无偏、一致、有效与风险 (`estimator-quality`)

- 识别：unbiased、MSE、consistent、efficient、UMVU、Fisher information
- 主线：算偏差/方差/MSE→用LLN或概率界证一致→用信息界或充分完备统计量判最优
- 必查条件：Cramér-Rao正则性、参数可微性和支撑独立；Lehmann-Scheffé需完全充分
- 独立校验：MSE=Var+bias²，极限和参数范围一致

<a id="confidence-intervals"></a>
## 枢轴量与置信区间 (`confidence-intervals`)

- 识别：confidence interval、pivot、coverage、sample size
- 主线：构造分布不含参数的枢轴量→写概率事件→按参数单调性反解
- 必查条件：区分已知/未知方差、单侧/双侧及精确/渐近区间
- 独立校验：端点顺序、置信水平、尺度和覆盖事件方向

<a id="hypothesis-tests"></a>
## 经典检验、p值与错误概率 (`hypothesis-tests`)

- 识别：null/alternative、p-value、type I/II、power、critical region
- 主线：定H0/H1→选统计量和拒绝域→校准size→算p值/功效
- 必查条件：单侧双侧事前确定；复合H0的size取上确界；p值不是H0概率
- 独立校验：拒绝域方向与备择一致，H0下错误率≤α

<a id="np-lrt"></a>
## Neyman-Pearson与似然比检验 (`np-lrt`)

- 识别：most powerful、likelihood ratio、UMP、GLRT
- 主线：简单对简单按LR排序；复合问题找单调似然比或构造广义LR
- 必查条件：NP仅直接给简单假设；随机化用于离散边界精确size
- 独立校验：阈值由H0分布校准，LR方向不倒置

<a id="asymptotics"></a>
## 渐近分布与大样本推断 (`asymptotics`)

- 识别：asymptotic normal、delta method、Wald、score test
- 主线：确定一致估计→Taylor/CLT→Delta/Slutsky→标准化统计量
- 必查条件：可识别、真值内点、信息正定与正则性；边界/奇异模型另论
- 独立校验：√n尺度、信息矩阵方向和自由度正确

<a id="bayesian"></a>
## Bayesian参数推断 (`bayesian`)

- 识别：prior、posterior、conjugate、Bayes estimator、credible interval
- 主线：prior×likelihood→识别核并归一化→按损失取后验决策→预测积分
- 必查条件：先验必须适当或证明后验适当；可信区间不等同频率覆盖
- 独立校验：后验归一、超参数更新、后验预测积分为1
