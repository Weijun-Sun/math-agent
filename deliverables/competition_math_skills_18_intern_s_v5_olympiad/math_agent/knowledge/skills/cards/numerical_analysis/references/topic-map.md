# 数值分析专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="error-conditioning"></a>
## 误差、稳定性与条件数 (`error-conditioning`)

- 识别：截断/舍入误差、有效数字、病态、condition number、backward error
- 主线：区分数据误差与算法误差；先估条件数，再做前向/后向误差分析
- 必查条件：范数、精度模型和扰动方式必须固定；相对误差的分母不能为零
- 独立校验：缩放量纲、上界非负、误差随精度或步长变化趋势合理

<a id="nonlinear-roots"></a>
## 非线性方程与迭代 (`nonlinear-roots`)

- 识别：二分、Newton、割线、不动点、收敛阶
- 主线：隔离根；选保区间法或局部快速法；推导误差递推并给停止准则
- 必查条件：二分需连续和异号；Newton需导数信息及局部初值条件；压缩迭代需映入自身且L<1
- 独立校验：残差、步长和误差估计同时检查，迭代值不得越出已证安全区

<a id="interpolation"></a>
## 插值、多项式与样条 (`interpolation`)

- 识别：Lagrange、Newton差商、Hermite、spline、插值余项
- 主线：按节点与导数信息选形式；计算多项式并用余项界控制误差
- 必查条件：节点互异；Hermite重数与数据匹配；样条边界条件明确
- 独立校验：逐节点回代，次数不超界，余项含正确阶导数与节点积

<a id="approximation"></a>
## 最小二乘与一致逼近 (`approximation`)

- 识别：正交多项式、least squares、best approximation、Chebyshev
- 主线：投影到基空间或使用交错条件；解正规方程并评估误差
- 必查条件：内积正定、基线性无关；一致最佳逼近需满足相应交错条件
- 独立校验：残差与逼近空间正交，Gram矩阵对称正定或说明退化

<a id="quadrature"></a>
## 数值微分与求积 (`quadrature`)

- 识别：Newton-Cotes、梯形、Simpson、Gauss、Romberg、差分公式
- 主线：由插值/矩匹配推导权重；给代数精度、余项和复合误差
- 必查条件：被积函数具有余项所需光滑性；复合公式网格与步数满足规则
- 独立校验：对低次多项式做精确性测试，权重和应等于区间长度

<a id="linear-systems"></a>
## 线性方程组数值解 (`linear-systems`)

- 识别：Gaussian elimination、LU、Cholesky、Jacobi、Gauss-Seidel、迭代收敛
- 主线：直接法做主元/分解；迭代法写迭代矩阵并判谱半径
- 必查条件：Cholesky需Hermitian正定；无主元消元需主子式条件；迭代收敛以ρ(B)<1为准
- 独立校验：回代残差、分解重构和条件数；不以小残差自动推出小前向误差

<a id="eigenvalues"></a>
## 特征值与矩阵分解 (`eigenvalues`)

- 识别：power method、inverse iteration、QR、Gershgorin、Rayleigh quotient
- 主线：先定位谱，再选幂法/逆迭代/QR；给收敛比和归一化
- 必查条件：幂法需主特征值模严格占优且初向量分量非零；对称情形再用变分结论
- 独立校验：检查Av-λv残差、向量范数及迹/行列式谱不变量

<a id="ode-numerics"></a>
## 常微分方程数值方法 (`ode-numerics`)

- 识别：Euler、Runge-Kutta、multistep、local truncation、absolute stability
- 主线：写离散格式；判一致性、零稳定性与绝对稳定域；给全局误差阶
- 必查条件：存在唯一解与所需光滑性；多步法收敛需一致性加零稳定性
- 独立校验：代入测试方程y'=λy，检查h→0、初值和阶数条件
