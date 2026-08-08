# 数学分析专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="real-sequences"></a>
## 实数完备性、数列与上下极限 (`real-sequences`)

- 识别：supremum、Cauchy sequence、limsup、Bolzano-Weierstrass
- 主线：按ε-N或单调有界/子列/上确界证明→处理limsup/liminf
- 必查条件：所在空间完备；单调有界方向和界存在
- 独立校验：子列极限、上/下界和典型振荡序列

<a id="limits-continuity"></a>
## 函数极限、连续与一致连续 (`limits-continuity`)

- 识别：epsilon-delta、continuity、uniform continuity、Heine
- 主线：先定定义域与聚点→ε-δ/序列判据→紧致上用Heine-Cantor
- 必查条件：单点连续与一致连续量词顺序不同；复合/逆函数需额外条件
- 独立校验：左右极限、端点、趋无穷和反例序列

<a id="differentiation"></a>
## 导数、中值定理与Taylor (`differentiation`)

- 识别：derivative、mean value theorem、Taylor、monotonicity、extremum
- 主线：验证连续/可微区间→选Rolle/Lagrange/Cauchy→Taylor余项→符号或界
- 必查条件：闭区间连续、开区间可微；Taylor余项所需高阶正则性
- 独立校验：端点、等号点、余项阶和导数回代

<a id="riemann-integration"></a>
## Riemann与Riemann-Stieltjes积分 (`riemann-integration`)

- 识别：Riemann integrable、Darboux、bounded variation、Stieltjes
- 主线：用上下和/振幅判可积→分割逼近→分部积分或变量代换
- 必查条件：Riemann可积函数有界；Stieltjes积分对f连续、α单调/BV等版本
- 独立校验：上下和差、跳点贡献、常数与阶梯积分子

<a id="improper-parameter"></a>
## 反常积分与含参积分 (`improper-parameter`)

- 识别：improper integral、uniform convergence in parameter、differentiate under integral
- 主线：拆奇点/无穷端→比较/Dirichlet/Abel→建立参数上一致控制→换序
- 必查条件：每个端点独立收敛；换微分/积分需统一控制或相应定理
- 独立校验：绝对/条件收敛区分，参数边界和主值不混淆

<a id="numeric-series"></a>
## 数项级数与收敛判别 (`numeric-series`)

- 识别：series、ratio/root test、comparison、alternating、absolute
- 主线：先检验通项→正项用比较/比根/积分→一般项判绝对或Dirichlet/Abel
- 必查条件：比值/根判别极限为1时无结论；交错误差需单调趋零
- 独立校验：部分和、尾项界、边界参数逐点单独判

<a id="function-series"></a>
## 函数列/级数与一致收敛 (`function-series`)

- 识别：uniform convergence、Weierstrass M-test、termwise derivative/integral
- 主线：用sup范数/Cauchy准则/M-test→再验证换极限、积分、求导条件
- 必查条件：一致极限保连续；逐项求导需导数级数一致收敛并一点收敛等条件
- 独立校验：构造移动点x_n测试非一致，端点和紧子集分开

<a id="multivariable"></a>
## 多元微分、隐函数与极值 (`multivariable`)

- 识别：Jacobian、differentiable、implicit function、Lagrange multiplier、Hessian
- 主线：先证全微分→链式/Jacobian→秩条件用隐/逆函数→Hessian或约束二阶判别
- 必查条件：偏导存在不必可微；隐函数所需子Jacobian可逆；Lagrange需约束梯度独立
- 独立校验：方向导数线性、梯度/Hessian维度、候选含边界与退化点

<a id="multiple-integrals"></a>
## 多重、曲线与曲面积分 (`multiple-integrals`)

- 识别：double integral、change of variables、Green/Gauss/Stokes、surface integral
- 主线：画区域→选坐标与Jacobian→定向→必要时用Green/Gauss/Stokes降维
- 必查条件：变换一一对应或按重数处理；定向和边界光滑性；奇点另拆
- 独立校验：Jacobian绝对值、区域边界、量纲和对称性

<a id="metric-compactness"></a>
## 度量空间、紧致与连通基础 (`metric-compactness`)

- 识别：metric space、compact、complete、connected、equicontinuous
- 主线：按开覆盖/序列紧致/全有界+完备选择；连续像和分离论证
- 必查条件：有限维欧氏空间等价性质不能无条件推广；空间类型明确
- 独立校验：闭有界反例、Cauchy极限是否留在空间
