# 非基础及进阶课程专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="domain-triage"></a>
## 进阶题域识别与定义冻结 (`domain-triage`)

- 识别：unfamiliar structure、advanced topic、multiple conventions
- 主线：列出对象/公理/目标→匹配最近标准理论→声明采用的定义与符号→再推理
- 必查条件：确认题目未落入其余17类；定义歧义必须条件化
- 独立校验：每个符号有类型，所有引用定理与采用定义相容

<a id="convex-analysis"></a>
## 凸集、凸函数与次梯度 (`convex-analysis`)

- 识别：proper convex、lower semicontinuous、subgradient、conjugate、epigraph
- 主线：检查真凸/下半连续→用上图与次梯度→Fenchel共轭/双共轭
- 必查条件：扩展实值约定；相对内部与内部区分；次梯度点在有效域
- 独立校验：Fenchel-Young不等式、次梯度不等式和共轭回代

<a id="duality-kkt"></a>
## 对偶、KKT与灵敏度 (`duality-kkt`)

- 识别：Lagrangian、dual problem、KKT、Slater、strong duality
- 主线：写原问题与Lagrangian→求对偶函数→核对约束资格→KKT→验证全局性
- 必查条件：凸性与Slater等条件决定KKT充分性和强对偶；非凸时通常仅必要
- 独立校验：原/对偶可行、互补松弛、原对偶目标相等

<a id="variational"></a>
## 变分法与Euler-Lagrange (`variational`)

- 识别：functional、first variation、Euler-Lagrange、natural boundary
- 主线：取允许扰动→算一阶变分→积分分部→基本引理→边界/横截条件
- 必查条件：函数空间、端点是否固定、正则性和允许扰动明确
- 独立校验：边界项、守恒量、候选极值的二阶变分/凸性

<a id="nonsmooth"></a>
## 非光滑分析与近端方法 (`nonsmooth`)

- 识别：subdifferential、proximal、normal cone、Clarke、L1
- 主线：识别凸/非凸次微分→写0∈∂f+N_C最优条件→用prox/对偶
- 必查条件：所用次微分定义明确；和法则需连续性/相对内部资格
- 独立校验：分段点左右斜率包络，软阈值等prox公式回代

<a id="distributions-sobolev"></a>
## 分布、弱导数与Sobolev方法 (`distributions-sobolev`)

- 识别：distribution、test function、weak derivative、Sobolev embedding
- 主线：对测试函数定义作用→分部积分移导数→识别弱导数→用嵌入/紧性
- 必查条件：测试函数空间、开集、p和维数决定嵌入；边界迹需域正则
- 独立校验：符号(-1)^k、局部可积性、维数/指数尺度

<a id="dynamical-systems"></a>
## 动力系统、分岔与不变集 (`dynamical-systems`)

- 识别：flow、invariant manifold、bifurcation、chaos、Lyapunov exponent
- 主线：求不动点/周期轨→线性化→中心/稳定流形或正规形→参数分岔
- 必查条件：双曲性、横截性与光滑阶；混沌结论需严格定义
- 独立校验：相空间维数、谱穿越方向、不变集真不变

<a id="research-proof"></a>
## 非常规定理与研究型证明 (`research-proof`)

- 识别：prove a novel-looking statement、nonstandard notation、cross-field
- 主线：先做定义展开和极端反例搜索→拆成引理→每步标注来源或自证→独立验证
- 必查条件：不引用无法核实的定理；必要时给有限条件下结论
- 独立校验：反例、小规模实例、维数/尺度、极限和已知特例

<a id="olympiad-euclidean-geometry"></a>
## 奥赛欧氏几何 (`olympiad-euclidean-geometry`)

- 识别：circumcircle、circumcentre/circumcenter、orthocentre/orthocenter、tangent、外接圆、外心、垂心、相切
- 主线：固定构型与有向角约定→选圆幂/根轴/反演/复数或重心坐标之一→拆出2至7个局部引理→把相切、共圆或共线目标归约为单一等式
- 必查条件：构造点存在且唯一；不得从示意图读取未给出的顺序、等长、垂直、共圆或共线关系
- 独立校验：用第二个角度/幂关系回代最终目标，并检查重合点、切线退化和圆不存在的边界

<a id="olympiad-game-strategy"></a>
## 双人博弈与临界阈值 (`olympiad-game-strategy`)

- 识别：two-player game、winning strategy、take turns、双人博弈、获胜策略、临界参数
- 主线：枚举小规模必胜/必败态→猜测阈值与配对/镜像/势函数不变量→阈值一侧给显式必胜策略→另一侧给对手反制
- 必查条件：每一步策略在当前状态可执行、只依赖已知信息并保证终止；阈值两侧均须证明
- 独立校验：对所有对手合法应对验证不变量保持，检查首步、末步、奇偶和等号边界
