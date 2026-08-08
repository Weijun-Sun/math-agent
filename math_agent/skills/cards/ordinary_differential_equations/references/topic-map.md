# 常微分方程专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="existence-uniqueness"></a>
## 初值问题存在唯一性 (`existence-uniqueness`)

- 识别：existence、uniqueness、Picard、Lipschitz、maximal interval
- 主线：化为一阶系统→检查连续/Lipschitz→给局部解与最大延拓区间
- 必查条件：f对变量连续给存在；对y局部Lipschitz给局部唯一；全局还需增长控制
- 独立校验：候选解满足方程与初值，奇点/爆破解释最大区间

<a id="first-order"></a>
## 一阶可分离、线性与Bernoulli (`first-order`)

- 识别：separable、linear first order、Bernoulli、homogeneous substitution
- 主线：辨结构→分离或积分因子→处理被除掉的平衡解→代初值
- 必查条件：除以y或函数前单独检查零解；积分因子区间不跨系数奇点
- 独立校验：直接求导回代，初值和定义域完整

<a id="exact-special"></a>
## 恰当方程与特殊代换 (`exact-special`)

- 识别：exact equation、integrating factor、Riccati、Clairaut
- 主线：检验M_y=N_x→构造势函数；不恰当时找只依赖单变量积分因子或已知特解代换
- 必查条件：区域单连通或局部讨论；积分因子形式条件满足
- 独立校验：势函数偏导恢复M,N，奇解包络单独验证

<a id="linear-higher"></a>
## 高阶线性方程 (`linear-higher`)

- 识别：characteristic equation、variation of parameters、undetermined coefficients
- 主线：先齐次基本解→按非齐次结构选待定系数/参数变易→叠加并代数据
- 必查条件：线性系数连续；共振时试探式乘足够次x
- 独立校验：Wronskian与解空间维数，代回微分算子

<a id="systems"></a>
## 线性系统与矩阵指数 (`systems`)

- 识别：x'=Ax、fundamental matrix、matrix exponential、Jordan
- 主线：求基本矩阵e^{At}；用谱/Jordan或Cayley-Hamilton；参数变易处理外力
- 必查条件：常系数或时变系数区分；基本矩阵必须可逆
- 独立校验：Φ'=AΦ、Φ(0)=I，初值和实解组合正确

<a id="qualitative-stability"></a>
## 相平面、自治系统与稳定性 (`qualitative-stability`)

- 识别：equilibrium、phase portrait、Lyapunov、linearization、limit cycle
- 主线：求平衡点→线性化谱分类→临界情形用Lyapunov/非线性项→画不变量
- 必查条件：Hartman-Grobman需双曲平衡；Lyapunov函数需正定且导数符号条件
- 独立校验：轨线不能交叉，方向场、零流线和守恒量一致

<a id="series-solutions"></a>
## 幂级数与Frobenius方法 (`series-solutions`)

- 识别：power series solution、regular singular、indicial equation
- 主线：分类普通/正则奇点→代级数→对齐幂次→指标方程与递推
- 必查条件：系数解析或满足正则奇点条件；根差整数时第二解需特殊处理
- 独立校验：前若干系数代回，收敛半径受最近奇点限制

<a id="laplace-green"></a>
## Laplace变换、卷积与Green函数 (`laplace-green`)

- 识别：Laplace transform、impulse、convolution、Green function
- 主线：变换导数并代初值→代数求Y(s)→部分分式/卷积逆变换
- 必查条件：函数分段连续且指数阶；脉冲用分布约定；Green函数满足边界/跳跃条件
- 独立校验：初值定理、反变换回代、Green函数导数跳跃

<a id="boundary-sturm"></a>
## 边值问题与Sturm-Liouville (`boundary-sturm`)

- 识别：boundary value、eigenvalue ODE、Sturm-Liouville、orthogonality
- 主线：写自伴形式→求特征值条件→正交展开→处理非齐次兼容性
- 必查条件：正则S-L需p>0,w>0及分离自伴边界条件；奇异问题另论
- 独立校验：边界条件、正交权w、特征值实性与符号
