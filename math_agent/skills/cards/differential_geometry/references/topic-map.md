# 微分几何专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="curves"></a>
## 正则曲线与Frenet标架 (`curves`)

- 识别：arc length、curvature、torsion、Frenet、曲率挠率
- 主线：检查正则性→弧长参数化→计算T,N,B,κ,τ→处理零曲率点
- 必查条件：速度非零；Frenet标架通常需κ>0并有足够光滑性
- 独立校验：标架正交归一，Frenet方程和参数变换不变量一致

<a id="surfaces"></a>
## 正则曲面与基本形式 (`surfaces`)

- 识别：surface patch、first/second fundamental form、shape operator
- 主线：验证参数片秩2；算g_ij、法向和h_ij；由形算子读曲率
- 必查条件：参数化正则、定向选择明确；坐标基与正交基不混用
- 独立校验：I正定，形算子自伴，换参数后K和H保持不变

<a id="curvature"></a>
## Gauss与平均曲率 (`curvature`)

- 识别：Gaussian curvature、principal curvature、minimal surface
- 主线：由det(g^{-1}h)、trace(g^{-1}h)计算；必要时用Gauss方程
- 必查条件：采用的H是半迹或迹必须声明；单位法向改变H符号但不改K
- 独立校验：平面K=0、球面K=1/R²、圆柱一主曲率为0

<a id="manifolds"></a>
## 流形、坐标与切空间 (`manifolds`)

- 识别：chart、atlas、tangent map、submanifold、regular value
- 主线：确认维数和图册兼容；用曲线/导子或核像描述切空间；算微分秩
- 必查条件：坐标转换光滑；正则值/常秩定理的秩条件在相关点成立
- 独立校验：维数公式、坐标变换链式法则及切向量约束微分

<a id="forms"></a>
## 微分形式与外微分 (`forms`)

- 识别：wedge、differential form、exterior derivative、pullback
- 主线：按次数和反对称性计算楔积；用d²=0和拉回与d交换
- 必查条件：定向、次数与符号约定清楚；积分形式次数等于流形维数
- 独立校验：d²=0、楔积符号(-1)^{pq}、拉回维数匹配

<a id="stokes"></a>
## 流形上的Stokes定理 (`stokes`)

- 识别：boundary orientation、Stokes、Green、divergence theorem
- 主线：确定边界诱导定向；把积分写为∫_M dω=∫_∂M ω
- 必查条件：定向光滑流形、适当紧支撑或紧致性，ω次数为dimM-1
- 独立校验：低维退化为微积分基本定理；翻转定向两边同时变号

<a id="geodesics"></a>
## 联络与测地线 (`geodesics`)

- 识别：Christoffel、covariant derivative、parallel transport、geodesic
- 主线：由度量求Christoffel；写协变导数/测地线方程；利用守恒量降阶
- 必查条件：Levi-Civita联络需度量相容且无挠；坐标Christoffel不是张量
- 独立校验：欧氏直角坐标Christoffel为0，速度范数沿仿射测地线恒定

<a id="riemann-curvature"></a>
## Riemann曲率与整体几何 (`riemann-curvature`)

- 识别：Riemann tensor、sectional curvature、Ricci、Gauss-Bonnet
- 主线：明确符号约定；由联络交换子算曲率；收缩得Ricci/标量曲率
- 必查条件：曲率张量符号有两种常见约定；Gauss-Bonnet需定向紧致曲面并处理边界项
- 独立校验：曲率对称性/Bianchi恒等式，常曲率模型结果匹配
