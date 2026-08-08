# 偏微分方程专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="first-order"></a>
## 一阶PDE与特征线 (`first-order`)

- 识别：first-order PDE、characteristic curves、transport、Hamilton-Jacobi
- 主线：写特征ODE系统→沿特征求u→由初始流形反解参数→检查交叉/冲击
- 必查条件：初始曲线非特征以保证局部唯一；非线性方程光滑解可能有限时破裂
- 独立校验：候选解代回PDE与初始数据，特征Jacobian不为0

<a id="classification"></a>
## 二阶PDE分类与标准形 (`classification`)

- 识别：elliptic、parabolic、hyperbolic、discriminant、canonical form
- 主线：提取主部矩阵→用判别式/特征值分类→线性变换消混合项
- 必查条件：分类逐点进行；低阶项不决定主类型；变量系数可能改变类型
- 独立校验：变换Jacobian非零，主部惯性指数保持

<a id="elliptic"></a>
## Laplace/Poisson方程与椭圆边值 (`elliptic`)

- 识别：Laplace equation、Poisson equation、Dirichlet、Neumann、harmonic
- 主线：选择平均值/最大原理、分离变量、Green函数或能量法；处理兼容性
- 必查条件：域正则性、边界条件类型；纯Neumann需源项与边界通量兼容且解差常数
- 独立校验：边界值、调和性/源项、积分兼容条件

<a id="heat"></a>
## 热方程与抛物型初边值问题 (`heat`)

- 识别：heat equation、diffusion、initial-boundary、maximum principle
- 主线：空间特征函数展开→时间指数衰减→按初值求系数；或用热核卷积
- 必查条件：边界条件确定空间算子谱；初边数据相容性影响经典解正则性
- 独立校验：t=0恢复初值，边界恒满足，能量随时间不增

<a id="wave"></a>
## 波动方程与双曲型问题 (`wave`)

- 识别：wave equation、d'Alembert、finite propagation、energy
- 主线：一维用d'Alembert/反射；有界域用特征展开；能量法证唯一性
- 必查条件：需要位移和速度两组初值；边界/初值相容；波速正
- 独立校验：t=0同时恢复u和u_t，传播速度与能量守恒

<a id="separation"></a>
## 分离变量、Fourier与特征函数 (`separation`)

- 识别：separation of variables、Fourier series、eigenfunction expansion
- 主线：假设乘积→分离常数→解Sturm-Liouville→按正交性展开数据
- 必查条件：边界算子自伴或有完备特征系；数据满足相应展开收敛条件
- 独立校验：每个模态满足PDE和边界，系数重构初值

<a id="green-fundamental"></a>
## Green函数与基本解 (`green-fundamental`)

- 识别：Green function、fundamental solution、delta source
- 主线：先满足算子作用给δ→加入齐次修正满足边界→积分表示
- 必查条件：边界条件、算子自伴性和奇点归一化常数明确
- 独立校验：远离源点满足齐次方程，跨源积分给正确单位质量，边界为零/指定值

<a id="principles-weak"></a>
## 最大原理、能量法与弱解 (`principles-weak`)

- 识别：maximum principle、energy estimate、weak solution、Sobolev
- 主线：用乘测试函数并分部积分得到弱式/能量估计；由符号控制唯一性
- 必查条件：边界项处理、函数空间和正则性明确；Lax-Milgram需连续且强制双线性型
- 独立校验：能量非负，测试函数空间与边界条件匹配，弱式可由光滑解恢复
