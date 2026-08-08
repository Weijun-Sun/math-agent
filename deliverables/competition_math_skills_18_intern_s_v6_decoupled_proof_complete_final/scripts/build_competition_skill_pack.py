"""Materialize the 18-category competition Skill pack from curated specifications.

This script generates only repository-local knowledge cards.  It never copies source
PDFs and it does not perform network or Git operations.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
CARD_ROOT = REPO_ROOT / "math_agent" / "knowledge" / "skills" / "cards"


COMMON_WORKFLOW = [
    "忠实抄录对象、定义域、参数范围、初始或边界条件、目标和答案类型，不补造题设。",
    "用定义而不是孤立关键词判断主板块；若问题跨域，按决定最终结论的数学结构选主 Skill。",
    "把目标改写为标准对象或标准方程，并先列出候选方法所需的全部假设。",
    "选择信息损失最少、验证路径最短的方法；解析推导优先，数值与工具计算作为可复算证据。",
    "分步推导并记录分支条件、等号条件、唯一性条件以及任何除法、换序、极限交换的合法性。",
    "至少使用两种独立检查：定义回代、边界/初值、小规模特例、量纲/符号、结构不变量或第二种算法。",
    "先给可判分的最终结论，再给必要推导；证明题保留关键方向，构造题验证全部约束。",
]


COMMON_ANSWER_CONTRACT = [
    "跟随题目语言作答；中英文混合题默认中文。",
    "第一段给最终答案；选择题给选项和值，数值题给精确值并按需附近似值。",
    "每次首次调用定理时说明本题为何满足其关键条件。",
    "分类讨论必须穷尽且互斥；条件不足时给条件化结论，不臆造缺失信息。",
    "证明题明确必要性、充分性或双向；反例题同时验证题设与反例破坏的结论。",
    "JSON 最终字段只放可判分答案，解释与校验放在独立字段，禁止输出 UNKNOWN 或占位语。",
]


SUBJECTS: list[dict[str, Any]] = []


SUBJECTS.extend(
    [
        {
            "folder": "numerical_analysis",
            "skill_name": "solve-numerical-analysis",
            "runtime_name": "numerical_analysis",
            "category": "数值分析",
            "subject": "numerical_analysis",
            "subfields": ["numerical_analysis"],
            "subject_aliases": [],
            "description": "Solve numerical analysis problems on floating-point error, nonlinear equations, interpolation, approximation, quadrature, linear systems, eigenvalues, and ODE discretization. Use for Chinese or English questions requiring a stable algorithm, convergence conditions, error order, or a reproducible numerical result.",
            "tags": ["数值分析", "error", "root-finding", "interpolation", "quadrature", "linear-systems", "eigenvalues", "ODE"],
            "activate": [
                "目标是近似解、误差界、收敛阶、稳定性、条件数或迭代次数。",
                "题面给出网格、步长、节点、容差、舍入规则或离散格式。",
            ],
            "exclude": [
                "存在简单精确闭式且题目没有近似或误差要求的纯分析题。",
                "只讨论抽象算法复杂度而不涉及数值近似与稳定性。",
            ],
            "scope": ["浮点数与误差传播", "非线性方程", "插值与逼近", "数值微积分", "线性代数数值方法", "常微分方程数值解"],
            "topics": [
                {"id": "error-conditioning", "title": "误差、稳定性与条件数", "signals": "截断/舍入误差、有效数字、病态、condition number、backward error", "route": "区分数据误差与算法误差；先估条件数，再做前向/后向误差分析", "conditions": "范数、精度模型和扰动方式必须固定；相对误差的分母不能为零", "check": "缩放量纲、上界非负、误差随精度或步长变化趋势合理"},
                {"id": "nonlinear-roots", "title": "非线性方程与迭代", "signals": "二分、Newton、割线、不动点、收敛阶", "route": "隔离根；选保区间法或局部快速法；推导误差递推并给停止准则", "conditions": "二分需连续和异号；Newton需导数信息及局部初值条件；压缩迭代需映入自身且L<1", "check": "残差、步长和误差估计同时检查，迭代值不得越出已证安全区"},
                {"id": "interpolation", "title": "插值、多项式与样条", "signals": "Lagrange、Newton差商、Hermite、spline、插值余项", "route": "按节点与导数信息选形式；计算多项式并用余项界控制误差", "conditions": "节点互异；Hermite重数与数据匹配；样条边界条件明确", "check": "逐节点回代，次数不超界，余项含正确阶导数与节点积"},
                {"id": "approximation", "title": "最小二乘与一致逼近", "signals": "正交多项式、least squares、best approximation、Chebyshev", "route": "投影到基空间或使用交错条件；解正规方程并评估误差", "conditions": "内积正定、基线性无关；一致最佳逼近需满足相应交错条件", "check": "残差与逼近空间正交，Gram矩阵对称正定或说明退化"},
                {"id": "quadrature", "title": "数值微分与求积", "signals": "Newton-Cotes、梯形、Simpson、Gauss、Romberg、差分公式", "route": "由插值/矩匹配推导权重；给代数精度、余项和复合误差", "conditions": "被积函数具有余项所需光滑性；复合公式网格与步数满足规则", "check": "对低次多项式做精确性测试，权重和应等于区间长度"},
                {"id": "linear-systems", "title": "线性方程组数值解", "signals": "Gaussian elimination、LU、Cholesky、Jacobi、Gauss-Seidel、迭代收敛", "route": "直接法做主元/分解；迭代法写迭代矩阵并判谱半径", "conditions": "Cholesky需Hermitian正定；无主元消元需主子式条件；迭代收敛以ρ(B)<1为准", "check": "回代残差、分解重构和条件数；不以小残差自动推出小前向误差"},
                {"id": "eigenvalues", "title": "特征值与矩阵分解", "signals": "power method、inverse iteration、QR、Gershgorin、Rayleigh quotient", "route": "先定位谱，再选幂法/逆迭代/QR；给收敛比和归一化", "conditions": "幂法需主特征值模严格占优且初向量分量非零；对称情形再用变分结论", "check": "检查Av-λv残差、向量范数及迹/行列式谱不变量"},
                {"id": "ode-numerics", "title": "常微分方程数值方法", "signals": "Euler、Runge-Kutta、multistep、local truncation、absolute stability", "route": "写离散格式；判一致性、零稳定性与绝对稳定域；给全局误差阶", "conditions": "存在唯一解与所需光滑性；多步法收敛需一致性加零稳定性", "check": "代入测试方程y'=λy，检查h→0、初值和阶数条件"},
            ],
            "theorems": [
                {"name": "Banach不动点定理", "claim": "压缩映射在完备空间中有唯一不动点，迭代收敛并有先验/后验误差界。", "conditions": "闭的完备区域D，g(D)⊆D，统一Lipschitz常数L<1。", "use": "证明简单迭代收敛及估计迭代次数。", "trap": "仅在根附近看到|g'|<1不足以证明从任意初值收敛。"},
                {"name": "Newton局部二次收敛", "claim": "简单根附近Newton迭代通常二次收敛。", "conditions": "f二阶连续可微，f'(α)≠0，初值足够接近且迭代有定义。", "use": "推导e_{n+1}=C e_n^2+o(e_n^2)。", "trap": "重根会降阶；导数接近零时步长可能爆炸。"},
                {"name": "插值余项", "claim": "f(x)-p_n(x)=f^(n+1)(ξ)/(n+1)! ∏(x-x_i)。", "conditions": "节点互异，f在包含节点与x的区间有n+1阶连续导数。", "use": "估计插值误差或设计节点。", "trap": "ξ依赖x，不能当作固定常数随意求导。"},
                {"name": "Gauss求积精度", "claim": "n点Gauss公式对次数不超过2n-1的多项式精确。", "conditions": "权函数非负且矩存在，节点为相应n阶正交多项式的简单零点。", "use": "确定节点权重和误差阶。", "trap": "任意n节点公式不具有2n-1次精度。"},
                {"name": "迭代矩阵判据", "claim": "线性定常迭代对任意初值收敛当且仅当ρ(B)<1。", "conditions": "有限维线性迭代x_{k+1}=Bx_k+c。", "use": "判断Jacobi/Gauss-Seidel收敛。", "trap": "某个矩阵范数大于1不能反推发散。"},
                {"name": "Gershgorin圆盘", "claim": "每个特征值位于至少一个Gershgorin圆盘；分离并集可计数特征值。", "conditions": "有限方阵；按行或列统一构造。", "use": "谱定位与迭代参数估计。", "trap": "圆盘内每一点不一定都是特征值。"},
                {"name": "Dahlquist等价定理", "claim": "线性多步法收敛当且仅当一致且零稳定。", "conditions": "固定步长线性多步法，常规Lipschitz初值问题。", "use": "从特征多项式根条件判断收敛。", "trap": "绝对稳定性与零稳定性不是同一概念。"},
                {"name": "复合梯形与Simpson误差", "claim": "在足够光滑时全局误差分别为O(h²)和O(h⁴)。", "conditions": "相应二阶或四阶导数连续；Simpson子区间数为偶数。", "use": "选步长、Richardson外推。", "trap": "函数不光滑或有奇点时名义阶数可能失效。"},
            ],
            "invariants": ["算法输出满足原方程残差或离散方程", "误差阶通过步长减半比值复核", "迭代停止同时考虑残差和步长", "矩阵分解可重构原矩阵", "求积权重和与常数函数积分一致", "概率或物理量保持其允许范围"],
            "forbidden": ["不得只报迭代表而不说明算法、初值和停止准则。", "不得把残差小等同于前向误差小。", "不得在未证收敛时按观察到的若干步外推极限。", "不得混淆局部截断误差与全局误差。", "不得用浮点近似覆盖可得的精确结构。"],
            "tool_policy": ["符号工具用于推导余项、阶数条件和精确基准，不替代稳定性证明。", "数值计算固定精度、舍入模式、初值、容差和最大迭代数。", "矩阵问题报告条件数、残差和分解重构误差。"],
            "sources": [{"title": "Burden & Faires, Numerical Analysis", "use": "本科数值方法、误差与收敛主线"}, {"title": "Stoer & Bulirsch, Introduction to Numerical Analysis", "use": "稳定性、逼近和高阶方法交叉校验"}],
        },
        {
            "folder": "measure_integration",
            "skill_name": "solve-measure-integration",
            "runtime_name": "measure_integration",
            "category": "测度积分",
            "subject": "real_analysis",
            "subfields": ["measure_integration"],
            "subject_aliases": [],
            "description": "Solve measure theory and Lebesgue integration problems involving sigma-algebras, measure construction, measurable functions, convergence theorems, product measures, Lp spaces, signed measures, and differentiation. Use when proofs depend on almost-everywhere statements, null sets, integral-limit exchange, or measure-theoretic structure.",
            "tags": ["测度积分", "measure", "Lebesgue", "Lp", "Fubini", "Radon-Nikodym", "a.e."],
            "activate": ["出现σ代数、可测性、几乎处处、Lebesgue积分、测度收敛或Lp空间。", "要求构造/延拓测度、交换积分与极限、处理乘积测度或有符号测度。"],
            "exclude": ["只需Riemann积分技巧且不涉及可测性或零测集。", "仅讨论一般拓扑开闭集而不涉及Borel结构或测度。"],
            "scope": ["σ代数与测度构造", "可测函数与Lebesgue积分", "收敛定理", "乘积测度", "Lp空间", "有符号测度与Radon-Nikodym", "微分定理"],
            "topics": [
                {"id": "sigma-measures", "title": "σ代数、外测度与测度构造", "signals": "sigma algebra、Borel、outer measure、Carathéodory、extension", "route": "先证集合族闭性或外测度性质，再用可测性判据和延拓定理", "conditions": "区分代数、σ代数、π系统；延拓唯一性通常需σ有限或有限前测度", "check": "空集、补集、可数并及可数可加逐项验证"},
                {"id": "measurable-functions", "title": "可测函数与简单函数", "signals": "measurable、indicator、simple function、Borel measurable", "route": "用逆像生成族判可测；以单调简单函数逼近非负函数", "conditions": "定义域/值域σ代数明确；扩展实值函数处理±∞", "check": "检查开区间或半无限区间逆像，注意零集修改"},
                {"id": "lebesgue-integral", "title": "Lebesgue积分与可积性", "signals": "Lebesgue integral、positive/negative parts、integrable", "route": "先分正负部；非负函数用简单逼近；一般函数检验∫|f|<∞", "conditions": "避免∞-∞；等价类按几乎处处理解", "check": "单调性、线性所需可积性及指示函数积分"},
                {"id": "convergence", "title": "函数列收敛与积分换限", "signals": "MCT、Fatou、DCT、a.e. convergence、convergence in measure", "route": "辨认收敛模式；选择单调、下极限或控制函数定理", "conditions": "DCT需可积控制函数；Fatou针对非负或统一下界；测度收敛关系需有限测度等附加条件", "check": "构造尖峰/移动峰反例测试缺失条件"},
                {"id": "product-measures", "title": "乘积测度、Tonelli与Fubini", "signals": "product measure、iterated integral、Tonelli、Fubini", "route": "先判非负或绝对可积，再交换积分次序并处理截面可测性", "conditions": "标准结论通常要求σ有限；Fubini需绝对可积，Tonelli可允许+∞", "check": "两种迭代次序结果一致且不存在∞-∞"},
                {"id": "lp-spaces", "title": "Lp空间与积分不等式", "signals": "Lp、Holder、Minkowski、essential supremum、duality", "route": "选共轭指数；先标准化再用Young/Hölder/Minkowski", "conditions": "1≤p≤∞；等号条件及有限测度嵌入方向需核对", "check": "齐次缩放、p=1/∞端点和等号条件"},
                {"id": "signed-rn", "title": "有符号测度与Radon-Nikodym", "signals": "signed measure、Jordan decomposition、absolute continuity、density", "route": "Hahn分解→Jordan分解→绝对连续→求密度", "conditions": "Radon-Nikodym通常需σ有限；总变差与符号部分有限性分清", "check": "密度积分重构原测度，正负部互相奇异"},
                {"id": "differentiation", "title": "Lebesgue微分与最大函数", "signals": "differentiation theorem、Hardy-Littlewood maximal、density point", "route": "用最大不等式控制坏集，再由稠密类逼近推广", "conditions": "局部可积；空间和球/区间基满足定理设定", "check": "对连续函数和指示函数验证极限含义"},
            ],
            "theorems": [
                {"name": "Carathéodory可测性", "claim": "满足外测度分割等式的集合组成σ代数，外测度在其上成为完备测度。", "conditions": "给定外测度μ*；对所有E检验μ*(E)=μ*(E∩A)+μ*(E\\A)。", "use": "从外测度构造Lebesgue测度。", "trap": "仅对子集族中的E检查通常不够。"},
                {"name": "单调收敛定理", "claim": "0≤f_n↑f时积分递增到∫f。", "conditions": "每个f_n可测且非负，逐点几乎处处单调。", "use": "把简单函数或截断极限移出积分。", "trap": "非单调序列不能仅凭非负使用MCT。"},
                {"name": "Fatou引理", "claim": "∫liminf f_n≤liminf∫f_n。", "conditions": "f_n非负可测；或先减去统一可积下界。", "use": "给积分极限下界。", "trap": "方向不可反；没有上界结论。"},
                {"name": "控制收敛定理", "claim": "f_n→f a.e.且|f_n|≤g∈L1，则f∈L1并且积分收敛。", "conditions": "同一可积控制函数g，不是随n变化的仅积分有界函数。", "use": "交换极限与积分。", "trap": "单纯sup_n∫|f_n|<∞不足。"},
                {"name": "Tonelli/Fubini", "claim": "非负函数可交换积分并允许无穷；绝对可积函数的迭代积分有限且相等。", "conditions": "可测，乘积空间通常σ有限；Fubini需L1。", "use": "交换积分与求参数积分。", "trap": "条件收敛双重积分可能依次序而变。"},
                {"name": "Hölder不等式", "claim": "||fg||_1≤||f||_p||g||_q，1/p+1/q=1。", "conditions": "1≤p,q≤∞且共轭。", "use": "乘积可积、Lp嵌入和对偶估计。", "trap": "p<1时不是范数且标准Hölder形式不可直接套。"},
                {"name": "Radon-Nikodym定理", "claim": "ν≪μ时存在密度f使ν(A)=∫_A f dμ，且a.e.唯一。", "conditions": "常用版本要求μ、ν为σ有限正测度；有符号情形需相应有限性。", "use": "求概率密度、条件期望表示或测度导数。", "trap": "绝对连续不是拓扑意义的连续。"},
                {"name": "Riesz-Fischer完备性", "claim": "L^p在1≤p≤∞时为Banach空间。", "conditions": "按a.e.等价类取商并使用Lp范数。", "use": "证明Cauchy序列极限存在。", "trap": "逐点代表元选择不能替代等价类论证。"},
            ],
            "invariants": ["所有函数的可测性在积分前已确认", "∞-∞从未出现", "a.e.与处处结论明确区分", "换限写出所用控制/单调条件", "Fubini与Tonelli按非负/绝对可积分流", "Lp等号和端点情况核对", "零测集修改不改变等价类结论"],
            "forbidden": ["不得从逐点收敛直接推出积分收敛。", "不得把几乎处处相等当作每点相等。", "不得在未证绝对可积时交换有符号双重积分。", "不得忽略σ有限性、完备化或测度空间。", "不得把有界积分序列误当作一致可积。"],
            "tool_policy": ["符号积分只做候选计算，先完成可测性与换序/换限条件证明。", "反例搜索优先测试移动尖峰、集中质量和无限测度空间。", "数值采样不能证明零测集、a.e.收敛或测度可加性。"],
            "sources": [{"title": "Royden & Fitzpatrick, Real Analysis", "use": "测度、Lebesgue积分与Lp主线"}, {"title": "Folland, Real Analysis", "use": "乘积测度、Radon-Nikodym与高阶交叉校验"}],
        },
        {
            "folder": "differential_geometry",
            "skill_name": "solve-differential-geometry",
            "runtime_name": "differential_geometry",
            "category": "微分几何",
            "subject": "differential_geometry",
            "subfields": ["differential_geometry"],
            "subject_aliases": ["geometry"],
            "description": "Solve differential geometry problems on curves, surfaces, manifolds, differential forms, metrics, connections, curvature, geodesics, and Stokes-type theorems. Use when a question requires coordinate-free definitions, chart calculations, invariant quantities, or local-to-global geometric reasoning.",
            "tags": ["微分几何", "curves", "surfaces", "manifolds", "forms", "curvature", "geodesics", "Stokes"],
            "activate": ["出现曲线曲面曲率、第一/第二基本形式、测地线、流形、切空间、联络或微分形式。", "结果应在坐标或参数变换下保持几何不变。"],
            "exclude": ["纯欧氏初等几何且无需微分结构。", "只问一般拓扑性质而没有光滑结构、度量或微分形式。"],
            "scope": ["参数曲线与Frenet标架", "曲面基本形式与曲率", "流形与切丛", "微分形式与Stokes", "Riemann度量、联络与测地线", "局部到整体结论"],
            "topics": [
                {"id": "curves", "title": "正则曲线与Frenet标架", "signals": "arc length、curvature、torsion、Frenet、曲率挠率", "route": "检查正则性→弧长参数化→计算T,N,B,κ,τ→处理零曲率点", "conditions": "速度非零；Frenet标架通常需κ>0并有足够光滑性", "check": "标架正交归一，Frenet方程和参数变换不变量一致"},
                {"id": "surfaces", "title": "正则曲面与基本形式", "signals": "surface patch、first/second fundamental form、shape operator", "route": "验证参数片秩2；算g_ij、法向和h_ij；由形算子读曲率", "conditions": "参数化正则、定向选择明确；坐标基与正交基不混用", "check": "I正定，形算子自伴，换参数后K和H保持不变"},
                {"id": "curvature", "title": "Gauss与平均曲率", "signals": "Gaussian curvature、principal curvature、minimal surface", "route": "由det(g^{-1}h)、trace(g^{-1}h)计算；必要时用Gauss方程", "conditions": "采用的H是半迹或迹必须声明；单位法向改变H符号但不改K", "check": "平面K=0、球面K=1/R²、圆柱一主曲率为0"},
                {"id": "manifolds", "title": "流形、坐标与切空间", "signals": "chart、atlas、tangent map、submanifold、regular value", "route": "确认维数和图册兼容；用曲线/导子或核像描述切空间；算微分秩", "conditions": "坐标转换光滑；正则值/常秩定理的秩条件在相关点成立", "check": "维数公式、坐标变换链式法则及切向量约束微分"},
                {"id": "forms", "title": "微分形式与外微分", "signals": "wedge、differential form、exterior derivative、pullback", "route": "按次数和反对称性计算楔积；用d²=0和拉回与d交换", "conditions": "定向、次数与符号约定清楚；积分形式次数等于流形维数", "check": "d²=0、楔积符号(-1)^{pq}、拉回维数匹配"},
                {"id": "stokes", "title": "流形上的Stokes定理", "signals": "boundary orientation、Stokes、Green、divergence theorem", "route": "确定边界诱导定向；把积分写为∫_M dω=∫_∂M ω", "conditions": "定向光滑流形、适当紧支撑或紧致性，ω次数为dimM-1", "check": "低维退化为微积分基本定理；翻转定向两边同时变号"},
                {"id": "geodesics", "title": "联络与测地线", "signals": "Christoffel、covariant derivative、parallel transport、geodesic", "route": "由度量求Christoffel；写协变导数/测地线方程；利用守恒量降阶", "conditions": "Levi-Civita联络需度量相容且无挠；坐标Christoffel不是张量", "check": "欧氏直角坐标Christoffel为0，速度范数沿仿射测地线恒定"},
                {"id": "riemann-curvature", "title": "Riemann曲率与整体几何", "signals": "Riemann tensor、sectional curvature、Ricci、Gauss-Bonnet", "route": "明确符号约定；由联络交换子算曲率；收缩得Ricci/标量曲率", "conditions": "曲率张量符号有两种常见约定；Gauss-Bonnet需定向紧致曲面并处理边界项", "check": "曲率对称性/Bianchi恒等式，常曲率模型结果匹配"},
            ],
            "theorems": [
                {"name": "弧长重参数化", "claim": "正则曲线局部可按弧长参数化。", "conditions": "曲线C1且速度处处非零。", "use": "简化Frenet公式与几何量。", "trap": "有尖点或速度为零处不能直接反函数。"},
                {"name": "隐函数/正则值定理", "claim": "正则值的原像是余维等于目标维数的嵌入子流形。", "conditions": "映射光滑且每个原像点微分满秩。", "use": "识别约束曲面和切空间ker dF。", "trap": "只在一个点满秩不足以得到全局正则原像。"},
                {"name": "Gauss绝妙定理", "claim": "曲面的Gaussian曲率由第一基本形式内蕴决定。", "conditions": "二维Riemann曲面，局部等距。", "use": "证明K在局部等距下不变。", "trap": "平均曲率不是内蕴量。"},
                {"name": "Gauss-Weingarten公式", "claim": "位置与法向导数分解为切向和法向分量。", "conditions": "正则定向曲面及所选局部标架。", "use": "联结I、II、形算子与曲率。", "trap": "法向选择会改变II和H的符号。"},
                {"name": "Levi-Civita唯一性", "claim": "Riemann度量上存在唯一无挠且度量相容联络。", "conditions": "光滑Riemann流形。", "use": "由Koszul公式求联络。", "trap": "一般仿射联络不必满足这两个性质。"},
                {"name": "Stokes定理", "claim": "∫_M dω=∫_{∂M}ω。", "conditions": "定向光滑n流形，ω为紧支撑(n-1)-形式或满足积分条件。", "use": "统一基本定理、Green、Gauss与经典Stokes。", "trap": "边界定向错误会导致整体符号错误。"},
                {"name": "Gauss-Bonnet", "claim": "闭定向曲面上∫K dA=2πχ(M)。", "conditions": "紧致、定向、无边界的二维Riemann流形；有边界版本需测地曲率和角项。", "use": "从曲率积分推出拓扑约束。", "trap": "有边界或奇点时不能漏掉附加项。"},
                {"name": "Hopf-Rinow", "claim": "连通Riemann流形上度量完备、测地完备及闭有界集紧致等条件等价。", "conditions": "有限维连通Riemann流形。", "use": "保证任意两点间存在最短测地线。", "trap": "一般度量空间或无限维流形不自动适用。"},
            ],
            "invariants": ["参数化秩和维数正确", "几何量在允许坐标变换下不变", "标架正交归一", "形式次数与积分维数匹配", "定向改变引起的符号一致", "曲率张量对称性满足", "特殊模型平面/球/圆柱可回归"],
            "forbidden": ["不得把坐标分量本身当作几何不变量。", "不得在曲线不正则处直接使用Frenet公式。", "不得混淆Gaussian曲率、平均曲率和截面曲率。", "不得漏写边界定向或曲率符号约定。", "不得把Christoffel符号当张量。"],
            "tool_policy": ["符号工具可算导数、度量、Christoffel和曲率分量，但先固定坐标与符号约定。", "每个坐标计算都用不变量或标准模型复核。", "图形只帮助直觉，不能证明正则性、完备性或整体拓扑结论。"],
            "sources": [{"title": "do Carmo, Differential Geometry of Curves and Surfaces", "use": "曲线曲面与经典曲率"}, {"title": "John M. Lee, Introduction to Smooth Manifolds / Riemannian Manifolds", "use": "流形、微分形式、联络与整体结构"}],
        },
        {
            "folder": "probability_theory",
            "skill_name": "solve-probability-theory",
            "runtime_name": "probability_theory",
            "category": "概率论",
            "subject": "probability_statistics",
            "subfields": ["probability_expectation"],
            "subject_aliases": [],
            "description": "Solve static probability theory problems on events, conditional probability, random variables, distributions, transformations, moments, inequalities, and limit theorems. Use when the primary object is a probability law without time-evolving process structure; route stochastic processes and statistical inference to their dedicated competition Skills.",
            "tags": ["概率论", "conditional-probability", "distribution", "expectation", "transform", "LLN", "CLT"],
            "activate": ["目标是事件概率、分布、密度、期望方差、随机变量变换或极限定理。", "随机对象是静态样本或随机向量，没有按时间演化的状态结构。"],
            "exclude": ["出现Markov链、Poisson过程、Brown运动、鞅或停时等时间演化结构，转随机过程。", "目标是由样本估计参数、检验假设或构造置信区间，转统计推断。"],
            "scope": ["概率空间与条件概率", "常见离散/连续分布", "联合与条件分布", "随机变量变换与次序统计量", "期望、矩与特征函数", "概率不等式", "收敛模式、LLN与CLT"],
            "topics": [
                {"id": "events-conditioning", "title": "事件、条件概率与Bayes", "signals": "conditional、Bayes、total probability、independence、event", "route": "定义事件→划分样本空间→条件化/全概率→Bayes反演", "conditions": "条件事件概率非零；独立性必须证明或题设给出", "check": "概率在[0,1]，分支互斥完备，后验归一化"},
                {"id": "discrete-laws", "title": "离散分布与计数模型", "signals": "Bernoulli、binomial、geometric、Poisson、hypergeometric", "route": "明确试验机制、支持集和参数化→写pmf→求目标", "conditions": "是否放回、独立、成功概率是否恒定；几何分布起点约定", "check": "pmf求和为1，均值方差与极端参数一致"},
                {"id": "continuous-laws", "title": "连续分布、密度与分位数", "signals": "density、CDF、uniform、exponential、normal、gamma、beta", "route": "先求CDF或归一化常数→积分目标区间→反解分位数", "conditions": "密度非负且可积；连续变量单点概率为0", "check": "CDF单调右连续、端点0/1、密度积分为1"},
                {"id": "joint-conditioning", "title": "联合、边缘、条件分布与独立性", "signals": "joint density、marginal、conditional density、covariance", "route": "画支持域→积分/求和得边缘→除以边缘得条件→因子分解判独立", "conditions": "条件密度分母正；支持域不能被矩形假设覆盖", "check": "联合归一化、两边缘一致、条件分布积分为1"},
                {"id": "transformations", "title": "随机变量变换、和与次序统计量", "signals": "Jacobian、convolution、min/max、order statistic、sum of variables", "route": "单调一维用CDF/密度换元；多维分区并用Jacobian；和用卷积", "conditions": "变换一一对应或分支求和；Jacobian非零；支持域正确", "check": "新密度归一化，反变换和支持边界复核"},
                {"id": "moments-transforms", "title": "期望、方差、协方差与变换", "signals": "expectation、variance、MGF、characteristic function、PGF", "route": "优先线性期望/LOTUS；独立时分解变换；由导数取矩", "conditions": "矩或MGF存在；特征函数总存在；方差可加需零协方差", "check": "方差非负，协方差矩阵半正定，变换在0处等于1"},
                {"id": "inequalities", "title": "概率不等式与集中界", "signals": "Markov、Chebyshev、Jensen、Chernoff、Hoeffding", "route": "识别非负/矩/独立有界条件→选界→优化自由参数", "conditions": "每条界的非负性、独立性、矩存在和有界范围逐项核对", "check": "界截断到[0,1]，阈值增大时不应恶化，等号/松弛来源清楚"},
                {"id": "limit-theorems", "title": "随机变量收敛、LLN与CLT", "signals": "in probability、a.s.、in distribution、law of large numbers、central limit", "route": "先写标准化→识别收敛模式→核对独立同分布/矩条件→应用定理", "conditions": "不同LLN/CLT版本条件不同；分布收敛不自动给矩收敛", "check": "中心化尺度正确，极限CDF在连续点成立，量级为√n或n"},
            ],
            "theorems": [
                {"name": "全概率与Bayes公式", "claim": "对可数完备划分B_i，P(A)=ΣP(A|B_i)P(B_i)，并可反演后验。", "conditions": "B_i互斥、并为全集且相关项概率正。", "use": "混合来源和诊断反演。", "trap": "P(A|B)与P(B|A)不可交换。"},
                {"name": "LOTUS", "claim": "E[g(X)]可直接按X的分布积分/求和，无需先求g(X)分布。", "conditions": "g可测且正负部不形成∞-∞；有限期望时绝对可积。", "use": "求矩与函数期望。", "trap": "忽略支持集会导致积分范围错误。"},
                {"name": "全期望与全方差", "claim": "E[X]=E(E[X|Y])；Var(X)=E Var(X|Y)+Var E(X|Y)。", "conditions": "分别要求可积和二阶可积。", "use": "分层模型和随机和。", "trap": "全方差第二项不能漏掉。"},
                {"name": "卷积公式", "claim": "独立随机变量之和的密度/pmf是卷积。", "conditions": "独立；连续或离散形式匹配。", "use": "求和分布。", "trap": "相关变量不能仅凭边缘分布卷积。"},
                {"name": "Jensen不等式", "claim": "凸φ满足φ(E X)≤Eφ(X)。", "conditions": "X及φ(X)相应可积，φ在X值域凸。", "use": "矩界和熵型不等式。", "trap": "凹函数方向相反；等号条件与严格凸性有关。"},
                {"name": "Chebyshev不等式", "claim": "P(|X-EX|≥t)≤Var(X)/t²。", "conditions": "二阶矩有限且t>0。", "use": "弱大数定律与粗集中界。", "trap": "不是精确概率，右端大于1时应取平凡界1。"},
                {"name": "弱大数定律", "claim": "在常见iid有限均值/方差条件下样本均值依概率收敛到均值。", "conditions": "必须说明采用版本；Chebyshev证明常用iid且有限方差。", "use": "平均稳定性。", "trap": "依概率收敛不等于几乎处处收敛。"},
                {"name": "Lindeberg-Levy中心极限定理", "claim": "iid有限非零方差时标准化和依分布收敛N(0,1)。", "conditions": "iid、有限均值与0<σ²<∞。", "use": "大样本和/均值近似。", "trap": "连续性修正和尾部近似范围需另行处理。"},
                {"name": "连续映射与Slutsky", "claim": "分布/概率收敛可在连续映射及确定极限组合下传递。", "conditions": "映射在极限随机变量取值处a.s.连续；Slutsky另一项依概率趋于常数。", "use": "构造渐近分布。", "trap": "不连续点有正概率时结论可能失败。"},
            ],
            "invariants": ["概率与CDF范围正确并归一化", "支持集完整且不重不漏", "条件概率分母为正", "独立性未被凭空假设", "方差与协方差矩阵非负/半正定", "变换Jacobian和分支数正确", "极限定理的中心化、尺度与收敛模式明确"],
            "forbidden": ["不得把互斥与独立混淆。", "不得把密度值当作点概率。", "不得只由协方差为零推出一般独立。", "不得用边缘分布唯一决定相关变量的和。", "不得把依分布收敛自动升级为概率或几乎处处收敛。", "不得把静态Poisson分布误路由为Poisson过程，反之亦然。"],
            "tool_policy": ["精确组合概率优先使用整数/有理数运算，最后才转小数。", "积分与变换工具必须显式输入支持域并复核归一化。", "模拟只用于sanity check，不证明小概率事件、独立性或极限定理。"],
            "sources": [{"title": "Sheldon Ross, A First Course in Probability", "use": "本科概率模型与计算"}, {"title": "Billingsley, Probability and Measure", "use": "收敛与测度化概率条件交叉校验"}],
        },
    ]
)


SUBJECTS.extend(
    [
        {
            "folder": "abstract_algebra",
            "skill_name": "solve-abstract-algebra",
            "runtime_name": "abstract_algebra",
            "category": "抽象代数",
            "subject": "abstract_algebra",
            "subfields": ["group_homomorphism_cosets", "ring_ideal_quotient", "finite_field_extensions", "polynomial_factorization"],
            "subject_aliases": [],
            "description": "Solve undergraduate abstract algebra problems about groups, actions, quotients, rings, ideals, polynomial rings, fields, extensions, finite fields, and elementary Galois structure. Use when the proof depends on algebraic axioms, homomorphisms, universal properties, structure theorems, or finite-order arguments.",
            "tags": ["抽象代数", "groups", "rings", "ideals", "fields", "extensions", "finite-fields", "Galois"],
            "activate": ["出现群、正规子群、陪集、商群、环、理想、商环、域扩张或有限域。", "目标是证明结构性质、分类有限对象、计算同态核像或判定不可约性。"],
            "exclude": ["仅需矩阵行列式、特征值、Jordan形等线性代数计算。", "离散数学中的有限运算表基础检查可留在离散数学；本卡处理结构定理级问题。"],
            "scope": ["群与子群", "正规子群与商群", "群同态与群作用", "Sylow理论", "环、理想与商环", "多项式与不可约性", "域扩张与有限域", "初等Galois思想"],
            "topics": [
                {"id": "groups-subgroups", "title": "群、子群与循环群", "signals": "group、subgroup、cyclic、order of element、generator", "route": "从封闭/单位/逆元或子群判据入手；循环群转化为整数模加法", "conditions": "运算和底集固定；有限群阶与元素阶均为正整数", "check": "单位元唯一、逆元唯一、元素阶整除群阶"},
                {"id": "cosets-quotients", "title": "陪集、正规子群与商群", "signals": "coset、normal subgroup、quotient group、index", "route": "证明陪集分割；用gNg^{-1}=N或左右陪集判正规；再定义商运算", "conditions": "商群必须N正规；无限群指数/基数论证另行处理", "check": "商运算代表元无关，|G|=|N|[G:N]在有限情形成立"},
                {"id": "homomorphisms", "title": "同态、同构与结构定理", "signals": "homomorphism、kernel、image、isomorphism theorem", "route": "先证保持运算→求核像→用第一同构定理；再处理对应关系", "conditions": "核是正规子群/理想；诱导映射需良定义", "check": "核像闭合，商对象阶数/维数与目标吻合"},
                {"id": "actions-sylow", "title": "群作用、轨道与Sylow理论", "signals": "group action、orbit、stabilizer、class equation、Sylow", "route": "构造作用→轨道稳定子→类方程/计数；按Sylow同余与整除约束", "conditions": "作用公理成立；Sylow只针对有限群及素数幂分解", "check": "轨道大小和为集合大小，n_p≡1 mod p且n_p|m"},
                {"id": "rings-ideals", "title": "环、理想与商环", "signals": "ring、ideal、principal、prime/maximal ideal、quotient ring", "route": "逐项验证理想吸收性；用商映射和核；以商环是否整环/域判素/极大", "conditions": "交换性和单位元约定需声明；左/右/双边理想分清", "check": "商运算良定义，理想闭合且吸收，零因子与单位元复核"},
                {"id": "polynomials", "title": "多项式、整除与不可约性", "signals": "polynomial ring、irreducible、Eisenstein、Gauss lemma、factor", "route": "先看次数/根/模素数约化；再用Eisenstein或Gauss引理", "conditions": "底环是UFD/域的条件；模p约化须首项不被p消掉", "check": "因式次数与首尾系数重构，多项式因子乘回原式"},
                {"id": "fields-extensions", "title": "域扩张与最小多项式", "signals": "field extension、minimal polynomial、degree、algebraic、basis", "route": "求最小多项式→扩张次数→幂基/塔式法则→计算共轭", "conditions": "最小多项式在基域上首一不可约；简单代数扩张同构为F[x]/(m)", "check": "基的线性无关与张成，次数乘法和元素表示唯一性"},
                {"id": "finite-fields", "title": "有限域与初等Galois结构", "signals": "GF(q)、finite field、Frobenius、splitting field、Galois", "route": "写q=p^n→用不可约多项式构造→Frobenius与循环乘法群", "conditions": "有限域特征为素数，阶必为素数幂；Galois结论需正规且可分", "check": "元素满足x^q=x，乘法群阶q-1，子域阶对应整除关系"},
            ],
            "theorems": [
                {"name": "Lagrange定理", "claim": "有限群中子群阶整除群阶，元素阶整除群阶。", "conditions": "G有限且H≤G。", "use": "排除阶、计算陪集数。", "trap": "整除关系的逆命题一般错误；需Cauchy/Sylow等附加定理。"},
                {"name": "第一同构定理", "claim": "G/kerφ≅imφ；环、模等有对应版本。", "conditions": "φ为相应结构同态，诱导映射良定义。", "use": "识别商结构和计算阶。", "trap": "不能用任意子群代替同态核。"},
                {"name": "轨道-稳定子定理", "claim": "|Orb(x)|=[G:Stab(x)]，有限时|G|=|Orb(x)||Stab(x)|。", "conditions": "G作用于集合X。", "use": "计数轨道、共轭类和对称结构。", "trap": "不同轨道稳定子可能不同，不能全局固定一个。"},
                {"name": "Sylow定理", "claim": "Sylow p子群存在、互相共轭且其数目满足n_p≡1 mod p及n_p|m。", "conditions": "|G|=p^a m，p不整除m，G有限。", "use": "有限群结构与正规性。", "trap": "n_p=1才推出正规；同余/整除只是必要约束。"},
                {"name": "中国剩余/环分解", "claim": "两两互素理想时R/(∩I_i)≅∏R/I_i。", "conditions": "理想两两共最大I_i+I_j=R；有限族。", "use": "分解商环和有限交换环。", "trap": "普通集合互素或元素互素不能替代理想共最大。"},
                {"name": "极大理想与素理想判据", "claim": "交换含幺环中R/M为域当且仅当M极大；R/P为整环当且仅当P素。", "conditions": "R交换含1，理想为真理想。", "use": "判定商环结构。", "trap": "非交换环中这些等价需修改。"},
                {"name": "Gauss引理", "claim": "UFD R上本原多项式在R[x]不可约当且仅当在分式域上不可约。", "conditions": "R为UFD且讨论本原多项式。", "use": "在Z[x]与Q[x]间转移不可约性。", "trap": "非UFD底环不能无条件套用。"},
                {"name": "塔式法则", "claim": "[K:F]=[K:E][E:F]。", "conditions": "F⊆E⊆K且相关扩张次数有限。", "use": "计算扩张次数并排除子域。", "trap": "无限次数不能当普通整数相乘。"},
                {"name": "有限域结构", "claim": "每个p^n阶有限域存在且同构唯一，其乘法群循环。", "conditions": "p素数、n≥1。", "use": "构造有限域、求元素阶与子域。", "trap": "不存在非素数幂阶有限域。"},
            ],
            "invariants": ["运算封闭且单位/逆元属于底集", "商运算与代表元无关", "有限群的阶数整除约束满足", "同态核与像类型正确", "多项式因子乘回原式", "扩张基维数和塔式次数一致", "有限域阶为素数幂且乘法群阶q-1"],
            "forbidden": ["不得在未证正规时构造商群。", "不得把任意子群当同态核。", "不得把元素交换默认成群或环交换。", "不得只凭无根判高次多项式不可约。", "不得在未声明底环性质时使用UFD/PID/Euclidean结论。", "不得把Sylow数目的必要条件当作存在分类的充分条件。"],
            "tool_policy": ["有限结构可穷举验证公理、阶、同态和运算表，但证明须抽取结构理由。", "多项式工具用于因式分解、模p约化和乘回校验，不替代不可约性条件。", "群/域数据库式结论必须由题设允许的结构定理支持。"],
            "sources": [{"title": "Dummit & Foote, Abstract Algebra", "use": "群环域与结构定理主线"}, {"title": "Artin, Algebra", "use": "线性作用、域扩张与概念交叉校验"}],
        },
        {
            "folder": "complex_analysis",
            "skill_name": "solve-complex-analysis",
            "runtime_name": "complex_analysis",
            "category": "复分析",
            "subject": "complex_analysis",
            "subfields": ["complex_numbers_algebra", "complex_integral_residue"],
            "subject_aliases": [],
            "description": "Solve complex analysis problems involving holomorphic functions, Cauchy-Riemann equations, contour integrals, series, singularities, residues, analytic principles, and conformal maps. Use when complex differentiability or contour topology is essential to the requested result.",
            "tags": ["复分析", "holomorphic", "Cauchy", "Laurent", "residue", "conformal", "Möbius"],
            "activate": ["出现复可微、全纯、围道积分、Cauchy公式、Laurent级数、极点或留数。", "需要用最大模、辐角原理、Rouché或共形映射确定结果。"],
            "exclude": ["只做复数代数化简且不涉及解析结构时可由基础代数工具完成。", "Fourier/Laplace变换的纯实变量问题不因出现i而自动归入复分析。"],
            "scope": ["复数与复可微", "幂级数与解析函数", "复路径积分与Cauchy理论", "零点与奇点", "Laurent级数和留数", "最大模与解析原理", "共形映射与Möbius变换"],
            "topics": [
                {"id": "holomorphic-cr", "title": "复可微、全纯与Cauchy-Riemann", "signals": "complex differentiable、holomorphic、analytic、Cauchy-Riemann", "route": "写u+iv→检验偏导与CR→必要时用Wirtinger或极坐标形式", "conditions": "CR加一阶偏导连续可保证全纯；单点CR不足", "check": "沿两条方向差商一致，导数表达与u_x+iv_x吻合"},
                {"id": "series", "title": "幂级数、Taylor与Laurent展开", "signals": "power series、Taylor、Laurent、annulus of convergence", "route": "定位奇点→按区域选择几何级数展开→确定收敛环域", "conditions": "展开中心和环域必须声明；逐项微积分只在收敛域内部", "check": "乘回/代回函数，系数与奇点主部吻合"},
                {"id": "contour-cauchy", "title": "复路径积分与Cauchy定理/公式", "signals": "contour integral、closed curve、Cauchy integral formula、primitive", "route": "检查域、路径和奇点→用原函数/Cauchy定理/公式→处理绕数", "conditions": "全纯域与同伦条件；Cauchy公式点在曲线内部且路径定向正确", "check": "变形路径不穿过奇点，常数与2πi符号正确"},
                {"id": "singularities", "title": "零点、孤立奇点与分类", "signals": "removable、pole、essential、order of zero", "route": "求Laurent主部或极限→分可去/极点/本性→用零点阶", "conditions": "先确认奇点孤立；商函数需比较分子分母零点阶", "check": "乘(z-z0)^m后的极限，主部项数与分类一致"},
                {"id": "residues", "title": "留数、围道积分与实积分", "signals": "residue、pole、evaluate real integral、semicircle", "route": "列出围道内奇点→算留数→估计附加弧→取极限", "conditions": "围道定向、边界上无奇点或另作凹口主值处理；弧积分确实趋零", "check": "简单极点用两种公式复算，数值/实虚性质与原积分一致"},
                {"id": "analytic-principles", "title": "最大模、Liouville、开映射与Schwarz", "signals": "maximum modulus、Liouville、open mapping、Schwarz lemma", "route": "验证非恒定/有界/单位圆盘映射条件→套相应原则→分析等号", "conditions": "函数在相关连通域全纯；最大模需内部极值；Schwarz需f(0)=0且映入单位盘", "check": "常函数和边界情况单独处理，等号导致旋转形式"},
                {"id": "zeros-counting", "title": "辐角原理与Rouché定理", "signals": "number of zeros、argument principle、Rouche", "route": "选比较函数g→在边界证|f-g|<|g|→计零极点含重数", "conditions": "边界上函数无零/极点，围道简单闭合且定向明确", "check": "零点数为整数并与低阶/数值根粗检一致"},
                {"id": "conformal-maps", "title": "共形映射与Möbius变换", "signals": "conformal、Mobius、map disk/half-plane、cross ratio", "route": "用三点确定Möbius；分解平移旋转缩放反演；检查区域一侧", "conditions": "导数非零保证局部共形；Möbius矩阵行列式非零", "check": "边界圆/直线映到圆/直线，测试内部点确定正确半域"},
            ],
            "theorems": [
                {"name": "Cauchy积分定理", "claim": "适当域内全纯函数沿零伦闭曲线积分为0。", "conditions": "函数在曲线及其同伦填充区域全纯；简单版本要求单连通域。", "use": "路径无关、围道变形。", "trap": "域有洞或内部有奇点时不能直接归零。"},
                {"name": "Cauchy积分公式", "claim": "f^(n)(z0)=n!/(2πi)∮f(z)/(z-z0)^(n+1)dz。", "conditions": "f在曲线及内部全纯，z0在内部，正向简单闭曲线。", "use": "精确积分、导数估计。", "trap": "z0在外部时积分为0；多绕需乘绕数。"},
                {"name": "Morera定理", "claim": "连续函数若对每个三角形边界积分为0则全纯。", "conditions": "函数在域上连续，三角形及内部位于域中。", "use": "证明参数积分定义的函数全纯。", "trap": "仅对少数曲线积分为0不足。"},
                {"name": "留数定理", "claim": "闭围道积分等于2πi乘内部孤立奇点留数之和。", "conditions": "函数除有限孤立奇点外在区域全纯，围道不穿奇点。", "use": "复积分与实积分。", "trap": "漏计绕数、边界奇点或无穷远留数。"},
                {"name": "最大模原理", "claim": "非恒定全纯函数不能在域内取得局部最大模。", "conditions": "连通域上全纯且非恒定。", "use": "唯一性、有界性与边界估计。", "trap": "最小模需函数无零或对1/f使用。"},
                {"name": "Liouville定理", "claim": "整且有界的函数为常数。", "conditions": "在整个复平面全纯并全局有界。", "use": "代数基本定理等。", "trap": "只在半平面或条带有界不够。"},
                {"name": "Rouché定理", "claim": "边界上|f-g|<|g|时f与g在内部零点数相同。", "conditions": "f,g在围道及内部全纯，边界严格不等式成立。", "use": "计数零点含重数。", "trap": "非严格不等式或边界零点需额外处理。"},
                {"name": "Schwarz引理", "claim": "单位盘自映且f(0)=0时|f(z)|≤|z|、|f'(0)|≤1，等号时为旋转。", "conditions": "f全纯并映单位盘到自身。", "use": "共形映射唯一性与导数界。", "trap": "不固定0时应先用盘自同构归一化。"},
            ],
            "invariants": ["展开环域不跨奇点", "围道方向与绕数正确", "所有围道内奇点完整列出", "留数与极点阶匹配", "全纯定理的域连通/单连通条件核对", "共形映射内部点落在目标区域", "实积分答案实值性和符号合理"],
            "forbidden": ["不得只在一点满足CR就断言邻域全纯。", "不得在含奇点的洞域无条件使用Cauchy定理。", "不得把Taylor展开用于跨越最近奇点的区域。", "不得忽略边界上的极点和主值处理。", "不得只映射边界而不验证内部落在哪一侧。"],
            "tool_policy": ["符号工具可做Laurent展开、留数和代数化简，但必须由手工奇点清单约束。", "数值围道积分只做符号与常数复核。", "绘图不能证明全纯、单射或共形；须用导数和全局映射论证。"],
            "sources": [{"title": "Ahlfors, Complex Analysis", "use": "Cauchy理论、解析原理与映射"}, {"title": "Conway, Functions of One Complex Variable", "use": "奇点、级数与严谨条件交叉校验"}],
        },
        {
            "folder": "ordinary_differential_equations",
            "skill_name": "solve-ordinary-differential-equations",
            "runtime_name": "ordinary_differential_equations",
            "category": "常微分方程",
            "subject": "ordinary_differential_equations",
            "subfields": ["ordinary_differential_equations"],
            "subject_aliases": [],
            "description": "Solve ordinary differential equations including first-order equations, higher-order linear equations, systems, existence and uniqueness, phase-plane analysis, stability, series solutions, Laplace transforms, Green functions, and boundary-value problems. Use when derivatives are with respect to one independent variable and initial or boundary data govern the solution.",
            "tags": ["常微分方程", "ODE", "initial-value", "stability", "Laplace", "Sturm-Liouville", "phase-plane"],
            "activate": ["未知函数只对一个独立变量求导，目标是通解、特解、存在唯一性或稳定性。", "出现初值、边值、相平面、Laplace变换或Sturm-Liouville结构。"],
            "exclude": ["含多个自变量的偏导数方程转偏微分方程。", "只要求离散时间差分迭代或数值格式误差时转数值分析。"],
            "scope": ["存在唯一性", "一阶可分离/线性/恰当/Bernoulli方程", "高阶线性方程", "线性系统", "定性与稳定性", "幂级数和Frobenius", "Laplace与Green函数", "边值与Sturm-Liouville"],
            "topics": [
                {"id": "existence-uniqueness", "title": "初值问题存在唯一性", "signals": "existence、uniqueness、Picard、Lipschitz、maximal interval", "route": "化为一阶系统→检查连续/Lipschitz→给局部解与最大延拓区间", "conditions": "f对变量连续给存在；对y局部Lipschitz给局部唯一；全局还需增长控制", "check": "候选解满足方程与初值，奇点/爆破解释最大区间"},
                {"id": "first-order", "title": "一阶可分离、线性与Bernoulli", "signals": "separable、linear first order、Bernoulli、homogeneous substitution", "route": "辨结构→分离或积分因子→处理被除掉的平衡解→代初值", "conditions": "除以y或函数前单独检查零解；积分因子区间不跨系数奇点", "check": "直接求导回代，初值和定义域完整"},
                {"id": "exact-special", "title": "恰当方程与特殊代换", "signals": "exact equation、integrating factor、Riccati、Clairaut", "route": "检验M_y=N_x→构造势函数；不恰当时找只依赖单变量积分因子或已知特解代换", "conditions": "区域单连通或局部讨论；积分因子形式条件满足", "check": "势函数偏导恢复M,N，奇解包络单独验证"},
                {"id": "linear-higher", "title": "高阶线性方程", "signals": "characteristic equation、variation of parameters、undetermined coefficients", "route": "先齐次基本解→按非齐次结构选待定系数/参数变易→叠加并代数据", "conditions": "线性系数连续；共振时试探式乘足够次x", "check": "Wronskian与解空间维数，代回微分算子"},
                {"id": "systems", "title": "线性系统与矩阵指数", "signals": "x'=Ax、fundamental matrix、matrix exponential、Jordan", "route": "求基本矩阵e^{At}；用谱/Jordan或Cayley-Hamilton；参数变易处理外力", "conditions": "常系数或时变系数区分；基本矩阵必须可逆", "check": "Φ'=AΦ、Φ(0)=I，初值和实解组合正确"},
                {"id": "qualitative-stability", "title": "相平面、自治系统与稳定性", "signals": "equilibrium、phase portrait、Lyapunov、linearization、limit cycle", "route": "求平衡点→线性化谱分类→临界情形用Lyapunov/非线性项→画不变量", "conditions": "Hartman-Grobman需双曲平衡；Lyapunov函数需正定且导数符号条件", "check": "轨线不能交叉，方向场、零流线和守恒量一致"},
                {"id": "series-solutions", "title": "幂级数与Frobenius方法", "signals": "power series solution、regular singular、indicial equation", "route": "分类普通/正则奇点→代级数→对齐幂次→指标方程与递推", "conditions": "系数解析或满足正则奇点条件；根差整数时第二解需特殊处理", "check": "前若干系数代回，收敛半径受最近奇点限制"},
                {"id": "laplace-green", "title": "Laplace变换、卷积与Green函数", "signals": "Laplace transform、impulse、convolution、Green function", "route": "变换导数并代初值→代数求Y(s)→部分分式/卷积逆变换", "conditions": "函数分段连续且指数阶；脉冲用分布约定；Green函数满足边界/跳跃条件", "check": "初值定理、反变换回代、Green函数导数跳跃"},
                {"id": "boundary-sturm", "title": "边值问题与Sturm-Liouville", "signals": "boundary value、eigenvalue ODE、Sturm-Liouville、orthogonality", "route": "写自伴形式→求特征值条件→正交展开→处理非齐次兼容性", "conditions": "正则S-L需p>0,w>0及分离自伴边界条件；奇异问题另论", "check": "边界条件、正交权w、特征值实性与符号"},
            ],
            "theorems": [
                {"name": "Picard-Lindelöf定理", "claim": "局部连续且对y局部Lipschitz时初值问题局部存在唯一解。", "conditions": "在初始点邻域f连续并对y满足局部Lipschitz。", "use": "判断唯一性及不相交性。", "trap": "仅连续只保证Peano存在，不保证唯一。"},
                {"name": "线性方程存在唯一性", "claim": "系数连续的n阶线性初值问题在区间上有唯一解。", "conditions": "最高阶系数非零并标准化后系数、外力连续。", "use": "确定解空间维数和全区间延拓。", "trap": "跨过最高阶系数零点时结论失效。"},
                {"name": "Abel恒等式", "claim": "Wronskian满足W(t)=W(t0)exp(-∫p_{n-1})。", "conditions": "标准n阶齐次线性方程，系数连续。", "use": "判断基本解线性无关。", "trap": "一般非线性方程没有此公式。"},
                {"name": "参数变易公式", "claim": "线性系统解为Φ(t)[c+∫Φ^{-1}(s)g(s)ds]。", "conditions": "Φ为可逆基本矩阵，A,g连续。", "use": "构造非齐次特解。", "trap": "积分常数与初值上下限不能重复计入。"},
                {"name": "线性化稳定性", "claim": "平衡点Jacobian所有特征值实部负则局部渐近稳定；有正实部则不稳定。", "conditions": "自治系统足够光滑且平衡点双曲时分类完整。", "use": "局部相图与稳定性。", "trap": "存在零实部特征值时线性化通常不定。"},
                {"name": "Lyapunov直接法", "claim": "正定V且轨线导数非正给稳定；适当负定给渐近稳定。", "conditions": "邻域内V连续可微、V(0)=0、正定，导数条件成立。", "use": "处理临界与非线性稳定。", "trap": "半负定只保证稳定时需额外LaSalle条件求渐近性。"},
                {"name": "Laplace导数公式", "claim": "L[y^(n)]=s^nY-Σs^{n-1-k}y^(k)(0+)。", "conditions": "函数及导数满足分段连续、指数阶等条件。", "use": "含初值和脉冲的线性方程。", "trap": "漏掉初值项或左右极限。"},
                {"name": "Sturm-Liouville谱性质", "claim": "正则自伴问题特征值实、特征函数按权正交并形成适当完备系。", "conditions": "正则区间，p,w正，系数连续且边界条件自伴。", "use": "边值问题和展开。", "trap": "非自伴或奇异问题不能直接照搬全部结论。"},
            ],
            "invariants": ["解代回微分方程与全部初/边值", "除法前保留可能丢失的平衡解", "解的定义区间不跨系数奇点", "线性解空间维数正确", "矩阵基本解满足Φ'=AΦ且可逆", "稳定性结论与特征值实部/ Lyapunov条件一致", "级数幂次和指标根处理完整"],
            "forbidden": ["不得除以未知函数后遗漏零解。", "不得只写形式积分而不处理定义域和常数。", "不得在非双曲平衡点仅凭线性化下结论。", "不得把局部存在唯一性说成全局。", "不得把初值问题与边值问题的唯一性条件混用。", "不得忽略共振和重根导致的乘x因子。"],
            "tool_policy": ["CAS可验证积分、特征根和回代，但必须保留定义域与分支。", "相图数值轨线只做定性复核，不证明全局稳定或不存在周期轨。", "边值特征值问题先保留精确特征方程，再给数值根。"],
            "sources": [{"title": "Teschl, Ordinary Differential Equations and Dynamical Systems", "use": "存在唯一性、线性系统与定性理论"}, {"title": "Boyce & DiPrima, Elementary Differential Equations", "use": "标准解法、Laplace与边值问题"}],
        },
        {
            "folder": "statistical_inference",
            "skill_name": "solve-statistical-inference",
            "runtime_name": "statistical_inference",
            "category": "统计推断",
            "subject": "probability_statistics",
            "subfields": ["statistical_inference"],
            "subject_aliases": [],
            "description": "Solve statistical inference problems on sampling distributions, sufficiency, point estimation, maximum likelihood, confidence intervals, hypothesis tests, likelihood ratios, asymptotics, and Bayesian inference. Use when observed data are used to learn an unknown parameter or choose between statistical hypotheses.",
            "tags": ["统计推断", "estimation", "MLE", "confidence-interval", "hypothesis-test", "likelihood", "Bayesian"],
            "activate": ["由样本估计未知参数、构造置信区间、检验假设或比较决策规则。", "题面出现似然、充分统计量、Fisher信息、p值、功效、后验或先验。"],
            "exclude": ["参数已知且只求随机变量概率或分布，转概率论。", "以线性模型系数、ANOVA表、残差诊断为核心，转线性回归。"],
            "scope": ["抽样分布与充分性", "矩估计与最大似然", "估计量评价与Fisher信息", "置信区间", "Neyman-Pearson与似然比检验", "p值与功效", "渐近推断", "Bayesian推断"],
            "topics": [
                {"id": "sampling-sufficiency", "title": "抽样分布、充分性与完备性", "signals": "sufficient、complete statistic、factorization、ancillary", "route": "写联合密度/pmf→因子分解找统计量→按定义判充分/完备", "conditions": "支撑集是否依参数决定因子分解形式；完备性要求对所有参数", "check": "统计量分布可复算，条件分布不含参数"},
                {"id": "point-estimation", "title": "矩估计与最大似然", "signals": "method of moments、maximum likelihood、score", "route": "写参数空间和likelihood→取log→求内部临界点并检查边界/不可微点", "conditions": "样本机制与支撑集正确；MLE在重参数下不变但需处理多值", "check": "候选在参数空间，比较边界似然，score期望条件核对"},
                {"id": "estimator-quality", "title": "无偏、一致、有效与风险", "signals": "unbiased、MSE、consistent、efficient、UMVU、Fisher information", "route": "算偏差/方差/MSE→用LLN或概率界证一致→用信息界或充分完备统计量判最优", "conditions": "Cramér-Rao正则性、参数可微性和支撑独立；Lehmann-Scheffé需完全充分", "check": "MSE=Var+bias²，极限和参数范围一致"},
                {"id": "confidence-intervals", "title": "枢轴量与置信区间", "signals": "confidence interval、pivot、coverage、sample size", "route": "构造分布不含参数的枢轴量→写概率事件→按参数单调性反解", "conditions": "区分已知/未知方差、单侧/双侧及精确/渐近区间", "check": "端点顺序、置信水平、尺度和覆盖事件方向"},
                {"id": "hypothesis-tests", "title": "经典检验、p值与错误概率", "signals": "null/alternative、p-value、type I/II、power、critical region", "route": "定H0/H1→选统计量和拒绝域→校准size→算p值/功效", "conditions": "单侧双侧事前确定；复合H0的size取上确界；p值不是H0概率", "check": "拒绝域方向与备择一致，H0下错误率≤α"},
                {"id": "np-lrt", "title": "Neyman-Pearson与似然比检验", "signals": "most powerful、likelihood ratio、UMP、GLRT", "route": "简单对简单按LR排序；复合问题找单调似然比或构造广义LR", "conditions": "NP仅直接给简单假设；随机化用于离散边界精确size", "check": "阈值由H0分布校准，LR方向不倒置"},
                {"id": "asymptotics", "title": "渐近分布与大样本推断", "signals": "asymptotic normal、delta method、Wald、score test", "route": "确定一致估计→Taylor/CLT→Delta/Slutsky→标准化统计量", "conditions": "可识别、真值内点、信息正定与正则性；边界/奇异模型另论", "check": "√n尺度、信息矩阵方向和自由度正确"},
                {"id": "bayesian", "title": "Bayesian参数推断", "signals": "prior、posterior、conjugate、Bayes estimator、credible interval", "route": "prior×likelihood→识别核并归一化→按损失取后验决策→预测积分", "conditions": "先验必须适当或证明后验适当；可信区间不等同频率覆盖", "check": "后验归一、超参数更新、后验预测积分为1"},
            ],
            "theorems": [
                {"name": "Neyman-Fisher因子分解", "claim": "受控测度族中T充分当且仅当联合密度分解为gθ(T(x))h(x)。", "conditions": "存在共同支配测度；支撑依参数时需谨慎。", "use": "识别充分统计量。", "trap": "因子分解只给充分，不自动给最小充分或完备。"},
                {"name": "Rao-Blackwell定理", "claim": "对充分统计量条件化不会增加凸损失风险，平方损失下方差不增。", "conditions": "原估计量可积/二阶可积，T充分。", "use": "改进无偏估计。", "trap": "条件化对象不充分时仍可能改善，但不能援引该定理保证。"},
                {"name": "Lehmann-Scheffé定理", "claim": "完全充分统计量的任意无偏函数是唯一UMVU估计。", "conditions": "统计量同时充分、完备，估计量无偏且可积。", "use": "证明UMVU与唯一性。", "trap": "仅充分不够。"},
                {"name": "Cramér-Rao下界", "claim": "正则无偏估计方差至少为参数函数导数平方除以Fisher信息。", "conditions": "可交换微分积分、支撑通常不依参数、信息有限正值等正则条件。", "use": "评价效率。", "trap": "非正则模型和有偏估计需修改下界。"},
                {"name": "Neyman-Pearson引理", "claim": "简单H0对简单H1的给定size检验中LR检验最强。", "conditions": "两假设简单；阈值及必要随机化使size为α。", "use": "构造最强检验。", "trap": "不能直接宣称复合备择下UMP。"},
                {"name": "单调似然比定理", "claim": "一参数族具有单调似然比时可得相应单侧UMP检验。", "conditions": "统计量上的LR单调及参数有序。", "use": "指数族单侧检验。", "trap": "双侧备择通常无同样UMP结论。"},
                {"name": "MLE渐近正态性", "claim": "正则模型下√n(θhat-θ0)渐近N(0,I^{-1})。", "conditions": "可识别、真值内点、光滑、信息正定及一致性等。", "use": "Wald区间和检验。", "trap": "边界、混合模型、弱识别时可失效。"},
                {"name": "Delta方法", "claim": "√n(T_n-θ)→N(0,σ²)时，若g'(θ)≠0，则√n(g(T_n)-g(θ))→N(0,g'(θ)²σ²)。", "conditions": "g在θ可微；导数为0时需高阶版本。", "use": "函数参数的渐近分布。", "trap": "忘记梯度或协方差矩阵的夹乘。"},
                {"name": "Bayes公式与共轭更新", "claim": "后验与先验乘似然成正比，归一化给完整分布。", "conditions": "联合模型明确，边际似然有限正。", "use": "后验、预测与Bayes估计。", "trap": "只写分布核时不能漏掉支持集和归一化适当性。"},
            ],
            "invariants": ["likelihood基于样本而参数是变量", "候选估计量位于参数空间", "MSE分解正确", "置信区间覆盖概率的随机性对象正确", "检验size在H0下控制", "p值方向与备择一致", "渐近标准化尺度与信息矩阵正确", "后验和预测分布归一化"],
            "forbidden": ["不得把似然当作参数上的概率密度。", "不得只解score=0而忽略参数边界和全局最大。", "不得把置信度解释为固定参数落入已观测区间的概率。", "不得把p值解释为H0为真的概率。", "不得将NP简单假设结论无条件推广到复合假设。", "不得在非正则模型照搬常规渐近卡方/正态。"],
            "tool_policy": ["符号微分可求score/Hessian/Fisher信息，但必须独立检查支撑和正则性。", "精确分布优先于渐近近似；若用近似说明样本量和误差来源。", "数值优化记录参数变换、边界、初值与全局性检查。"],
            "sources": [{"title": "Casella & Berger, Statistical Inference", "use": "估计、区间、检验与渐近主线"}, {"title": "Lehmann & Romano, Testing Statistical Hypotheses", "use": "NP、UMP与检验条件交叉校验"}],
        },
    ]
)


SUBJECTS.extend(
    [
        {
            "folder": "functional_analysis",
            "skill_name": "solve-functional-analysis",
            "runtime_name": "functional_analysis",
            "category": "泛函分析",
            "subject": "functional_analysis",
            "subfields": ["functional_analysis"],
            "subject_aliases": [],
            "description": "Solve functional analysis problems on normed and Banach spaces, bounded operators, duality, Hahn-Banach, uniform boundedness, open and closed graph theorems, Hilbert spaces, compact operators, Fredholm theory, and spectra. Use when infinite-dimensional topology, completeness, bounded linear maps, or operator structure is essential.",
            "tags": ["泛函分析", "Banach", "Hilbert", "bounded-operator", "dual", "compact-operator", "spectrum"],
            "activate": ["出现赋范/Banach/Hilbert空间、有界线性算子、对偶、弱收敛、紧算子或谱。", "论证依赖完备性、Baire范畴、投影、泛函表示或算子范数。"],
            "exclude": ["有限维矩阵、基和特征值的常规计算转高等代数。", "只涉及Lp可积性而没有空间/算子结构时转测度积分。"],
            "scope": ["赋范空间与完备性", "有界算子与对偶", "Hahn-Banach", "三大基本定理", "Hilbert空间", "弱拓扑", "紧算子与Fredholm", "谱理论基础"],
            "topics": [
                {"id": "normed-banach", "title": "赋范空间、Banach空间与完备性", "signals": "normed space、Banach、Cauchy sequence、equivalent norms", "route": "验证范数→识别Cauchy序列→构造极限并证仍在空间；有限维用范数等价", "conditions": "底域与范数明确；子空间完备当且仅当在Banach空间中闭", "check": "极限同时满足点态/范数条件，反例检查未闭子空间"},
                {"id": "bounded-operators", "title": "有界线性算子与算子范数", "signals": "bounded linear operator、continuous linear map、operator norm", "route": "先证线性→找统一范数界→由单位球上确界求范数→核像分析", "conditions": "线性映射连续等价于有界；只在一点连续亦可推出处处连续", "check": "齐次缩放、单位向量逼近上确界、复合范数次乘性"},
                {"id": "dual-hahn-banach", "title": "对偶空间与Hahn-Banach", "signals": "dual space、linear functional、extension、separation", "route": "在子空间定义泛函→验证支配次线性函数/范数界→延拓→用分离构造", "conditions": "实/复版本不同；延拓保持范数需要线性泛函有界", "check": "延拓在原子空间一致，范数上下界相等"},
                {"id": "fundamental-theorems", "title": "一致有界、开映射与闭图", "signals": "uniform boundedness、open mapping、closed graph、inverse theorem", "route": "先验证Banach条件→将点态有界/满射/闭图转成统一范数结论", "conditions": "定义域或值域的完备性按定理要求逐项核对；算子线性有界/闭", "check": "缺失完备性的经典反例，结论常数是否真正统一"},
                {"id": "hilbert", "title": "Hilbert空间、正交投影与Riesz表示", "signals": "inner product、orthogonal projection、Riesz representation、adjoint", "route": "用投影定理分解x=m+m⊥→构造代表向量→处理伴随", "conditions": "子空间必须闭才能保证最近点；泛函有界；复内积线性槽约定明确", "check": "P²=P、P*=P、残差正交、范数等式"},
                {"id": "weak-convergence", "title": "弱/弱星收敛与对偶性", "signals": "weak convergence、weak-star、reflexive、Banach-Alaoglu", "route": "按所有连续线性泛函测试弱收敛；用有界性和紧致性抽取子列", "conditions": "弱与弱星拓扑区分；序列紧致与一般紧致在不可分情形不同", "check": "弱收敛序列必范数有界，范数下半连续"},
                {"id": "compact-fredholm", "title": "紧算子与Fredholm理论", "signals": "compact operator、Fredholm alternative、finite rank、integral operator", "route": "把有界序列映为有收敛子列→用有限秩逼近/Arzelà-Ascoli→分析I-K", "conditions": "空间完备性和算子紧性；Fredholm替代通常针对紧算子及特定空间", "check": "单位球像相对紧，核有限维，非零谱点特征向量存在"},
                {"id": "spectrum", "title": "谱、预解式与谱半径", "signals": "spectrum、resolvent、spectral radius、self-adjoint、normal operator", "route": "判断λI-T可逆且逆有界→分点/连续/剩余谱→用谱半径公式", "conditions": "Banach代数元素或有界算子；自伴/正规结论只在Hilbert空间", "check": "谱非空紧致，包含于||T||圆盘；有限维退化为特征值"},
            ],
            "theorems": [
                {"name": "Hahn-Banach定理", "claim": "受次线性泛函支配的线性泛函可延拓；赋范版可等范数延拓。", "conditions": "实版本由次线性支配，复版本需相应处理；原泛函线性且受控。", "use": "构造范数泛函、分离点与闭子空间。", "trap": "延拓通常不唯一，也不自动给向量值算子延拓。"},
                {"name": "一致有界原理", "claim": "Banach空间上算子族若逐点有界，则算子范数一致有界。", "conditions": "定义域是Banach，算子为连续线性映射。", "use": "从点态控制得到统一常数。", "trap": "定义域不完备时可能失败。"},
                {"name": "开映射定理", "claim": "Banach空间间的满射有界线性算子是开映射。", "conditions": "定义域和值域均Banach，算子线性有界且满射。", "use": "逆映射有界与商范数。", "trap": "非满射或非完备不能直接用。"},
                {"name": "闭图定理", "claim": "Banach空间间处处定义的线性算子若图闭则有界。", "conditions": "定义域和值域Banach，算子定义在整个定义域。", "use": "无需直接估计证明有界。", "trap": "稠密但非全域定义的闭算子可无界。"},
                {"name": "Hilbert投影定理", "claim": "闭凸集有唯一最近点；闭子空间给正交分解H=M⊕M⊥。", "conditions": "Hilbert空间，集合非空闭凸；正交分解取闭线性子空间。", "use": "最小二乘和投影。", "trap": "非闭子空间最近点可能不存在。"},
                {"name": "Riesz表示定理", "claim": "Hilbert空间每个连续线性泛函唯一表示为与某向量的内积。", "conditions": "Hilbert空间；复内积线性槽约定明确。", "use": "识别对偶与伴随。", "trap": "一般Banach空间的对偶不等同自身。"},
                {"name": "Banach-Alaoglu定理", "claim": "对偶空间闭单位球在弱星拓扑下紧。", "conditions": "任意赋范空间的对偶，使用弱星拓扑。", "use": "抽取弱星收敛子网/在可分条件下子列。", "trap": "不能直接说其范数紧或总有弱星收敛子列。"},
                {"name": "紧算子谱定理", "claim": "无限维上紧算子的非零谱点是有限重特征值，唯一可能聚点为0。", "conditions": "复Banach空间上的紧算子；自伴时有更强正交分解。", "use": "Fredholm方程和谱分解。", "trap": "0未必是特征值但常在谱中。"},
            ],
            "invariants": ["空间完备性在使用Baire类定理前确认", "算子线性、有界、定义域和值域明确", "弱/弱星/范数收敛不混淆", "投影残差正交", "紧性指相对紧像而非仅有界", "谱结论与有限维特例一致", "复内积线性槽约定一致"],
            "forbidden": ["不得把有限维直觉无条件推广到无限维。", "不得把有界集合当作相对紧集合。", "不得在非Banach空间套用三大基本定理。", "不得把闭算子自动当有界算子。", "不得由弱收敛推出范数收敛。", "不得把所有谱点都当特征值。"],
            "tool_policy": ["有限截断矩阵只能提供候选或反例线索，不能证明无限维结论。", "符号工具可验证具体积分算子或正交系统，但必须独立证明有界/紧性。", "范数上界与可达下界分别给出，不能只报数值优化结果。"],
            "sources": [{"title": "Conway, A Course in Functional Analysis", "use": "Banach/Hilbert空间、算子与谱"}, {"title": "Rudin, Functional Analysis", "use": "基本定理、对偶与拓扑条件交叉校验"}],
        },
        {
            "folder": "linear_regression",
            "skill_name": "solve-linear-regression",
            "runtime_name": "linear_regression",
            "category": "线性回归",
            "subject": "probability_statistics",
            "subfields": ["linear_regression"],
            "subject_aliases": [],
            "description": "Solve linear regression problems involving simple and multiple least squares, matrix formulations, inference, ANOVA, nested-model tests, prediction, diagnostics, leverage and influence, weighted or generalized least squares, robust covariance, and model specification. Use when a linear model connects a response to predictors and the requested result concerns coefficients, fit, uncertainty, or diagnostics.",
            "tags": ["线性回归", "OLS", "ANOVA", "prediction", "diagnostics", "WLS", "GLS", "robust-SE"],
            "activate": ["出现响应变量、设计矩阵、回归系数、残差、R²、ANOVA、置信/预测区间。", "要求比较嵌套线性模型、诊断异常点或处理异方差/相关误差。"],
            "exclude": ["仅求一般多元正态分布或估计理论，转概率论/统计推断。", "只有线性方程组求解而无统计误差模型，转高等代数。"],
            "scope": ["一元与多元OLS", "矩阵投影", "系数推断", "ANOVA与模型比较", "预测", "残差与影响诊断", "WLS/GLS", "稳健协方差与模型设定"],
            "topics": [
                {"id": "simple-ols", "title": "一元线性回归与最小二乘", "signals": "slope、intercept、simple regression、correlation、Sxx/Sxy", "route": "中心化x,y→b1=Sxy/Sxx→b0=ybar-b1xbar→分解SST", "conditions": "Sxx>0；误差均值零给无偏，正态性只为精确小样本推断", "check": "残差和及x加权残差和为0，拟合线过样本均值点"},
                {"id": "matrix-ols", "title": "多元线性模型与矩阵最小二乘", "signals": "design matrix、normal equations、hat matrix、rank", "route": "写y=Xβ+ε→判断秩→解正规方程/广义逆→投影分解", "conditions": "唯一OLS需X满列秩；秩亏时只可估函数与最小范数约定分清", "check": "X' e=0、H²=H=H'、拟合值在col(X)"},
                {"id": "coefficient-inference", "title": "回归系数检验与置信区间", "signals": "standard error、t test、confidence interval、contrast", "route": "估σ²→算(X'X)^{-1}→构造t/F统计量→给自由度", "conditions": "精确t/F需正态同方差独立误差；渐近稳健版本条件不同", "check": "标准误非负、自由度n-rank(X)、t²与单参数F一致"},
                {"id": "anova-models", "title": "ANOVA、嵌套模型与模型选择", "signals": "ANOVA table、partial F、nested models、AIC/BIC、adjusted R2", "route": "按投影分解平方和→比较RSS差与自由度→校准F；信息准则按同一likelihood", "conditions": "F检验模型必须嵌套且误差假设一致；顺序平方和依列进入顺序", "check": "SST=SSR+SSE（含截距情形），df相加，总/部分F关系正确"},
                {"id": "prediction", "title": "均值响应与新观测预测", "signals": "confidence band、prediction interval、new observation", "route": "x0'βhat为中心→区分均值响应方差与新观测额外σ²→构造区间", "conditions": "x0编码与设计矩阵一致；外推风险单独说明", "check": "预测区间不窄于同点均值置信区间"},
                {"id": "diagnostics", "title": "残差、异常点、杠杆与影响", "signals": "studentized residual、leverage、Cook distance、influence", "route": "算H对角元→内部/外部学生化残差→Cook/DFFITS→联合解释", "conditions": "大残差、杠杆和影响是不同概念；阈值仅为筛查", "check": "0≤h_ii≤1且Σh_ii=p，删除点公式与重拟合复核"},
                {"id": "heteroskedasticity", "title": "WLS、GLS与稳健协方差", "signals": "heteroskedastic、weighted least squares、GLS、sandwich、HC", "route": "给定Σ时白化→GLS；仅异方差未知时OLS系数配sandwich协方差", "conditions": "权重通常为误差方差倒数；稳健SE需要相应大样本条件", "check": "Σ正定，变换后误差协方差为标量I，权重尺度不改变系数"},
                {"id": "specification", "title": "共线性、变量编码与模型设定", "signals": "multicollinearity、VIF、dummy variable、interaction、transformation", "route": "检查秩/条件数→处理基准水平→层级原则加入交互→残差图诊断函数形式", "conditions": "虚拟变量避免完全共线；变换后的解释尺度需还原", "check": "设计矩阵列数与秩，预测在编码变换前后一致"},
            ],
            "theorems": [
                {"name": "最小二乘投影", "claim": "OLS拟合值是y到col(X)的正交投影。", "conditions": "有限维欧氏内积；秩亏时拟合值唯一但系数可不唯一。", "use": "正规方程、平方和分解。", "trap": "X'X不可逆时不能直接写逆矩阵。"},
                {"name": "Gauss-Markov定理", "claim": "在均值零、同方差不相关误差下OLS是线性无偏估计量中方差最小。", "conditions": "Eε=0，Varε=σ²I，X固定且目标可估；不要求正态。", "use": "说明BLUE。", "trap": "BLUE不等于所有估计量中最优，也不保证MLE。"},
                {"name": "正态线性模型分布", "claim": "βhat正态，SSE/σ²为卡方且与βhat独立。", "conditions": "ε~N(0,σ²I)，X固定，秩r。", "use": "精确t/F区间检验。", "trap": "非正态小样本不能无条件用精确分布。"},
                {"name": "Cochran定理", "claim": "正态向量的正交幂等二次型给独立卡方分量。", "conditions": "相关投影矩阵对称幂等且彼此正交，秩和正确。", "use": "ANOVA平方和分布。", "trap": "非正交或非幂等分解不成立。"},
                {"name": "部分F检验", "claim": "嵌套模型额外q个参数的RSS下降按q归一化，与全模型MSE之比服从F。", "conditions": "模型嵌套，正态同方差误差，限制线性独立。", "use": "检验一组系数。", "trap": "非嵌套模型不能用该F公式。"},
                {"name": "Frisch-Waugh-Lovell定理", "claim": "控制其他变量后的目标系数等于残差化y对残差化x的回归系数。", "conditions": "同一OLS模型及相容秩条件。", "use": "解释偏回归和分块计算。", "trap": "残差化步骤必须对y和目标x使用同一控制变量。"},
                {"name": "广义最小二乘", "claim": "已知正定Σ时βhat_GLS=(X'Σ^{-1}X)^{-1}X'Σ^{-1}y为相应BLUE。", "conditions": "Eε=0、Varε=σ²Σ，Σ已知正定且变换后设计满秩。", "use": "相关/异方差误差。", "trap": "把方差本身当权重而非逆方差会反向加权。"},
                {"name": "sandwich协方差", "claim": "异方差下OLS渐近协方差可由(X'X)^{-1}X'ΩX(X'X)^{-1}估计。", "conditions": "均值模型正确、独立或相应弱相关及大样本正则条件；Ω估计版本明确。", "use": "HC稳健标准误。", "trap": "稳健SE不修复遗漏变量、内生性或错误均值函数。"},
            ],
            "invariants": ["X维度、秩和参数数目一致", "正规方程X'e=0", "帽子矩阵对称幂等且trace等于秩", "平方和与自由度分解正确", "检验统计量与备择方向一致", "预测区间包含额外观测噪声", "杠杆值范围与总和正确", "WLS/GLS协方差矩阵正定"],
            "forbidden": ["不得把相关性解释为因果关系。", "不得在秩亏时直接求(X'X)^{-1}。", "不得把高R²当作模型正确证据。", "不得混淆置信区间与预测区间。", "不得把稳健标准误说成修复内生性。", "不得只依赖自动阈值删除异常点。"],
            "tool_policy": ["矩阵工具必须报告秩、条件数、残差与自由度。", "统计软件结果需与公式中的编码、基准水平、权重和协方差类型一致。", "图形诊断与数值指标联合使用，任何删点分析都保留敏感性比较。"],
            "sources": [{"title": "Montgomery, Peck & Vining, Introduction to Linear Regression Analysis", "use": "OLS、诊断和模型构建"}, {"title": "Weisberg, Applied Linear Regression", "use": "矩阵推断、影响分析与应用解释"}],
        },
        {
            "folder": "partial_differential_equations",
            "skill_name": "solve-partial-differential-equations",
            "runtime_name": "partial_differential_equations",
            "category": "偏微分方程",
            "subject": "partial_differential_equations",
            "subfields": ["partial_differential_equations"],
            "subject_aliases": [],
            "description": "Solve partial differential equation problems involving first-order characteristics, elliptic, parabolic, and hyperbolic equations, boundary and initial conditions, separation of variables, Fourier expansions, Green functions, maximum principles, energy methods, and introductory weak solutions. Use when an unknown function depends on multiple independent variables and partial derivatives determine the model.",
            "tags": ["偏微分方程", "PDE", "Laplace", "Poisson", "heat", "wave", "characteristics", "Fourier", "Green"],
            "activate": ["未知函数依赖两个或更多自变量且方程含偏导数。", "出现椭圆/抛物/双曲分类、初边值问题、分离变量、Green函数或能量估计。"],
            "exclude": ["只有一个独立变量的微分方程转常微分方程。", "主要要求离散网格格式、稳定域和数值误差时转数值分析。"],
            "scope": ["一阶特征线", "二阶方程分类与标准形", "Laplace/Poisson方程", "热方程", "波动方程", "分离变量与Fourier", "Green函数和基本解", "最大原理、能量法与弱解基础"],
            "topics": [
                {"id": "first-order", "title": "一阶PDE与特征线", "signals": "first-order PDE、characteristic curves、transport、Hamilton-Jacobi", "route": "写特征ODE系统→沿特征求u→由初始流形反解参数→检查交叉/冲击", "conditions": "初始曲线非特征以保证局部唯一；非线性方程光滑解可能有限时破裂", "check": "候选解代回PDE与初始数据，特征Jacobian不为0"},
                {"id": "classification", "title": "二阶PDE分类与标准形", "signals": "elliptic、parabolic、hyperbolic、discriminant、canonical form", "route": "提取主部矩阵→用判别式/特征值分类→线性变换消混合项", "conditions": "分类逐点进行；低阶项不决定主类型；变量系数可能改变类型", "check": "变换Jacobian非零，主部惯性指数保持"},
                {"id": "elliptic", "title": "Laplace/Poisson方程与椭圆边值", "signals": "Laplace equation、Poisson equation、Dirichlet、Neumann、harmonic", "route": "选择平均值/最大原理、分离变量、Green函数或能量法；处理兼容性", "conditions": "域正则性、边界条件类型；纯Neumann需源项与边界通量兼容且解差常数", "check": "边界值、调和性/源项、积分兼容条件"},
                {"id": "heat", "title": "热方程与抛物型初边值问题", "signals": "heat equation、diffusion、initial-boundary、maximum principle", "route": "空间特征函数展开→时间指数衰减→按初值求系数；或用热核卷积", "conditions": "边界条件确定空间算子谱；初边数据相容性影响经典解正则性", "check": "t=0恢复初值，边界恒满足，能量随时间不增"},
                {"id": "wave", "title": "波动方程与双曲型问题", "signals": "wave equation、d'Alembert、finite propagation、energy", "route": "一维用d'Alembert/反射；有界域用特征展开；能量法证唯一性", "conditions": "需要位移和速度两组初值；边界/初值相容；波速正", "check": "t=0同时恢复u和u_t，传播速度与能量守恒"},
                {"id": "separation", "title": "分离变量、Fourier与特征函数", "signals": "separation of variables、Fourier series、eigenfunction expansion", "route": "假设乘积→分离常数→解Sturm-Liouville→按正交性展开数据", "conditions": "边界算子自伴或有完备特征系；数据满足相应展开收敛条件", "check": "每个模态满足PDE和边界，系数重构初值"},
                {"id": "green-fundamental", "title": "Green函数与基本解", "signals": "Green function、fundamental solution、delta source", "route": "先满足算子作用给δ→加入齐次修正满足边界→积分表示", "conditions": "边界条件、算子自伴性和奇点归一化常数明确", "check": "远离源点满足齐次方程，跨源积分给正确单位质量，边界为零/指定值"},
                {"id": "principles-weak", "title": "最大原理、能量法与弱解", "signals": "maximum principle、energy estimate、weak solution、Sobolev", "route": "用乘测试函数并分部积分得到弱式/能量估计；由符号控制唯一性", "conditions": "边界项处理、函数空间和正则性明确；Lax-Milgram需连续且强制双线性型", "check": "能量非负，测试函数空间与边界条件匹配，弱式可由光滑解恢复"},
            ],
            "theorems": [
                {"name": "特征线方法", "claim": "一阶准线性PDE沿特征曲线化为ODE系统。", "conditions": "系数足够光滑，初始流形非特征且局部参数映射可逆。", "use": "运输方程与一阶非线性方程。", "trap": "特征交叉后经典单值解可能不存在。"},
                {"name": "调和函数平均值性质", "claim": "调和函数在球心值等于球面/球内平均。", "conditions": "函数在包含闭球的开集上调和。", "use": "最大原理、唯一性和正则性。", "trap": "Poisson方程有源项时不能直接使用。"},
                {"name": "强最大原理", "claim": "连通域内调和/适当椭圆方程非恒定解不能在内部取得最大值。", "conditions": "一致椭圆、系数和零阶项符号满足版本要求，解有足够正则性。", "use": "唯一性与比较。", "trap": "零阶项符号错误会破坏结论。"},
                {"name": "Green第一恒等式", "claim": "∫Ω(∇u·∇v+uΔv)=∫∂Ωu∂_n v。", "conditions": "域边界和u,v正则到足以分部积分；弱版本需迹理论。", "use": "能量、唯一性与Green表示。", "trap": "外法向和边界项符号不能混淆。"},
                {"name": "热方程最大原理", "claim": "抛物边界上控制热方程解的极值。", "conditions": "适当圆柱域、正扩散系数和经典解/弱解版本条件。", "use": "唯一性、稳定性、非负性。", "trap": "抛物边界包含初始底面，不是全部欧氏边界。"},
                {"name": "d'Alembert公式", "claim": "一维全线波方程由左右行波及初速度积分表示。", "conditions": "常波速、全线或用适当延拓处理边界，初值有足够正则性。", "use": "有限传播和显式解。", "trap": "半线/有限区间需反射满足边界。"},
                {"name": "能量唯一性", "claim": "差解满足齐次数据时，非负能量恒等式推出差解为零。", "conditions": "允许乘解或时间导数并积分分部，边界项消失/受控。", "use": "热、波和椭圆问题唯一性。", "trap": "存在非齐次边界或Neumann常数核时需修改。"},
                {"name": "Lax-Milgram定理", "claim": "Hilbert空间上连续且强制的双线性型给唯一弱解。", "conditions": "a连续且a(v,v)≥c||v||²，线性泛函连续。", "use": "椭圆弱解存在唯一性。", "trap": "仅半强制或存在核时需商空间/Fredholm处理。"},
            ],
            "invariants": ["候选解同时满足PDE、初值和全部边界条件", "二阶分类只由主部决定", "坐标变换Jacobian非零", "分离模态的特征值符号与时间行为一致", "Fourier系数重构初值", "Green函数源点归一化正确", "能量非负且边界通量处理正确", "Neumann兼容性和常数不唯一性说明"],
            "forbidden": ["不得只解PDE而漏掉初/边值。", "不得把椭圆、抛物、双曲分类用于低阶项。", "不得在非特征条件失败时声称特征初值问题唯一。", "不得默认所有边界数据都兼容经典解。", "不得在纯Neumann问题忽略兼容条件和常数核。", "不得把形式级数当作已证收敛的经典解。"],
            "tool_policy": ["符号工具用于代回、分离ODE和Fourier系数，不能替代PDE适定性证明。", "数值绘图用于检验边界与定性行为，不证明唯一性或最大原理。", "级数答案报告收敛意义，并对前若干模态做边界/初值复核。"],
            "sources": [{"title": "Evans, Partial Differential Equations", "use": "椭圆/抛物/双曲理论与弱解"}, {"title": "Strauss, Partial Differential Equations: An Introduction", "use": "特征线、分离变量和经典显式方法"}],
        },
        {
            "folder": "advanced_mathematics_topics",
            "skill_name": "solve-advanced-mathematics-topics",
            "runtime_name": "advanced_mathematics_topics",
            "category": "非基础及进阶课程",
            "subject": "general",
            "subfields": ["advanced_mathematics_topics"],
            "subject_aliases": ["optimization", "inequality", "geometry", "number_theory"],
            "description": "Solve advanced or cross-disciplinary mathematics problems that do not fit the other 17 competition categories, especially convex analysis, variational calculus, nonsmooth optimization, distributions, Sobolev methods, dynamical systems, and advanced structural arguments. Use only after ruling out a more specific competition Skill and explicitly state the adopted definitions and theorem assumptions.",
            "tags": ["进阶数学", "convex-analysis", "variational", "nonsmooth", "Sobolev", "distribution", "dynamical-systems", "cross-domain"],
            "activate": ["题目被官方标为“非基础及进阶课程”，或核心对象确实超出其他17门的本科常规范围。", "以高级凸分析、变分、非光滑、分布/Sobolev、动力系统等结构为主且没有更精确板块。"],
            "exclude": ["只因题目困难就使用本卡；若属于明确学科必须回到对应Skill。", "不能确定术语定义时不得猜测，应先给定义分支或请求题设补充。"],
            "scope": ["高级凸分析", "变分法", "非光滑分析", "优化对偶与KKT", "分布与Sobolev基础", "动力系统与分岔基础", "跨学科定义对齐", "新奇结构的证明协议"],
            "topics": [
                {"id": "domain-triage", "title": "进阶题域识别与定义冻结", "signals": "unfamiliar structure、advanced topic、multiple conventions", "route": "列出对象/公理/目标→匹配最近标准理论→声明采用的定义与符号→再推理", "conditions": "确认题目未落入其余17类；定义歧义必须条件化", "check": "每个符号有类型，所有引用定理与采用定义相容"},
                {"id": "convex-analysis", "title": "凸集、凸函数与次梯度", "signals": "proper convex、lower semicontinuous、subgradient、conjugate、epigraph", "route": "检查真凸/下半连续→用上图与次梯度→Fenchel共轭/双共轭", "conditions": "扩展实值约定；相对内部与内部区分；次梯度点在有效域", "check": "Fenchel-Young不等式、次梯度不等式和共轭回代"},
                {"id": "duality-kkt", "title": "对偶、KKT与灵敏度", "signals": "Lagrangian、dual problem、KKT、Slater、strong duality", "route": "写原问题与Lagrangian→求对偶函数→核对约束资格→KKT→验证全局性", "conditions": "凸性与Slater等条件决定KKT充分性和强对偶；非凸时通常仅必要", "check": "原/对偶可行、互补松弛、原对偶目标相等"},
                {"id": "variational", "title": "变分法与Euler-Lagrange", "signals": "functional、first variation、Euler-Lagrange、natural boundary", "route": "取允许扰动→算一阶变分→积分分部→基本引理→边界/横截条件", "conditions": "函数空间、端点是否固定、正则性和允许扰动明确", "check": "边界项、守恒量、候选极值的二阶变分/凸性"},
                {"id": "nonsmooth", "title": "非光滑分析与近端方法", "signals": "subdifferential、proximal、normal cone、Clarke、L1", "route": "识别凸/非凸次微分→写0∈∂f+N_C最优条件→用prox/对偶", "conditions": "所用次微分定义明确；和法则需连续性/相对内部资格", "check": "分段点左右斜率包络，软阈值等prox公式回代"},
                {"id": "distributions-sobolev", "title": "分布、弱导数与Sobolev方法", "signals": "distribution、test function、weak derivative、Sobolev embedding", "route": "对测试函数定义作用→分部积分移导数→识别弱导数→用嵌入/紧性", "conditions": "测试函数空间、开集、p和维数决定嵌入；边界迹需域正则", "check": "符号(-1)^k、局部可积性、维数/指数尺度"},
                {"id": "dynamical-systems", "title": "动力系统、分岔与不变集", "signals": "flow、invariant manifold、bifurcation、chaos、Lyapunov exponent", "route": "求不动点/周期轨→线性化→中心/稳定流形或正规形→参数分岔", "conditions": "双曲性、横截性与光滑阶；混沌结论需严格定义", "check": "相空间维数、谱穿越方向、不变集真不变"},
                {"id": "research-proof", "title": "非常规定理与研究型证明", "signals": "prove a novel-looking statement、nonstandard notation、cross-field", "route": "先做定义展开和极端反例搜索→拆成引理→每步标注来源或自证→独立验证", "conditions": "不引用无法核实的定理；必要时给有限条件下结论", "check": "反例、小规模实例、维数/尺度、极限和已知特例"},
            ],
            "theorems": [
                {"name": "分离超平面定理", "claim": "适当凸集与外点/互不相交凸集可由连续线性泛函分离。", "conditions": "有限维或局部凸空间的具体版本；闭性、开性或紧性决定强弱分离。", "use": "对偶与最优性。", "trap": "没有闭性/相对内部时严格分离可能失败。"},
                {"name": "Fenchel-Moreau定理", "claim": "真凸下半连续函数等于其双共轭。", "conditions": "局部凸Hausdorff空间的适当版本；有限维中扩展实值真凸lsc。", "use": "凸闭包与对偶表示。", "trap": "非凸或非lsc时双共轭给闭凸包而非原函数。"},
                {"name": "Fenchel-Young不等式", "claim": "f(x)+f*(y)≥<x,y>，等号当且仅当y∈∂f(x)。", "conditions": "真凸函数及配对空间；共轭定义一致。", "use": "对偶和次梯度判据。", "trap": "等号条件不能在非闭凸情形随意反用。"},
                {"name": "KKT充分性", "claim": "凸可微问题中满足原/对偶可行、驻点和互补松弛的点全局最优。", "conditions": "目标凸、不等式约束凸、等式仿射；乘子符号约定一致。", "use": "验证候选全局最优。", "trap": "非凸时KKT点可为鞍点或极大点。"},
                {"name": "Slater强对偶", "claim": "凸问题存在严格可行点时常有零对偶间隙且对偶最优可达。", "conditions": "真凸问题、仿射等式和相对内部严格可行等精确版本。", "use": "保证KKT必要充分。", "trap": "非凸或无严格可行点时不能直接断言强对偶。"},
                {"name": "变分基本引理", "claim": "若∫fη=0对所有紧支撑光滑η成立，则f=0（a.e./逐点视正则性）。", "conditions": "f局部可积；测试函数空间足够丰富。", "use": "由一阶变分推出Euler-Lagrange。", "trap": "边界不固定时还需自然边界条件。"},
                {"name": "Sobolev嵌入", "claim": "W^{k,p}按kp与维数关系嵌入到相应Lq或Hölder空间。", "conditions": "维数、指数、域正则和边界情况严格匹配具体版本。", "use": "从弱正则得到可积性/连续性。", "trap": "临界指数和无界域版本不同，不能只背一个公式。"},
                {"name": "LaSalle不变原理", "claim": "有界正向轨道趋向于Vdot=0集合中的最大不变集。", "conditions": "正向不变紧集、V可微且Vdot≤0。", "use": "从半负定Lyapunov导数得渐近行为。", "trap": "不能直接说趋向所有Vdot=0点。"},
            ],
            "invariants": ["先排除可归入其他17类的情况", "所有非常规术语有明确定义", "凸性、闭性、下半连续与适当性分开检查", "KKT各条件和乘子符号齐全", "变分边界项完整", "弱导数符号与测试空间正确", "高级结论能回归有限维/光滑特例", "任何外部定理的假设逐项映射"],
            "forbidden": ["不得把“题目难”当作进入本板块的理由。", "不得引用不存在或无法陈述条件的定理。", "不得在非凸问题把KKT当充分条件。", "不得忽略扩展实值函数的+∞与有效域。", "不得用数值现象证明紧性、弱收敛或分岔。", "不得掩盖定义歧义；必须给条件化分支。"],
            "tool_policy": ["工具只处理已标准化的局部计算；非常规概念先由定义固定。", "凸优化数值解必须返回KKT残差、可行性和原对偶间隙。", "研究型证明先做反例与低维特例搜索，再接受抽象结论。"],
            "sources": [{"title": "Rockafellar, Convex Analysis", "use": "凸共轭、次梯度与对偶"}, {"title": "Ekeland & Temam, Convex Analysis and Variational Problems", "use": "变分与进阶优化条件"}, {"title": "Brezis, Functional Analysis, Sobolev Spaces and PDEs", "use": "弱导数与Sobolev方法"}],
        },
    ]
)


SUBJECTS.extend(
    [
        {
            "folder": "advanced_algebra",
            "skill_name": "solve-advanced-algebra",
            "runtime_name": "advanced_algebra",
            "category": "高等代数",
            "subject": "linear_algebra",
            "subfields": ["linear_system_elimination", "determinant_matrix_ops", "eigen_diagonalization", "quadratic_forms_definiteness"],
            "subject_aliases": [],
            "description": "Solve advanced algebra and linear algebra problems involving matrices, determinants, linear systems, vector spaces, linear maps, eigenvalues, canonical forms, bilinear and quadratic forms, inner-product spaces, and univariate polynomials. Use when finite-dimensional linear structure, matrix representation, rank, similarity, or congruence determines the answer.",
            "tags": ["高等代数", "matrix", "determinant", "rank", "vector-space", "eigenvalue", "Jordan", "quadratic-form", "polynomial"],
            "activate": ["出现矩阵、行列式、秩、线性空间/映射、特征值、Jordan形、二次型或多项式。", "目标在有限维向量空间中由线性结构、相似、合同或内积决定。"],
            "exclude": ["群、环、域、理想和域扩张为主时转抽象代数。", "无限维Banach/Hilbert空间和有界算子为主时转泛函分析。"],
            "scope": ["矩阵与分块运算", "行列式", "线性方程组与秩", "向量空间与线性映射", "特征值、相似与Jordan形", "二次型与合同", "内积空间与谱定理", "一元多项式"],
            "topics": [
                {"id": "matrix-operations", "title": "矩阵、逆与分块运算", "signals": "matrix inverse、block matrix、trace、rank-one update", "route": "先核对维度→利用分块/初等变换/低秩结构→求逆或恒等式", "conditions": "涉及逆和Schur补时相应块可逆；乘法不可交换", "check": "左右乘回单位阵，维度、迹和行列式不变量"},
                {"id": "determinants", "title": "行列式与多线性结构", "signals": "determinant、minor、cofactor、Vandermonde", "route": "用行列变换、展开、多线性或特征值；保留每步比例/符号", "conditions": "交换行变号、倍乘行改变因子、加倍数不变", "check": "小阶展开、det(AB)=detA detB、三角矩阵对角积"},
                {"id": "linear-systems", "title": "线性方程组、消元与秩", "signals": "Gaussian elimination、rank、consistency、null space", "route": "增广矩阵行化简→比较秩→参数化解空间→按参数分类", "conditions": "底域和参数零值分支明确；行变换保持解集", "check": "回代原方程，解空间维数=n-rank(A)"},
                {"id": "vector-spaces", "title": "线性空间、基与维数", "signals": "basis、span、linear independence、dimension、coordinates", "route": "把对象坐标化→行化简判无关/张成→交换引理/维数公式", "conditions": "标量域一致；无限集合时有限线性组合定义", "check": "基向量数等于维数，坐标表示唯一"},
                {"id": "linear-maps", "title": "线性映射、核像与表示矩阵", "signals": "linear transformation、kernel、image、change of basis、similar matrices", "route": "用核像定理→选基求矩阵→基变换给相似关系", "conditions": "矩阵表示的定义域/值域基次序明确；相似只适用于同一空间算子", "check": "dim ker+rank=dim V，换基矩阵方向复核"},
                {"id": "eigen-jordan", "title": "特征值、对角化与Jordan标准形", "signals": "eigenvalue、diagonalizable、minimal polynomial、Jordan form", "route": "特征多项式→各特征子空间→几何/代数重数→最小多项式/Jordan链", "conditions": "Jordan形通常需代数闭域；对角化等价最小多项式无重根", "check": "迹/行列式、Jordan块大小、(A-λI)^k核维数序列"},
                {"id": "quadratic-forms", "title": "双线性型、二次型与合同", "signals": "quadratic form、congruence、inertia、positive definite、Sylvester", "route": "对称化矩阵→配方/合同变换→惯性指数→正定判据", "conditions": "实二次型用对称矩阵；正定主子式判据要求Hermitian/实对称", "check": "合同不改变惯性，随机向量代入符号和特征值复核"},
                {"id": "inner-product", "title": "内积空间、正交化与谱定理", "signals": "Gram-Schmidt、orthogonal projection、unitary、spectral theorem、SVD", "route": "验证内积→Gram-Schmidt→投影/最小二乘→正交/酉对角化或SVD", "conditions": "谱定理对象为实对称/复Hermitian或正规算子；零向量不能归一化", "check": "Q*Q=I、重构A、奇异值非负"},
                {"id": "polynomials", "title": "一元多项式与矩阵多项式", "signals": "gcd of polynomials、division、roots、Cayley-Hamilton、minimal polynomial", "route": "Euclid/带余除法→因式与重根→把多项式作用到矩阵", "conditions": "底域决定分解；重根判据gcd(f,f')；矩阵最小多项式整除特征多项式", "check": "因式乘回、次数/首项、p(A)=0直接复核"},
            ],
            "theorems": [
                {"name": "秩-零化度定理", "claim": "有限维V上dim kerT+dim imT=dimV。", "conditions": "T线性且V有限维。", "use": "求解空间维数和单满射关系。", "trap": "值域维数不等于陪域维数除非满射。"},
                {"name": "Rouché-Capelli判据", "claim": "Ax=b有解当且仅当rankA=rank[A|b]；唯一还需等于未知数个数。", "conditions": "有限线性方程组，底域固定。", "use": "参数方程分类。", "trap": "只看detA适用于方阵且只判唯一性。"},
                {"name": "Cayley-Hamilton定理", "claim": "方阵满足其特征多项式χ_A(A)=0。", "conditions": "有限方阵，系数在交换域/环的标准版本。", "use": "降幂、求逆和指数。", "trap": "代入时常数项是常数乘单位阵。"},
                {"name": "对角化判据", "claim": "算子可对角化当且仅当有足够特征向量，等价于最小多项式分裂且无重根。", "conditions": "最小多项式在底域上分裂。", "use": "判断对角化。", "trap": "特征多项式有重根不等于不可对角化。"},
                {"name": "Jordan标准形", "claim": "代数闭域上每个方阵相似于Jordan形，块排列外唯一。", "conditions": "有限维且特征多项式在底域分裂。", "use": "分类相似和算矩阵函数。", "trap": "实矩阵含复特征值时实Jordan/有理标准形不同。"},
                {"name": "Sylvester惯性定律", "claim": "实对称矩阵在合同变换下正、负、零惯性指数不变。", "conditions": "实二次型，变换矩阵可逆。", "use": "二次型分类。", "trap": "合同与相似不相同；合同不保特征值。"},
                {"name": "实对称/复Hermitian谱定理", "claim": "存在正交/酉矩阵将其对角化且特征值实。", "conditions": "矩阵实对称或复Hermitian。", "use": "二次型、函数演算和最值。", "trap": "一般可对角化矩阵不一定可酉对角化。"},
                {"name": "奇异值分解", "claim": "任意m×n矩阵A=UΣV*，奇异值为A*A特征值平方根。", "conditions": "实或复有限矩阵。", "use": "秩、最小二乘和低秩逼近。", "trap": "奇异值不是一般矩阵特征值的绝对值。"},
                {"name": "Schur补判据", "claim": "适当对称分块矩阵正定性可由可逆主块及Schur补判定。", "conditions": "相关主块Hermitian正定/可逆，矩阵整体Hermitian。", "use": "分块逆和正定性。", "trap": "块不可逆时不能使用简单逆公式。"},
            ],
            "invariants": ["所有矩阵乘法维度相容", "逆矩阵左右回代为I", "行列式变换符号和因子正确", "秩与解空间维数一致", "相似保迹、行列式、特征/最小多项式", "合同保惯性而非特征值", "Jordan块数/大小与核维数吻合", "正交/酉矩阵重构误差为零"],
            "forbidden": ["不得把矩阵乘法当作交换。", "不得在未证可逆时写A^{-1}。", "不得把行变换用于保持特征值或相似性。", "不得混淆相似与合同。", "不得只凭特征值个数表面判断对角化。", "不得在实域无条件使用复Jordan结论。"],
            "tool_policy": ["矩阵计算尽量使用精确有理/符号算术；浮点结果需残差和条件数。", "特征/Jordan结果用迹、行列式、最小多项式和核维数独立复核。", "参数矩阵必须分支处理使主元或判别式为零的情形。"],
            "sources": [{"title": "Hoffman & Kunze, Linear Algebra", "use": "线性变换、典范形与多项式"}, {"title": "Axler, Linear Algebra Done Right", "use": "向量空间、算子和谱结构"}, {"title": "Horn & Johnson, Matrix Analysis", "use": "矩阵不等式、分块和高级校验"}],
        },
        {
            "folder": "operations_research",
            "skill_name": "solve-operations-research",
            "runtime_name": "operations_research",
            "category": "运筹学",
            "subject": "operations_research",
            "subfields": ["operations_research"],
            "subject_aliases": ["optimization"],
            "description": "Solve operations research problems involving linear programming, simplex and duality, transportation and assignment, network flows, integer and zero-one optimization, dynamic programming, queueing, inventory, decision analysis, and game models. Use when a decision, resource allocation, network, or stochastic service system must be formulated and optimized under constraints.",
            "tags": ["运筹学", "linear-programming", "simplex", "duality", "network-flow", "integer-programming", "dynamic-programming", "queueing"],
            "activate": ["题面要求在资源、网络、排程、库存或服务约束下最小化/最大化目标。", "出现线性规划、对偶、运输/指派、最短路、最大流、整数/0-1、动态规划或排队。"],
            "exclude": ["无现实决策结构的纯函数极值与KKT理论可转非基础及进阶课程。", "只求图的组合性质而无优化目标时转离散数学。"],
            "scope": ["线性规划与单纯形", "对偶与灵敏度", "运输与指派", "网络优化", "整数与0-1规划", "动态规划", "排队论", "库存、决策与博弈基础"],
            "topics": [
                {"id": "modeling", "title": "决策变量、目标与约束建模", "signals": "formulate model、resource allocation、schedule、capacity", "route": "定义变量及单位→写目标→逐条翻译约束→变量域→检查遗漏/重复", "conditions": "线性、整数、网络或随机假设必须与业务语义一致", "check": "量纲、可行样例、极端场景和每条约束方向"},
                {"id": "linear-programming", "title": "线性规划与单纯形", "signals": "linear program、simplex、basic feasible solution、reduced cost", "route": "标准化→找基可行解→枢轴改善→最优/无界/不可行判定", "conditions": "变量符号、等式/不等式方向、退化和人工变量处理明确", "check": "原始可行性、约化成本符号、目标单调改善"},
                {"id": "duality", "title": "LP对偶与灵敏度", "signals": "dual price、complementary slackness、shadow price、sensitivity", "route": "按规范写对偶→弱/强对偶→互补松弛求解→允许范围灵敏度", "conditions": "原问题方向与变量符号决定对偶约束；强对偶需存在有限最优", "check": "原对偶目标相等、每对互补变量乘积为0"},
                {"id": "transport-assignment", "title": "运输、转运与指派", "signals": "transportation table、assignment、Hungarian、supply demand", "route": "平衡供需→构造初始基→位势/闭回路改进；指派用Hungarian", "conditions": "不平衡需虚拟点；禁运边需显式处理；退化基补零变量", "check": "行列供需总量、基变量数m+n-1、总成本复算"},
                {"id": "networks", "title": "最短路、生成树、最大流与最小费用流", "signals": "shortest path、maximum flow、minimum cut、min-cost flow", "route": "按边权/容量选Dijkstra/Bellman-Ford/增广路/势；保存前驱与割", "conditions": "Dijkstra需非负边权；流守恒与容量；负环决定无界/最短路不存在", "check": "路径边连续、流守恒、最大流值等于最小割容量"},
                {"id": "integer-programming", "title": "整数规划与0-1优化", "signals": "integer、binary、branch and bound、cutting plane、knapsack", "route": "先LP松弛取界→分支/割平面→维护 incumbent 与界→证明最优", "conditions": "大M要有有效有限界；逻辑约束方向正确；整数性不可由四舍五入保证", "check": "解满足整数与原约束，上下界闭合"},
                {"id": "dynamic-programming", "title": "动态规划与多阶段决策", "signals": "Bellman equation、stage、state、policy、shortest path recursion", "route": "定义状态/决策/转移/成本→写Bellman递推→边界→回溯策略", "conditions": "状态包含未来所需全部信息；最优性原理和阶段结构成立", "check": "小规模枚举、边界状态和策略回代"},
                {"id": "queueing-inventory", "title": "排队、库存与随机运筹", "signals": "M/M/1、arrival rate、service rate、Little's law、EOQ、newsvendor", "route": "识别到达/服务/容量→稳态平衡→性能量；库存写订购/持有/缺货成本", "conditions": "M/M/1稳态需λ<μ；Little定律需稳定长期平均；EOQ参数假设明确", "check": "概率归一、利用率<1、L=λW量纲一致、成本曲线边界合理"},
                {"id": "decision-games", "title": "决策分析与矩阵博弈", "signals": "expected utility、decision tree、minimax、zero-sum game", "route": "列状态/行动/收益→期望效用/后验更新→支配策略→混合策略LP", "conditions": "概率和效用尺度明确；零和与一般和博弈区分", "check": "混合概率归一、鞍点上下值一致"},
            ],
            "theorems": [
                {"name": "线性规划基本定理", "claim": "若LP有有限最优且可行域含极点，则存在基本可行最优解。", "conditions": "有限维线性规划的标准多面体设定。", "use": "单纯形只搜索基可行解。", "trap": "无极点的可行域或退化情况需精确表述。"},
                {"name": "弱对偶", "claim": "任意原可行与对偶可行目标之间满足相应界。", "conditions": "原对偶配对正确。", "use": "给最优性证书与界。", "trap": "目标方向和符号写反会使界方向错误。"},
                {"name": "强对偶", "claim": "若LP一方有有限最优，则另一方亦有且最优值相等。", "conditions": "有限维LP并排除不可行/无界组合。", "use": "求对偶价格和最优证明。", "trap": "不可行问题不能直接谈零对偶间隙。"},
                {"name": "互补松弛", "claim": "原对偶可行解最优当且仅当每对变量/松弛满足乘积为0。", "conditions": "标准LP原对偶对。", "use": "由一侧解恢复另一侧。", "trap": "互补松弛不能替代原对偶可行性。"},
                {"name": "最大流最小割定理", "claim": "s-t最大流值等于最小割容量。", "conditions": "有限有向容量网络，容量非负。", "use": "最优流证书。", "trap": "割容量方向只计S到T边。"},
                {"name": "整数流性质", "claim": "整数容量网络存在整数最大流；许多网络LP由全幺模性保证整数极点。", "conditions": "容量/供需整数及网络矩阵结构。", "use": "无需显式整数约束得到整数解。", "trap": "任意整数系数LP并不具有整数最优。"},
                {"name": "Bellman最优性原理", "claim": "最优策略的任意后续子策略对由此前决策产生的状态仍最优。", "conditions": "状态充分，成本可按阶段分解且转移满足模型假设。", "use": "动态规划递推。", "trap": "状态遗漏历史依赖时原理不能直接应用。"},
                {"name": "Little定律", "claim": "稳定系统长期平均数L=λW。", "conditions": "长期平均存在、流量守恒和稳定性；不要求特定到达分布。", "use": "排队系统性能换算。", "trap": "使用的是有效吞吐率，不一定是外部到达率。"},
            ],
            "invariants": ["变量单位与目标量纲一致", "每个候选解满足原约束和变量域", "LP原对偶目标界方向正确", "网络流满足容量与节点守恒", "整数解未由简单四舍五入产生", "DP状态足以决定未来", "排队稳态满足负荷条件", "最优结果带可复核证书或界"],
            "forbidden": ["不得在建模时遗漏变量域和单位。", "不得用局部可行改进声称全局最优。", "不得对含负边图使用Dijkstra。", "不得把LP松弛解直接四舍五入为整数最优。", "不得使用没有有效上界的大M。", "不得在λ≥μ时套M/M/1稳态公式。"],
            "tool_policy": ["优化工具输入必须包含目标方向、变量界和整数域，并回读状态码。", "任何最优解都输出可行性残差、目标值和对偶/割/界证书。", "小规模模型用枚举或另一算法独立复核；求解器失败不得输出缓存候选。"],
            "sources": [{"title": "Hillier & Lieberman, Introduction to Operations Research", "use": "LP、网络、整数、排队与库存主线"}, {"title": "Ahuja, Magnanti & Orlin, Network Flows", "use": "网络优化算法与最优性证书"}],
        },
        {
            "folder": "mathematical_analysis",
            "skill_name": "solve-mathematical-analysis",
            "runtime_name": "mathematical_analysis",
            "category": "数学分析",
            "subject": "calculus",
            "subfields": ["limits_continuity", "derivatives_extrema", "integrals_methods", "series_convergence"],
            "subject_aliases": ["inequality"],
            "description": "Solve rigorous mathematical analysis problems on real numbers, sequences, limits, continuity, differentiation, Taylor expansions, Riemann and improper integrals, numerical and function series, uniform convergence, multivariable calculus, implicit functions, and multiple or line integrals. Use when epsilon-delta reasoning, convergence, differentiability, integration, or compactness controls the result.",
            "tags": ["数学分析", "limits", "continuity", "derivatives", "Taylor", "Riemann-integral", "series", "uniform-convergence", "multivariable"],
            "activate": ["出现极限、连续、一致连续、导数、中值定理、Taylor、Riemann积分、级数或多元微积分。", "要求严谨证明收敛、换极限/求导/积分、极值、隐函数或多重积分。"],
            "exclude": ["以σ代数、a.e.和Lebesgue积分为核心时转测度积分。", "复可微和围道积分转复分析；数值近似误差转数值分析。"],
            "scope": ["实数完备性与数列", "函数极限与连续", "微分与Taylor", "Riemann/Riemann-Stieltjes积分", "反常和含参积分", "数项与函数项级数", "一致收敛", "多元微分与隐函数", "多重/曲线/曲面积分", "度量空间基础"],
            "topics": [
                {"id": "real-sequences", "title": "实数完备性、数列与上下极限", "signals": "supremum、Cauchy sequence、limsup、Bolzano-Weierstrass", "route": "按ε-N或单调有界/子列/上确界证明→处理limsup/liminf", "conditions": "所在空间完备；单调有界方向和界存在", "check": "子列极限、上/下界和典型振荡序列"},
                {"id": "limits-continuity", "title": "函数极限、连续与一致连续", "signals": "epsilon-delta、continuity、uniform continuity、Heine", "route": "先定定义域与聚点→ε-δ/序列判据→紧致上用Heine-Cantor", "conditions": "单点连续与一致连续量词顺序不同；复合/逆函数需额外条件", "check": "左右极限、端点、趋无穷和反例序列"},
                {"id": "differentiation", "title": "导数、中值定理与Taylor", "signals": "derivative、mean value theorem、Taylor、monotonicity、extremum", "route": "验证连续/可微区间→选Rolle/Lagrange/Cauchy→Taylor余项→符号或界", "conditions": "闭区间连续、开区间可微；Taylor余项所需高阶正则性", "check": "端点、等号点、余项阶和导数回代"},
                {"id": "riemann-integration", "title": "Riemann与Riemann-Stieltjes积分", "signals": "Riemann integrable、Darboux、bounded variation、Stieltjes", "route": "用上下和/振幅判可积→分割逼近→分部积分或变量代换", "conditions": "Riemann可积函数有界；Stieltjes积分对f连续、α单调/BV等版本", "check": "上下和差、跳点贡献、常数与阶梯积分子"},
                {"id": "improper-parameter", "title": "反常积分与含参积分", "signals": "improper integral、uniform convergence in parameter、differentiate under integral", "route": "拆奇点/无穷端→比较/Dirichlet/Abel→建立参数上一致控制→换序", "conditions": "每个端点独立收敛；换微分/积分需统一控制或相应定理", "check": "绝对/条件收敛区分，参数边界和主值不混淆"},
                {"id": "numeric-series", "title": "数项级数与收敛判别", "signals": "series、ratio/root test、comparison、alternating、absolute", "route": "先检验通项→正项用比较/比根/积分→一般项判绝对或Dirichlet/Abel", "conditions": "比值/根判别极限为1时无结论；交错误差需单调趋零", "check": "部分和、尾项界、边界参数逐点单独判"},
                {"id": "function-series", "title": "函数列/级数与一致收敛", "signals": "uniform convergence、Weierstrass M-test、termwise derivative/integral", "route": "用sup范数/Cauchy准则/M-test→再验证换极限、积分、求导条件", "conditions": "一致极限保连续；逐项求导需导数级数一致收敛并一点收敛等条件", "check": "构造移动点x_n测试非一致，端点和紧子集分开"},
                {"id": "multivariable", "title": "多元微分、隐函数与极值", "signals": "Jacobian、differentiable、implicit function、Lagrange multiplier、Hessian", "route": "先证全微分→链式/Jacobian→秩条件用隐/逆函数→Hessian或约束二阶判别", "conditions": "偏导存在不必可微；隐函数所需子Jacobian可逆；Lagrange需约束梯度独立", "check": "方向导数线性、梯度/Hessian维度、候选含边界与退化点"},
                {"id": "multiple-integrals", "title": "多重、曲线与曲面积分", "signals": "double integral、change of variables、Green/Gauss/Stokes、surface integral", "route": "画区域→选坐标与Jacobian→定向→必要时用Green/Gauss/Stokes降维", "conditions": "变换一一对应或按重数处理；定向和边界光滑性；奇点另拆", "check": "Jacobian绝对值、区域边界、量纲和对称性"},
                {"id": "metric-compactness", "title": "度量空间、紧致与连通基础", "signals": "metric space、compact、complete、connected、equicontinuous", "route": "按开覆盖/序列紧致/全有界+完备选择；连续像和分离论证", "conditions": "有限维欧氏空间等价性质不能无条件推广；空间类型明确", "check": "闭有界反例、Cauchy极限是否留在空间"},
            ],
            "theorems": [
                {"name": "单调收敛数列定理", "claim": "单调有界实数列收敛。", "conditions": "实数完备性，单调方向和相应界存在。", "use": "递推数列极限。", "trap": "先证明有界与单调，不能从图形猜测。"},
                {"name": "Heine-Cantor定理", "claim": "紧集上的连续函数一致连续。", "conditions": "定义域是紧度量空间，函数连续。", "use": "统一δ和网格逼近。", "trap": "开区间或非紧闭集不能直接用。"},
                {"name": "Lagrange中值定理", "claim": "存在ξ使(f(b)-f(a))/(b-a)=f'(ξ)。", "conditions": "[a,b]连续、(a,b)可微。", "use": "单调性、估计和唯一性。", "trap": "端点可微不是必要，但闭区间连续不可漏。"},
                {"name": "Taylor定理", "claim": "函数等于n阶Taylor多项式加Peano/Lagrange/积分余项。", "conditions": "不同余项要求不同阶可微/连续；展开点和区间明确。", "use": "极限、近似和不等式。", "trap": "有n阶导数不自动给某种n+1阶余项。"},
                {"name": "Lebesgue的Riemann可积判据", "claim": "有界函数在闭区间Riemann可积当且仅当不连续点集零测。", "conditions": "函数有界；使用零测概念。", "use": "判定复杂间断函数可积性。", "trap": "无界函数不在普通Riemann可积范围。"},
                {"name": "Weierstrass M判别", "claim": "若|f_n(x)|≤M_n且ΣM_n收敛，则Σf_n一致绝对收敛。", "conditions": "同一集合上统一上界。", "use": "证明函数级数一致收敛。", "trap": "M-test是充分非必要，点依赖上界不够。"},
                {"name": "逐项求导定理", "claim": "若f_n在区间可微、导数列一致收敛且原列一点收敛，则f_n一致收敛到可微f且f'=lim f_n'。", "conditions": "区间和连续性版本条件满足。", "use": "交换极限与导数。", "trap": "仅原函数一致收敛不能保证导数收敛。"},
                {"name": "隐函数定理", "claim": "F(x,y)=0且D_yF可逆时局部唯一存在可微y=φ(x)。", "conditions": "F在点邻域C1，F=0且指定Jacobian块可逆。", "use": "局部解和导数公式。", "trap": "只在点上偏导存在不足。"},
                {"name": "多元换元公式", "claim": "在适当可微一一变换下积分乘|det Dφ|换元。", "conditions": "区域和映射满足可逆/分片一一、Jacobian非零及可积性条件。", "use": "多重积分坐标变换。", "trap": "不能漏绝对值或重复覆盖重数。"},
            ],
            "invariants": ["量词顺序与定义一致", "极限过程不跨越定义域奇点", "使用中值/Taylor前连续可微条件齐全", "级数通项先趋零", "换极限/积分/导数有统一条件", "多元Jacobian维度与绝对值正确", "极值候选含内部、边界和不可微点", "结论用端点/特殊函数/数值高精度复核"],
            "forbidden": ["不得用有限数值试验证明极限或全称不等式。", "不得把逐点收敛当一致收敛。", "不得在条件收敛级数任意重排。", "不得无条件交换极限、积分和导数。", "不得由所有偏导存在推出可微。", "不得在变量换元时漏掉Jacobian绝对值或区域重数。"],
            "tool_policy": ["CAS求极限、导数、积分或级数只作候选，必须保留定义域、参数边界和收敛条件。", "高精度数值用于排错，不替代ε-δ、比较或一致收敛证明。", "参数题自动枚举临界值并分别检查，禁止只给一般参数公式。"],
            "sources": [{"title": "Rudin, Principles of Mathematical Analysis", "use": "极限、连续、级数与多元分析严谨框架"}, {"title": "Zorich, Mathematical Analysis", "use": "积分、多变量和几何化方法交叉校验"}, {"title": "Apostol, Mathematical Analysis", "use": "Riemann-Stieltjes与经典定理条件"}],
        },
        {
            "folder": "topology",
            "skill_name": "solve-topology",
            "runtime_name": "topology",
            "category": "拓扑学",
            "subject": "topology",
            "subfields": ["topology"],
            "subject_aliases": [],
            "description": "Solve undergraduate topology problems involving topological spaces, bases and subbases, continuity, product and quotient topologies, separation and countability axioms, compactness, connectedness, metric completeness, homotopy, fundamental groups, covering spaces, and introductory homology. Use when properties invariant under homeomorphism or open-set structure determine the result.",
            "tags": ["拓扑学", "topological-space", "continuity", "compactness", "connectedness", "quotient", "homotopy", "fundamental-group", "covering"],
            "activate": ["出现拓扑空间、开集基、连续映射、同胚、紧致、连通、商/积拓扑或分离公理。", "出现同伦、基本群、覆盖空间或初等同调等拓扑不变量。"],
            "exclude": ["度量空间中的极限/连续仅作为分析工具且目标为微积分，转数学分析。", "带光滑结构、切空间、曲率和微分形式时转微分几何。"],
            "scope": ["拓扑空间、基与子空间", "连续与同胚", "积与商拓扑", "分离/可数公理", "紧致", "连通与道路连通", "度量、完备与Baire", "同伦与基本群", "覆盖空间", "同调基础"],
            "topics": [
                {"id": "spaces-bases", "title": "拓扑空间、基、子空间与闭包", "signals": "topology、basis、subbasis、closure、interior、boundary", "route": "按开集公理/基判据→由邻域刻画闭包/内部→处理子空间相交形式", "conditions": "底集固定；基覆盖底集且交点局部可细化", "check": "空集/全集、任意并/有限交；闭包算子Kuratowski性质"},
                {"id": "continuity-homeomorphism", "title": "连续映射、同胚与嵌入", "signals": "continuous map、homeomorphism、embedding、open/closed map", "route": "用开集逆像或基逆像判连续→双射逆连续判同胚→用不变量排除", "conditions": "连续双射不必同胚；紧到Hausdorff时才自动", "check": "逆映射、开/闭性与紧致/连通等不变量"},
                {"id": "product-quotient", "title": "积拓扑与商拓扑", "signals": "product topology、quotient map、identification、projection", "route": "积空间用有限坐标限制基；商空间用q^{-1}(U)开判定；映射用泛性质", "conditions": "积拓扑不等于箱拓扑（无限积）；商映射需满射连续且按定义识别开集", "check": "投影连续，商映射常值于等价类，诱导映射良定义"},
                {"id": "separation-countability", "title": "分离公理与可数性", "signals": "T0/T1/T2、Hausdorff、regular、normal、first/second countable", "route": "逐对点/点闭集构造邻域→区分可数局部基和全局基→用反例链", "conditions": "正则/正规是否包含T1依教材约定；子空间/积/商继承性质不同", "check": "标准反例：有限补、Sorgenfrey、不可数积等按需测试"},
                {"id": "compactness", "title": "紧致、局部紧致与紧化", "signals": "compact、open cover、finite subcover、sequential compact、local compact", "route": "按开覆盖定义；度量空间可用序列/全有界+完备；构造有限子覆盖或坏覆盖", "conditions": "闭有界等价只在有限维欧氏/Heine-Borel空间；序列紧与紧致一般不等价", "check": "连续像紧、Hausdorff中紧集闭、有限交性质"},
                {"id": "connectedness", "title": "连通、道路连通与分支", "signals": "connected、path connected、components、intermediate value", "route": "排除分离或用连续像→构造路径→求连通/道路分支", "conditions": "道路连通推出连通，逆一般不成立；局部条件另论", "check": "像空间区间性、分支极大性、经典拓扑正弦曲线反例"},
                {"id": "metric-baire", "title": "度量化、完备性与Baire范畴", "signals": "metric topology、complete、Baire、dense G-delta", "route": "构造/比较度量→Cauchy判完备→嵌套稠密开集应用Baire", "conditions": "完备性依度量而拓扑可度量性另论；Baire对完备度量或局部紧Hausdorff", "check": "等价度量可有不同完备性，极限仍在空间"},
                {"id": "homotopy-pi1", "title": "同伦、基本群与Van Kampen", "signals": "homotopy、fundamental group、loop、deformation retract、Van Kampen", "route": "选基点→用变形收缩/积/粘合→Van Kampen生成元关系→用不变量排同胚", "conditions": "道路连通和基点处理；Van Kampen覆盖开且交集道路连通等", "check": "恒等/逆路径，已知π1(S1)=Z和单连通模型回归"},
                {"id": "covering", "title": "覆盖空间与提升", "signals": "covering map、lift、deck transformation、universal cover", "route": "验证均匀覆盖邻域→路径/同伦提升→用子群对应和deck群", "conditions": "基空间常需道路连通、局部道路连通、半局部单连通以保证普遍覆盖", "check": "纤维离散，提升初点唯一，环路提升终点与子群一致"},
                {"id": "homology", "title": "单纯/奇异同调基础", "signals": "chain complex、boundary map、homology、Euler characteristic", "route": "写链群和边界矩阵→验证∂²=0→求ker/im商→用长正合/Mayer-Vietoris", "conditions": "系数群和同调理论版本明确；复形/空间分解满足定理条件", "check": "Betti数非负，Euler示性数与胞腔计数/已知空间一致"},
            ],
            "theorems": [
                {"name": "连续映射的等价判据", "claim": "开集逆像开、闭集逆像闭及闭包/邻域判据在相应条件下等价。", "conditions": "拓扑空间映射；序列判据只在第一可数等空间可靠。", "use": "选择最短连续性证明。", "trap": "一般拓扑空间只检验序列可能不足。"},
                {"name": "紧到Hausdorff连续双射定理", "claim": "从紧空间到Hausdorff空间的连续双射是同胚。", "conditions": "定义域紧、值域Hausdorff、映射连续双射。", "use": "省去逆映射连续证明。", "trap": "缺任一条件连续双射可非同胚。"},
                {"name": "Tychonoff定理", "claim": "任意紧空间族的积在积拓扑下紧。", "conditions": "积拓扑；一般证明等价使用选择公理。", "use": "无限积紧致。", "trap": "箱拓扑下通常失败。"},
                {"name": "Heine-Borel性质", "claim": "R^n中集合紧当且仅当闭且有界。", "conditions": "有限维欧氏空间或具有相应性质的空间。", "use": "快速判紧。", "trap": "一般度量/赋范空间闭有界不必紧。"},
                {"name": "连续像保持紧致与连通", "claim": "紧/连通空间的连续像仍紧/连通。", "conditions": "映射连续。", "use": "区间值和不变量。", "trap": "逆像通常不保持这些性质。"},
                {"name": "Urysohn引理", "claim": "正规T1空间中两个不交闭集可由[0,1]连续函数分离。", "conditions": "正规性及教材约定的T1。", "use": "构造连续函数与度量化准备。", "trap": "Hausdorff本身不足。"},
                {"name": "Baire范畴定理", "claim": "完备度量空间中可数个稠密开集交仍稠密。", "conditions": "空间非空完备度量；局部紧Hausdorff有相应版本。", "use": "存在性和泛函分析基本定理。", "trap": "不完备子空间可能是第一纲。"},
                {"name": "Seifert-van Kampen定理", "claim": "适当开覆盖下基本群是两部分基本群的推出/自由积加关系。", "conditions": "U,V及交集含基点并道路连通，覆盖X。", "use": "计算粘合空间π1。", "trap": "交集不道路连通时简单版本不适用。"},
                {"name": "覆盖提升唯一性", "claim": "给定起点的路径提升唯一；满足子群条件时映射可提升。", "conditions": "p:E→B为覆盖映射，路径/空间满足标准局部条件。", "use": "计算基本群和普遍覆盖。", "trap": "忘记固定起点会失去唯一性。"},
            ],
            "invariants": ["所有集合属于同一底集且拓扑公理满足", "连续性使用逆像而非像的错误方向", "同胚候选双射且正逆连续", "紧致/连通等不变量在映射方向上正确", "一般空间不滥用序列判据", "积拓扑与箱拓扑区分", "基本群基点与道路连通性处理", "链复形满足边界平方为零"],
            "forbidden": ["不得把连续双射自动当同胚。", "不得把闭有界自动当一般空间中的紧致。", "不得把道路连通与连通等同。", "不得用序列刻画任意拓扑空间的所有闭包/连续性质。", "不得混淆积拓扑与箱拓扑。", "不得在Van Kampen条件不满足时直接拼基本群。"],
            "tool_policy": ["有限拓扑或单纯复形可枚举开集、边界矩阵和同调，但必须验证输入公理。", "图形直觉只用于构造候选路径/覆盖，不能替代开覆盖和同伦证明。", "代数化拓扑计算需输出生成元、关系、核像或边界矩阵作为证书。"],
            "sources": [{"title": "Munkres, Topology", "use": "点集拓扑、基本群与覆盖空间主线"}, {"title": "Hatcher, Algebraic Topology", "use": "同伦、Van Kampen和同调基础"}],
        },
    ]
)


# SUBJECT DEFINITIONS END


def _yaml_text(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").strip()


def _render_skill_md(spec: dict[str, Any]) -> str:
    topic_rows = "\n".join(
        f"| `{topic['id']}` | {topic['title']} | {topic['signals']} | {topic['route']} |"
        for topic in spec["topics"]
    )
    activation = "\n".join(f"- {item}" for item in spec["activate"])
    exclusions = "\n".join(f"- {item}" for item in spec["exclude"])
    workflow = "\n".join(
        f"{index}. {step}" for index, step in enumerate(COMMON_WORKFLOW, start=1)
    )
    tool_policy = "\n".join(f"- {item}" for item in spec["tool_policy"])
    contract = "\n".join(f"- {item}" for item in COMMON_ANSWER_CONTRACT)
    return f"""---
name: {spec['skill_name']}
description: {_yaml_text(spec['description'])}
---

# {spec['category']}竞赛解题 Skill

运行时标识：`{spec['runtime_name']}`  
比赛类别：`{spec['category']}`  
版本：`1.0.0`

## 作用边界

激活本 Skill：

{activation}

不要误激活：

{exclusions}

## 固定解题流程

{workflow}

## 专题路由

| 专题 | 范围 | 识别信号 | 最短主线 |
|---|---|---|---|
{topic_rows}

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

{tool_policy}

工具失败、解析不适用或规模超限时，必须返回结构化“不适用”并改走理论推理；不得编造计算结果。

## 验证与提交

读取 [`references/verification-and-output.md`](references/verification-and-output.md)，
逐项检查本板块的不变量、易错前提、边界条件和答案格式。覆盖范围、交界与知识来源见
[`references/coverage-map.md`](references/coverage-map.md)。

答案契约：

{contract}
"""


def _render_topic_map(spec: dict[str, Any]) -> str:
    chunks = [
        f"# {spec['category']}专题路由",
        "",
        "按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。",
        "",
    ]
    for topic in spec["topics"]:
        chunks.extend(
            [
                f"<a id=\"{topic['id']}\"></a>",
                f"## {topic['title']} (`{topic['id']}`)",
                "",
                f"- 识别：{topic['signals']}",
                f"- 主线：{topic['route']}",
                f"- 必查条件：{topic['conditions']}",
                f"- 独立校验：{topic['check']}",
                "",
            ]
        )
    return "\n".join(chunks).rstrip() + "\n"


def _render_theorems(spec: dict[str, Any]) -> str:
    chunks = [
        f"# {spec['category']}定理条件卡",
        "",
        "任何结论都只能在所列条件满足时使用；符号约定与题目冲突时以题目为准并显式说明。",
        "",
    ]
    for item in spec["theorems"]:
        chunks.extend(
            [
                f"## {item['name']}",
                "",
                f"- 结论：{item['claim']}",
                f"- 条件：{item['conditions']}",
                f"- 用法：{item['use']}",
                f"- 禁区：{item['trap']}",
                "",
            ]
        )
    return "\n".join(chunks).rstrip() + "\n"


def _render_verification(spec: dict[str, Any]) -> str:
    invariants = "\n".join(f"- [ ] {item}" for item in spec["invariants"])
    forbidden = "\n".join(f"- {item}" for item in spec["forbidden"])
    return f"""# {spec['category']}验证与输出

## 强制检查清单

{invariants}

## 禁止步骤

{forbidden}

## 证明型答案

1. 写清对象、量词和假设；
2. 给出关键中间命题及其依据；
3. 必要充分问题分别证明两个方向；
4. 标出等号、唯一性、存在性或边界条件；
5. 用定义回代或反例搜索复核结论。

## 计算型答案

1. 先给精确值或结构化对象；
2. 展示决定结果的变换或方程；
3. 保留参数范围、分支和误差；
4. 用另一表示、逆运算、边界值或数值高精度复算；
5. 近似值必须说明精度，不能覆盖精确答案。

## 最终 JSON 约束

- `answer`：只含最终可判分答案；
- `reasoning`：必要推导，不混入未验证猜测；
- `verification`：列出实际执行的检查；
- `conditions`：仅在结果有条件成立时填写；
- 所有字段必须可序列化，不输出 NaN、Infinity、UNKNOWN、省略号占位或伪工具日志。
"""


def _render_coverage(spec: dict[str, Any]) -> str:
    scope = "\n".join(f"- {item}" for item in spec["scope"])
    sources = "\n".join(
        f"- {item['title']}：{item['use']}" for item in spec["sources"]
    )
    subfields = "、".join(f"`{item}`" for item in spec.get("subfields", [])) or "由比赛类别直接激活"
    return f"""# {spec['category']}覆盖映射

## 覆盖范围

{scope}

## 运行时映射

- competition category：`{spec['category']}`
- subject：`{spec['subject']}`
- subfields：{subfields}
- 激活层级：`competition_category`

## 邻接边界

激活边界与排除项以 `SKILL.md` 为准。跨板块题选择决定最终结论的主板块，其他 Skill 只提供辅助结构；不要同时注入多个总卡。

## 知识来源

{sources}

来源只用于人工整理和交叉校验，不是运行依赖；仓库不保存教材 PDF、下载路径或大段原文。
"""


def _runtime_card(spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": spec["runtime_name"],
        "version": "1.0.0",
        "description": spec["description"],
        "subject": spec["subject"],
        "subject_aliases": spec.get("subject_aliases", []),
        "competition_categories": [spec["category"]],
        "activation_level": "competition_category",
        "subfields": spec.get("subfields", []),
        "tags": spec["tags"],
        "decision_protocol": COMMON_WORKFLOW,
        "topic_router": [
            {
                "topic": topic["id"],
                "signals": topic["signals"],
                "primary_methods": topic["route"],
                "required_conditions": topic["conditions"],
            }
            for topic in spec["topics"]
        ],
        "core_invariants": spec["invariants"],
        "verification_checks": [topic["check"] for topic in spec["topics"]],
        "forbidden_steps": spec["forbidden"],
        "answer_contract": COMMON_ANSWER_CONTRACT,
        "reference_routes": {
            topic["id"]: f"references/topic-map.md#{topic['id']}"
            for topic in spec["topics"]
        },
        "repository_references": [
            {
                "path": f"math_agent/knowledge/skills/cards/{spec['folder']}/SKILL.md",
                "role": "板块总控流程",
            },
            {
                "path": f"math_agent/knowledge/skills/cards/{spec['folder']}/references/theorem-conditions.md",
                "role": "定理适用条件和禁区",
            },
            {
                "path": f"math_agent/knowledge/skills/cards/{spec['folder']}/references/verification-and-output.md",
                "role": "结构校验与输出合同",
            },
        ],
        "upstream_provenance": {
            "runtime_dependency": False,
            "sources": spec["sources"],
        },
    }


def build() -> None:
    for spec in SUBJECTS:
        root = CARD_ROOT / spec["folder"]
        references = root / "references"
        references.mkdir(parents=True, exist_ok=True)
        (root / "SKILL.md").write_text(_render_skill_md(spec), encoding="utf-8")
        (root / "skill.json").write_text(
            json.dumps(_runtime_card(spec), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (references / "topic-map.md").write_text(
            _render_topic_map(spec), encoding="utf-8"
        )
        (references / "theorem-conditions.md").write_text(
            _render_theorems(spec), encoding="utf-8"
        )
        (references / "verification-and-output.md").write_text(
            _render_verification(spec), encoding="utf-8"
        )
        (references / "coverage-map.md").write_text(
            _render_coverage(spec), encoding="utf-8"
        )


if __name__ == "__main__":
    build()
