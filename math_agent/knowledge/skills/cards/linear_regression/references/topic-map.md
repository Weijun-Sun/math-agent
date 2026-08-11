# 线性回归专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="simple-ols"></a>
## 一元线性回归与最小二乘 (`simple-ols`)

- 识别：slope、intercept、simple regression、correlation、Sxx/Sxy
- 主线：中心化x,y→b1=Sxy/Sxx→b0=ybar-b1xbar→分解SST
- 必查条件：Sxx>0；误差均值零给无偏，正态性只为精确小样本推断
- 独立校验：残差和及x加权残差和为0，拟合线过样本均值点

<a id="matrix-ols"></a>
## 多元线性模型与矩阵最小二乘 (`matrix-ols`)

- 识别：design matrix、normal equations、hat matrix、rank
- 主线：写y=Xβ+ε→判断秩→解正规方程/广义逆→投影分解
- 必查条件：唯一OLS需X满列秩；秩亏时只可估函数与最小范数约定分清
- 独立校验：X' e=0、H²=H=H'、拟合值在col(X)

<a id="coefficient-inference"></a>
## 回归系数检验与置信区间 (`coefficient-inference`)

- 识别：standard error、t test、confidence interval、contrast
- 主线：估σ²→算(X'X)^{-1}→构造t/F统计量→给自由度
- 必查条件：精确t/F需正态同方差独立误差；渐近稳健版本条件不同
- 独立校验：标准误非负、自由度n-rank(X)、t²与单参数F一致

<a id="anova-models"></a>
## ANOVA、嵌套模型与模型选择 (`anova-models`)

- 识别：ANOVA table、partial F、nested models、AIC/BIC、adjusted R2
- 主线：按投影分解平方和→比较RSS差与自由度→校准F；信息准则按同一likelihood
- 必查条件：F检验模型必须嵌套且误差假设一致；顺序平方和依列进入顺序
- 独立校验：SST=SSR+SSE（含截距情形），df相加，总/部分F关系正确

<a id="prediction"></a>
## 均值响应与新观测预测 (`prediction`)

- 识别：confidence band、prediction interval、new observation
- 主线：x0'βhat为中心→区分均值响应方差与新观测额外σ²→构造区间
- 必查条件：x0编码与设计矩阵一致；外推风险单独说明
- 独立校验：预测区间不窄于同点均值置信区间

<a id="diagnostics"></a>
## 残差、异常点、杠杆与影响 (`diagnostics`)

- 识别：studentized residual、leverage、Cook distance、influence
- 主线：算H对角元→内部/外部学生化残差→Cook/DFFITS→联合解释
- 必查条件：大残差、杠杆和影响是不同概念；阈值仅为筛查
- 独立校验：0≤h_ii≤1且Σh_ii=p，删除点公式与重拟合复核

<a id="heteroskedasticity"></a>
## WLS、GLS与稳健协方差 (`heteroskedasticity`)

- 识别：heteroskedastic、weighted least squares、GLS、sandwich、HC
- 主线：给定Σ时白化→GLS；仅异方差未知时OLS系数配sandwich协方差
- 必查条件：权重通常为误差方差倒数；稳健SE需要相应大样本条件
- 独立校验：Σ正定，变换后误差协方差为标量I，权重尺度不改变系数

<a id="specification"></a>
## 共线性、变量编码与模型设定 (`specification`)

- 识别：multicollinearity、VIF、dummy variable、interaction、transformation
- 主线：检查秩/条件数→处理基准水平→层级原则加入交互→残差图诊断函数形式
- 必查条件：虚拟变量避免完全共线；变换后的解释尺度需还原
- 独立校验：设计矩阵列数与秩，预测在编码变换前后一致
