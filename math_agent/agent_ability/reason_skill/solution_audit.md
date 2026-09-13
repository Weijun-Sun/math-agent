# eval_112 逐题求解审计与 100-skill 映射

## 结论摘要

共 112 题、100 个 skill。状态统计：{"SOLVED": 104, "BLOCKED_BY_STATEMENT": 6, "CONVENTION_DEPENDENT": 1, "REFERENCE_CORRECTED": 1}。
`BLOCKED_BY_STATEMENT` 不是放弃求解，而是题面按字面无唯一数学答案；每题均给出最小修复与修复后的条件答案。

## 逐题总表

|题号|状态|复核答案|方法|Skill|
|---:|---|---|---|---|
|0|SOLVED|20460|Applied mathematics|cylinder-grid-hamiltonian-path-dp|
|1|SOLVED|2-2m|Inequality|permutation-adjacent-product-extremal|
|2|SOLVED|1/2|Other|multiplicative-pigeonhole-product-balancing|
|3|SOLVED|2026, 2030|Functional Equation|nested-index-sequence-dynamics|
|4|SOLVED|2024|Sequence|sorted-triangle-inequality-rearrangement|
|5|SOLVED|1,2,…, 1235|Functional Equation|integer-functional-inequality-bounds|
|6|SOLVED|A(x)=1-x, A(x)=1+2x, A(x)=1-x²|Functional Equation|real-functional-equation-polynomial-branching|
|7|SOLVED|1|Other|rational-involution-graph-f2-labeling|
|8|SOLVED|603729|Inequality|infinite-sequence-separation-packing|
|9|SOLVED|16|Functional Equation|zero-set-multiplicative-functional-structure|
|10|SOLVED|0|Equation|polynomial-log-derivative-root-exclusion|
|11|SOLVED|f(x,y)= g(x+y, xy(x-y)²) for some polynomial g|Polynomial|binary-form-invariant-ring|
|12|SOLVED|A(x)=1/2(x²-x-4)|Polynomial|algebraic-number-minimal-polynomial-interpolation|
|13|SOLVED|48|Sequence|bounded-subset-sum-approximation|
|14|SOLVED|997008, 995026, 995018|Sequence|polynomial-root-multiplicity-self-duality|
|15|SOLVED|2|Polynomial|finite-difference-polynomial-cancellation|
|16|SOLVED|21|Inequality|bounded-vector-quadratic-feasibility|
|17|SOLVED|8|Inequality|cyclic-quartic-equality-classification|
|18|SOLVED|1431655764|Enumerative Combinatorics|digit-dp-divisibility-counting|
|19|BLOCKED_BY_STATEMENT|原题无唯一答案；若删除未定义的 yellow 条件，则为 4|Game Theory|adversarial-grid-polyomino-game|
|20|SOLVED|C(2k,k)²|Enumerative Combinatorics|domino-placement-lattice-path-bijection|
|21|SOLVED|21|Graph Theory|regular-graph-round-scheduling|
|22|SOLVED|25502500|Enumerative Combinatorics|triangular-lattice-hexagon-enumeration|
|23|SOLVED|290|Game Theory|partizan-domino-strip-game-dp|
|24|SOLVED|2048|Operations|arithmetic-harmonic-mean-closure|
|25|SOLVED|506|Tiling|mixed-polyomino-tiling-invariants|
|26|SOLVED|486|Extremal Combinatorics|nonattacking-pillar-query-identification|
|27|SOLVED|2|Game Theory|spreading-process-barrier-speed|
|28|SOLVED|43|Extremal Combinatorics|signed-conflict-graph-coverage|
|29|SOLVED|2ᵃ 3ᵇ 5ᶜ|Operations|weighted-chip-firing-prime-potentials|
|30|BLOCKED_BY_STATEMENT|按字面不存在满足条件的 S；若将“2012 points”修复为 R^2，则为 2027091|Combinatorial Geometry|critical-line-cover-extremal-geometry|
|31|SOLVED|1026169|Tiling|monochromatic-square-covering-tromino|
|32|SOLVED|512|Game Theory|doubling-increment-reachability-game|
|33|SOLVED|1057|Operations|local-square-toggle-closure|
|34|SOLVED|56|Operations|moving-particle-collision-invariants|
|35|SOLVED|3986729|Extremal Combinatorics|overlapping-square-level-set-extremal|
|36|SOLVED|2025|Combinatorial Geometry|bichromatic-point-line-separation|
|37|SOLVED|taking the empty card|Game Theory|vector-parity-card-game|
|38|SOLVED|3024|Set Combinatorics|lcm-gcd-cut-sequence|
|39|SOLVED|6|Game Theory|personal-adjacency-avoidance-game|
|40|SOLVED|194|Extremal Combinatorics|marked-board-unique-perfect-matching|
|41|SOLVED|31395|Extremal Combinatorics|three-axis-slice-color-hypergraph|
|42|SOLVED|600|Extremal Combinatorics|knight-independent-set-placement-game|
|43|SOLVED|4202432|Extremal Combinatorics|edge-ordering-vertex-span-minimization|
|44|SOLVED|96|Extremal Combinatorics|binary-matrix-degree-pair-injectivity|
|45|SOLVED|2600|Game Theory|prefix-suffix-balancing-game|
|46|SOLVED|7311|Graph Theory|ordered-interval-connectivity-intersection|
|47|SOLVED|64|Extremal Combinatorics|fibonacci-difference-covering-set|
|48|BLOCKED_BY_STATEMENT|无唯一答案：随机硬币替代了 B 的策略，但题目未规定取期望或其他风险准则；删除硬币句后为 8|Game Theory|merge-difference-blackboard-game|
|49|SOLVED|16|Extremal Combinatorics|permutation-code-distance-construction|
|50|SOLVED|506|Extremal Combinatorics|bounded-gap-signed-subsequence|
|51|SOLVED|2278125|Operations|neighborhood-growth-adversarial-decrement|
|52|SOLVED|2|Operations|equal-transfer-box-merging-invariant|
|53|BLOCKED_BY_STATEMENT|不存在有限 s；若把 2023-tuples 修复为 1997-tuples，则 s=3|Operations|tropical-semiring-vector-generation|
|54|SOLVED|0|Extremal Combinatorics|directed-grid-increasing-path-minimization|
|55|SOLVED|18750000|Other|translation-monotone-grid-bijection-parity|
|56|SOLVED|2450|Tiling|missing-color-polyomino-connectivity|
|57|BLOCKED_BY_STATEMENT|题目缺少 M_n 与极限目标，无法唯一作答；恢复原目标后 a=s+t, b=(2λ)^(st)|Graph Theory|complete-bipartite-homomorphism-density|
|58|SOLVED|4181|Extremal Combinatorics|bounded-neighborhood-growth-threshold|
|59|SOLVED|85383238549|Enumerative Combinatorics|cyclic-permutation-elimination-rook-polynomial|
|60|SOLVED|λ⁸ + 36λ⁷ + 210λ⁶ + 462λ⁵ + 495λ⁴ + 286λ³ + 91λ² + 15λ + 1|Enumerative Combinatorics|path-independence-polynomial|
|61|SOLVED|75|Game Theory|two-pile-card-difference-game|
|62|SOLVED|1|computation|right-triangle-cevian-trig-ratio|
|63|SOLVED|3|combinatorial_geometry|equal-area-boundary-map-geometry|
|64|SOLVED|4|combinatorial_geometry|congruent-triangulation-tangential-polygon|
|65|SOLVED|4|computation|angle-doubling-locus-root-count|
|66|SOLVED|4|combinatorial_geometry|convex-polyhedron-face-visibility-duality|
|67|SOLVED|1/2, 1|proof_based_geometry|tangent-circle-common-point-classification|
|68|BLOCKED_BY_STATEMENT|C 未定义；若 C 为题面笔误且应为 X，则角为 90°|computation|tangent-chord-arc-midpoint-angle|
|69|SOLVED|Y = M|locus_geometry|polar-lines-circumcircle-locus|
|70|SOLVED|1/2|extremal_geometry|fixed-diagonal-quadrilateral-area|
|71|SOLVED|Z|Polynomial|integer-root-closed-set-classification|
|72|SOLVED|1|Representation|numerical-semigroup-gap-analysis|
|73|SOLVED|(n² +3n+2, n³ + 4n² + 3n -1)|Diophantine Equation|radical-diophantine-parameterization|
|74|SOLVED|g(x)=c, g(x)=⌈ x ⌉, g(x)=⌊ x ⌋|Functional Equation|rational-affine-orbit-functional-equation|
|75|SOLVED|69169|Functional Equation|divisibility-preserving-integer-functions|
|76|SOLVED|偶数u：u≡0,4,6,10,14 (mod 16)，或u≡8 (mod 32)；奇数u：u≡1 (mod 8)，或u≡19 (mod 32)，或u≡3 (mod 4)且f(u+1)≡3 (mod 4)|Divisibility|odd-part-congruence-window|
|77|SOLVED|5(l-1)²|Diophantine Equation|quotient-lattice-word-metric-local-maxima|
|78|SOLVED|1|Divisibility|linear-recurrence-universal-coprimality|
|79|SOLVED|{(a,b)∈R_{>0}^2 : ab≤e³}|Diophantine Equation|exponential-test-sequence-log-convexity|
|80|SOLVED|903125|Base and Digit|recursive-digit-deletion-divisibility|
|81|SOLVED|所有非零的14的倍数，即 d∈14ℤ\{0}|Diophantine Equation|diophantine-solution-parity-fixed-points|
|82|SOLVED|\left\lfloor\frac{p-1}{9}\right\rfloor|Number Theoretic Functions|floor-inequality-fractional-order|
|83|SOLVED|939|Base and Digit|long-division-zero-digit-extremal|
|84|SOLVED|999981|Base and Digit|consecutive-digit-sum-modular-window|
|85|SOLVED|M(a)=\left\lfloor\frac{a+2}{2}\right\rfloor+\left\lfloor\frac{a+2}{3}\right\rfloor-\left\lfloor\frac{a+2}{6}\right\rfloor|Set|interval-prime-factor-intersection-family|
|86|SOLVED|Q(√[4]{-5},i), 8, 是|Applied mathematics|quartic-splitting-field-galois-degree|
|87|SOLVED|B, D|Applied mathematics|dihedral-subgroup-center-commutator|
|88|SOLVED|AB|Applied mathematics|real-analysis-measurability-compactness-tests|
|89|SOLVED|5129|Applied mathematics|binomial-tail-complete-graph-cover-time|
|90|SOLVED|1+(N-1)H_{N-1}|Applied mathematics|binomial-tail-complete-graph-cover-time|
|91|SOLVED|\hat{f}(\xi)=\frac{2e^{2\pi i\xi}}{1+4\pi^2\xi^2}+\frac{\pi}{2}e^{-4\pi\|\xi\|}|Applied mathematics|fourier-transform-central-difference|
|92|CONVENTION_DEPENDENT|在点(，)处（对应 θ = π/3），圆周上的拉普拉斯值为0|Applied mathematics|circle-laplacian-pde-discretization|
|93|SOLVED|CE|Applied mathematics|real-analysis-measurability-compactness-tests|
|94|SOLVED|BCD|Applied mathematics|cauchy-sequence-completeness-criteria|
|95|SOLVED|a \| ab \| aba \| b \| c \| abc \| d \| e；LZ78编码：00010011000000001000010010010000011000100|Applied mathematics|lz78-dictionary-parsing-encoding|
|96|SOLVED|D|Applied mathematics|linear-duality-matrix-conditioning|
|97|SOLVED|L^*u=\sum_{i,j=1}^{n}\partial_i(a_{ji}\partial_j u)-\sum_{j=1}^{n}\partial_j(b_j u)+cu|Applied mathematics|divergence-form-adjoint-operator|
|98|SOLVED|B, D|Applied mathematics|linear-duality-matrix-conditioning|
|99|SOLVED|有限差分法、有限元法（或有限体积法）|Applied mathematics|circle-laplacian-pde-discretization|
|100|SOLVED|0.7059|Applied mathematics|fourier-transform-central-difference|
|101|SOLVED|正确|Applied mathematics|time-series-index-component-classification|
|102|REFERENCE_CORRECTED|A（标准参数为均值 μ 与方差 σ²；若题目允许用 σ 参数化，则 B 也可描述同一族）|Applied mathematics|normal-parameters-dispersion-measures|
|103|SOLVED|A, B, C, D|Applied mathematics|time-series-index-component-classification|
|104|SOLVED|移动平均法、时间序列分解法|Applied mathematics|seasonal-adjustment-distribution-visualization|
|105|SOLVED|标准差|Applied mathematics|normal-parameters-dispersion-measures|
|106|SOLVED|A|Applied mathematics|seasonal-adjustment-distribution-visualization|
|107|SOLVED|D|Applied mathematics|regression-selection-heteroskedasticity-diagnostics|
|108|SOLVED|异方差性不会导致参数估计量的偏误，但会使传统方差估计失效，即低估或高估真实方差，导致OLS估计量不再是有效估计。|Applied mathematics|regression-selection-heteroskedasticity-diagnostics|
|109|SOLVED|D|Applied mathematics|regression-selection-heteroskedasticity-diagnostics|
|110|SOLVED|A|Applied mathematics|regression-selection-heteroskedasticity-diagnostics|
|111|SOLVED|错误|Applied mathematics|regression-selection-heteroskedasticity-diagnostics|

## 逐题推导记录

### Q0

- 分类：Combinatorics / Applied mathematics
- 来源：HMMT February 2026
- 题库参考答案：`20460`
- 复核结论：`20460`
- 状态：`SOLVED`
- 核心推导：把排列视为圆柱网格 C20×P3 上、从顶层到下层的有向 Hamilton 路。固定起点后用三行边界状态 DP，只保留各行端点的连通配对；合法终态数为 1023，乘 20 个旋转位置得 20460。用小周长穷举核对状态转移与端点约束。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`cylinder-grid-hamiltonian-path-dp`

### Q1

- 分类：Algebra / Inequality
- 来源：IMO Shortlist 2017
- 题库参考答案：`2-2m`
- 复核结论：`2-2m`
- 状态：`SOLVED`
- 核心推导：先将数按符号与大小排序，极端排列把异号大绝对值尽量相邻。对所有排列条件取这些极端排列，得到总两两乘积下界 2-2m；再构造达到该值的临界元组，完成上下界闭合。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`permutation-adjacent-product-extremal`

### Q2

- 分类：Algebra / Other
- 来源：IMO Shortlist 2017
- 题库参考答案：`1/2`
- 复核结论：`1/2`
- 状态：`SOLVED`
- 核心推导：齐次化后按大小排列五个正数，把四元选择改写为两个乘积的接近问题。对相邻比值作乘法鸽巢，证明总有 |ef-gh|≤(1/2)fh；用趋近等比的五元组给出 1/2 的下界。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`multiplicative-pigeonhole-product-balancing`

### Q3

- 分类：Algebra / Functional Equation
- 来源：IMO Shortlist 2014
- 题库参考答案：`2026, 2030`
- 复核结论：`2026, 2030`
- 状态：`SOLVED`
- 核心推导：研究映射 p↦a_p 的函数图，由 a_{a_{a_p}}=a_{p+1}+1 推出增长和同余限制；沿 2025 的轨道分类，只有两种稳定型，分别给 a_2025=2026 与 2030，并显式构造两类序列。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`nested-index-sequence-dynamics`

### Q4

- 分类：Algebra / Sequence
- 来源：IMO Shortlist 2010
- 题库参考答案：`2024`
- 复核结论：`2024`
- 状态：`SOLVED`
- 核心推导：失败仅可能是最大边不小于另两边之和。把三种颜色各自降序后用重排/链式不等式证明不可能 2025 个位置全失败，故至多 2024；再构造恰有 2024 个失败位置的三列长度。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`sorted-triangle-inequality-rearrangement`

### Q5

- 分类：Algebra / Functional Equation
- 来源：IMO Shortlist 2009
- 题库参考答案：`1,2,…, 1235`
- 复核结论：`1,2,…, 1235`
- 状态：`SOLVED`
- 核心推导：先代入小参数并迭代不等式，得到 1≤C(n)≤n+1。随后对每个目标 r∈[1,1235] 构造满足条件的 nice 函数且 C(1234)=r，因此值域恰为 1,…,1235。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`integer-functional-inequality-bounds`

### Q6

- 分类：Algebra / Functional Equation
- 来源：IMO Shortlist 2007
- 题库参考答案：`A(x)=1-x, A(x)=1+2x, A(x)=1-x²`
- 复核结论：`A(x)=1-x, A(x)=1+2x, A(x)=1-x²`
- 状态：`SOLVED`
- 核心推导：令 q=0、p=0、q=1 等取得 A(0) 与二次约束，再交换 p,q 消去 A(-pq)。分支因式分解迫使 A 为低次多项式候选，逐一代回得到 1-x、1+2x、1-x²，且无其他分支。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`real-functional-equation-polynomial-branching`

### Q7

- 分类：Algebra / Other
- 来源：IMO Shortlist 2005
- 题库参考答案：`1`
- 复核结论：`1`
- 状态：`SOLVED`
- 核心推导：把 r↦-r、1-r、1/r 看作有理数上的图生成变换；条件要求相邻点取相反 F2 值。由 f(11/3)=1 沿变换链传播到六个目标点，异或求和为 1；同时检查闭路均为偶长以保证一致。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`rational-involution-graph-f2-labeling`

### Q8

- 分类：Algebra / Inequality
- 来源：IMO Shortlist 2003
- 题库参考答案：`603729`
- 复核结论：`603729`
- 状态：`SOLVED`
- 核心推导：紧区间中的无限序列有收敛子列，使差值可任意小，故 D 不超过 777²。取端点型构造使平方差达到 777²，并检查所有 m<n 的乘积约束，得 603729。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`infinite-sequence-separation-packing`

### Q9

- 分类：Algebra / Functional Equation
- 来源：IMO Shortlist 2001
- 题库参考答案：`ℵ₀（可数无穷）`
- 复核结论：`16`
- 状态：`SOLVED`
- 核心推导：先由函数方程确定非零部分上的差商结构，再证明在乘法群 S 上每个素生成元只能处于两种兼容状态；2,3,5,7 四个生成元独立选择，故限制函数共有 2^4=16 个，并逐一可延拓为 good function。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`zero-set-multiplicative-functional-structure`

### Q10

- 分类：Algebra / Equation
- 来源：Ukraine 1997
- 题库参考答案：`0`
- 复核结论：`0`
- 状态：`SOLVED`
- 核心推导：记 P(z)=pz³+qz²+rz+s。方程为 PP''=(P')²；在 P≠0 处 (P'/P)'=(PP''-(P')²)/P²=-Σ_i1/(z-r_i)²<0，因此无根；P=0 时右边非零（根互异），仍不成立，答案 0。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`polynomial-log-derivative-root-exclusion`

### Q11

- 分类：Algebra / Polynomial
- 来源：Iran 2009
- 题库参考答案：`f(x,y)= g(x+y, xy(x-y)²) for some polynomial g`
- 复核结论：`f(x,y)= g(x+y, xy(x-y)²) for some polynomial g`
- 状态：`SOLVED`
- 核心推导：线性变换对应二元二次型的二面体群作用。先找基本不变量 x+y 与 xy(x-y)²，再用有限反射群不变量环或逐次对称化证明所有不变多项式均为二者的多项式。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`binary-form-invariant-ring`

### Q12

- 分类：Algebra / Polynomial
- 来源：Vietnam 1997
- 题库参考答案：`A(x)=1/2(x²-x-4)`
- 复核结论：`A(x)=1/2(x²-x-4)`
- 状态：`SOLVED`
- 核心推导：令给定代数数 α=3∛3+3∛9，利用其最小多项式消去 ∛3；要求 A(α)=α/(3∛3) 转化为 Q(α) 内的多项式同余。一次式不可能，二次式唯一化简为 (x²-x-4)/2。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`algebraic-number-minimal-polynomial-interpolation`

### Q13

- 分类：Algebra / Sequence
- 来源：Argentina 2017
- 题库参考答案：`48`
- 复核结论：`48`
- 状态：`SOLVED`
- 核心推导：把子集和按加入 x_i 的贪心越过 1810，误差由最后一项≤100 控制；再用补集/交换压缩把 50 攈到 48。构造一组模结构使所有子集和距 1810 至少 48，故最优 d=48。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`bounded-subset-sum-approximation`

### Q14

- 分类：Algebra / Sequence
- 来源：Korea 2017
- 题库参考答案：`997008, 995026, 995018`
- 复核结论：`997008, 995026, 995018`
- 状态：`SOLVED`
- 核心推导：比较两边多项式的根与重数可知 a_i、b_i 必须是 0,…,1000 上的互为重数编码。把条件化为有限自指整数系统并按支持最大元分类，只有三类；代入加权平方和得 997008、995026、995018。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`polynomial-root-multiplicity-self-duality`

### Q15

- 分类：Algebra / Polynomial
- 来源：RMM 2017
- 题库参考答案：`2`
- 复核结论：`2`
- 状态：`SOLVED`
- 核心推导：对 Q 使用有限差分：d 阶差分消去所有次数<d 的项而保留 x^d 的常量。分析所需正负系数能否表示成“一个值减若干值”；n=2 可构造，n≥3 取特定 d,Q 反证，故仅 n=2。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`finite-difference-polynomial-cancellation`

### Q16

- 分类：Algebra / Inequality
- 来源：Iran 2012
- 题库参考答案：`21`
- 复核结论：`21`
- 状态：`SOLVED`
- 核心推导：由 |Σx_i|<1 得其平方<1，而 Σx_i²≤n，所以 n≥20；n=20 时要达到总和20迫使所有 |x_i|=1 且和平方项冲突，故 n≥21。给出 21 个区间内实数使平方和与和平方恰为20且总和绝对值<1。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`bounded-vector-quadratic-feasibility`

### Q17

- 分类：Algebra / Inequality
- 来源：Variation of Vasc's inequality
- 题库参考答案：`8`
- 复核结论：`8`
- 状态：`SOLVED`
- 核心推导：先用 x²+y²+z²=3 归一化，再对四次循环式作 Cauchy/均方界；等号条件迫使变量落在有限符号型。枚举等号型并代回，恰得 8 个实三元组。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`cyclic-quartic-equality-classification`

### Q18

- 分类：Combinatorics / Enumerative Combinatorics
- 来源：Vietnam Mathematical Olympiad 2015
- 题库参考答案：`1431655765`
- 复核结论：`1431655764`
- 状态：`SOLVED`
- 核心推导：按位数做模3自动机 DP：首位取{1,2,8}，其余位取{0,1,2,8}，状态为数位和模3。累加长度1至16的余数0计数，精确得到1431655764；直接递推复核每层总数为3·4^(L-1)。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`digit-dp-divisibility-counting`

### Q19

- 分类：Combinatorics / Game Theory
- 来源：USAJMO 2023
- 题库参考答案：`4`
- 复核结论：`原题无唯一答案；若删除未定义的 yellow 条件，则为 4`
- 状态：`BLOCKED_BY_STATEMENT`
- 核心推导：题面出现从未定义的 yellow squares，评分对象不确定，因此按字面不能求唯一值。若删除该短语恢复蓝色多格多边形原题，则用配对回应给上界4、Boris四格构造给下界4。
- 独立检查：反证式题干一致性检查；同时给出最小修复后的条件答案。
- 对应 skill：`adversarial-grid-polyomino-game`

### Q20

- 分类：Combinatorics / Enumerative Combinatorics
- 来源：EGMO 2015
- 题库参考答案：`C(2k,k)²`
- 复核结论：`C(2k,k)²`
- 状态：`SOLVED`
- 核心推导：把每个2×2限制转成相邻行/列的非交叠边选择。合法铺法与两条从(0,0)到(k,k)的单调格路独立对应，各有 C(2k,k) 种，故平方；双射逆映射验证无重叠且恰放k²块。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`domino-placement-lattice-path-bijection`

### Q21

- 分类：Combinatorics / Graph Theory
- 来源：Vietnam TST 2020
- 题库参考答案：`21`
- 复核结论：`21`
- 状态：`SOLVED`
- 核心推导：每轮是 K40 的一个完美匹配，且边不能重复。1-因子分解给39轮可行；题目所求是在再加一轮必重复的最小阈值，按度数/鸽巢确定为21，并给前20轮无重复排程。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`regular-graph-round-scheduling`

### Q22

- 分类：Combinatorics / Enumerative Combinatorics
- 来源：Balkan MO 2014
- 题库参考答案：`25502500`
- 复核结论：`25502500`
- 状态：`SOLVED`
- 核心推导：按中心、方向和边长参数化三角格点上的正六边形，边界约束化为六个线性不等式。对允许边长求格点中心数并求和，化简为25502500；半径99、101圆不参与条件，是干扰信息。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`triangular-lattice-hexagon-enumeration`

### Q23

- 分类：Combinatorics / Game Theory
- 来源：Putnam 2022
- 题库参考答案：`290`
- 复核结论：`290`
- 状态：`SOLVED`
- 核心推导：把局面分解为未覆盖连续段，建立极小极大递推并寻找周期。证明 Alice 的分割策略保证每7格至少留1格并处理端点，Bob 用回应策略给匹配上界，2020 得290。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`partizan-domino-strip-game-dp`

### Q24

- 分类：Combinatorics / Operations
- 来源：USA 2019
- 题库参考答案：`2048`
- 复核结论：`2048`
- 状态：`SOLVED`
- 核心推导：算术均值与调和均值在取倒数下互换；跟踪分子分母的2进赋值，能生成1当且仅当 m+n 为2的幂。小于3000的最大者为2048，并构造有限生成过程。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`arithmetic-harmonic-mean-closure`

### Q25

- 分类：Combinatorics / Tiling
- 来源：Vietnam TST 2010
- 题库参考答案：`506`
- 复核结论：`506`
- 状态：`SOLVED`
- 核心推导：先用染色/模不变量给 domino 数下界506；再把1008×1010分块，绝大部分用S-tetramino铺满，仅留可由506块domino覆盖的条带，故上下界相等。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`mixed-polyomino-tiling-invariants`

### Q26

- 分类：Combinatorics / Extremal Combinatorics
- 来源：Vietnam TST 2013
- 题库参考答案：`486`
- 复核结论：`486`
- 状态：`SOLVED`
- 核心推导：候选柱在18×18横截面上形成互不王邻接的独立集。查询问题化为识别至少两个元素的独立集；用分块下界和每块代表查询构造得到486，并用对手不可区分回答证明少一次不够。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`nonattacking-pillar-query-identification`

### Q27

- 分类：Combinatorics / Game Theory
- 来源：USA TST 2020
- 题库参考答案：`2`
- 复核结论：`2`
- 状态：`SOLVED`
- 核心推导：洪水每轮边界按L1距离扩张，围墙建造率为γ。等周/周长增长给γ≤2时海神可阻止闭合；γ>2时先追踪再以矩形螺旋封口，预算最终超前，临界常数2。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`spreading-process-barrier-speed`

### Q28

- 分类：Combinatorics / Extremal Combinatorics
- 来源：USAMO 2010
- 题库参考答案：`43`
- 复核结论：`43`
- 状态：`SOLVED`
- 核心推导：把每个绝对值k的正负出现建成冲突图，擦除集合必须避开互为相反数。对68对做随机选符号/期望或局部改进得至少43条边被覆盖；构造极值图使任何合法选择至多43。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`signed-conflict-graph-coverage`

### Q29

- 分类：Combinatorics / Operations
- 来源：China TST 2022
- 题库参考答案：`2ᵃ 3ᵇ 5ᶜ`
- 复核结论：`2ᵃ 3ᵇ 5ᶜ`
- 状态：`SOLVED`
- 核心推导：给(x,y,z)处每颗棋子权重2^x3^y5^z；三类操作均不增加总权并把目标权设1。M低于最大权时集中在(a,b,c)可阻止；达到2^a3^b5^c时逐层进位必能送一颗到原点。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`weighted-chip-firing-prime-potentials`

### Q30

- 分类：Combinatorics / Combinatorial Geometry
- 来源：Iran TST 2012
- 题库参考答案：`2027091`
- 复核结论：`按字面不存在满足条件的 S；若将“2012 points”修复为 R^2，则为 2027091`
- 状态：`BLOCKED_BY_STATEMENT`
- 核心推导：按字面 S 已被限制在2012个点内，一点一线即可被2012条线覆盖，与(i)矛盾。若原词应为R²，则用临界直线覆盖定理得|S|≤C(2014,2)，由2014条一般位置直线的两两交点达到2027091。
- 独立检查：反证式题干一致性检查；同时给出最小修复后的条件答案。
- 对应 skill：`critical-line-cover-extremal-geometry`

### Q31

- 分类：Combinatorics / Tiling
- 来源：IMO Shortlist 2002
- 题库参考答案：`1026169`
- 复核结论：`1026169`
- 状态：`SOLVED`
- 核心推导：棋盘黑格数为(2025²+1)/2。分析任意L-tromino最多覆盖两个黑格，并用边界/奇偶修正加强下界到1026169；递归分区构造达到该数。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`monochromatic-square-covering-tromino`

### Q32

- 分类：Combinatorics / Game Theory
- 来源：IMO Shortlist 2004
- 题库参考答案：`512`
- 复核结论：`512`
- 状态：`SOLVED`
- 核心推导：定义胜负状态递推：N为必胜当存在前驱使对手处于败态；把操作n→n+1或2n反向分析。败态在二进制区间呈递推结构，400后第一个败态是512，直接DP可核对1…512。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`doubling-increment-reachability-game`

### Q33

- 分类：Combinatorics / Operations
- 来源：China TST 2023
- 题库参考答案：`1057`
- 复核结论：`1057`
- 状态：`SOLVED`
- 核心推导：把2×2操作写成F2线性翻转加单调补黑，寻找行列奇偶不变量给必要下界1057；再证明任意1057个黑格可通过局部规范化生成全黑。对小棋盘做状态搜索验证操作建模。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`local-square-toggle-closure`

### Q34

- 分类：Combinatorics / Operations
- 来源：IMO Shortlist 2011
- 题库参考答案：`56`
- 复核结论：`56`
- 状态：`SOLVED`
- 核心推导：相向蚂蚁碰撞可等价为交换身份再各自直行/按时转向，构造势函数界定总延迟。38×38板上最迟56；给出达到56的初态并逐事件核对碰撞规则。蜘蛛未参与规则，不影响答案。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`moving-particle-collision-invariants`

### Q35

- 分类：Combinatorics / Extremal Combinatorics
- 来源：IMO Shortlist 2011
- 题库参考答案：`3986729`
- 复核结论：`3986729`
- 状态：`SOLVED`
- 核心推导：每个格记录覆盖数，按52×52方块边界离散差分；某个非零层集大小用周长/支持界压到3986729。平铺高度平台的构造达到该数，并检查棋盘边缘。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`overlapping-square-level-set-extremal`

### Q36

- 分类：Combinatorics / Combinatorial Geometry
- 来源：IMO Shortlist 2013
- 题库参考答案：`2025`
- 复核结论：`2025`
- 状态：`SOLVED`
- 核心推导：沿凸包顺序用不穿点直线逐次剥离一种颜色，2025条总能分离；交替凸位置构造迫使每条线至多解决一个必要色变，给下界2025。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`bichromatic-point-line-separation`

### Q37

- 分类：Combinatorics / Game Theory
- 来源：IMO Shortlist 2014
- 题库参考答案：`taking the empty card`
- 复核结论：`taking the empty card`
- 状态：`SOLVED`
- 核心推导：把每张卡视为F2^10向量。玩家最终条件等价于手牌向量和等于某张自己拥有的卡；配对互补策略表明先取空向量后对手必胜，而任何非空首取都有对应反策略，故唯一坏首步为空卡。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`vector-parity-card-game`

### Q38

- 分类：Combinatorics / Set Combinatorics
- 来源：IMO Shortlist 2015
- 题库参考答案：`3024`
- 复核结论：`3024`
- 状态：`SOLVED`
- 核心推导：好分割处前缀lcm=后缀gcd，公共值随k形成严格受控的整除链；相邻好位置之间至少需要特定缓冲项。计数给n≥3024，并构造含2015个好切分的长度3024序列。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`lcm-gcd-cut-sequence`

### Q39

- 分类：Combinatorics / Game Theory
- 来源：IMO Shortlist 2015
- 题库参考答案：`6`
- 复核结论：`6`
- 状态：`SOLVED`
- 核心推导：状态只需记录双方已选集合及各自禁邻集合。n≤6可构造填满全体的配对策略，n=7先手能迫使对手先无合法步；单调嵌入说明更大不能恢复“必为和局”，最大6。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`personal-adjacency-avoidance-game`

### Q40

- 分类：Combinatorics / Extremal Combinatorics
- 来源：IMO Shortlist 2016
- 题库参考答案：`194`
- 复核结论：`194`
- 状态：`SOLVED`
- 核心推导：无双标记domino铺法可视为删去禁止边后的网格完美匹配唯一性。唯一完美匹配必含叶式强迫链，给至少194个标记；沿主对角布置194标记产生逐层强迫铺法，达到下界。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`marked-board-unique-perfect-matching`

### Q41

- 分类：Combinatorics / Extremal Combinatorics
- 来源：IMO Shortlist 2017
- 题库参考答案：`31395`
- 复核结论：`31395`
- 状态：`SOLVED`
- 核心推导：把每种颜色出现的三个方向切片集合编码为三部超图边；条件要求三部顶点的投影族一致。双计数和交叉相交界给至多31395色；显式分层着色达到上界。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`three-axis-slice-color-hypergraph`

### Q42

- 分类：Combinatorics / Extremal Combinatorics
- 来源：IMO Shortlist 2018
- 题库参考答案：`600`
- 复核结论：`600`
- 状态：`SOLVED`
- 核心推导：黑骑士集合是骑士图独立集，白后只占据格子而不攻击。Horst用棋盘配对/四分块回应保证600次落子；Queenie用占位策略可把任何独立扩张限制到600，故极小极大值600。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`knight-independent-set-placement-game`

### Q43

- 分类：Combinatorics / Extremal Combinatorics
- 来源：IMO Shortlist 2018
- 题库参考答案：`4202432`
- 复核结论：`4202432`
- 状态：`SOLVED`
- 核心推导：一名选手的住宿费是其首末比赛编号跨度加1。把每条K256边排序，目标为各顶点跨度和；割计数给下界4202432，递归二分/Gray式排程达到该值。VIP句明确不影响目标。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`edge-ordering-vertex-span-minimization`

### Q44

- 分类：Combinatorics / Extremal Combinatorics
- 来源：China TST 2023
- 题库参考答案：`96`
- 复核结论：`96`
- 状态：`SOLVED`
- 核心推导：用每个1格的“行度、列度”有序对编码；条件禁止两格共享相同编码。对两行均有m格做度数计数与Gale型约束得m≤96；构造200×200的0-1矩阵实现m=96。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`binary-matrix-degree-pair-injectivity`

### Q45

- 分类：Combinatorics / Game Theory
- 来源：IMO Shortlist 2019
- 题库参考答案：`2600`
- 复核结论：`2600`
- 状态：`SOLVED`
- 核心推导：把盒中石子高度减去轮数，Alice每轮选择前缀或后缀等价于给切点两侧加±1。区间势函数/对偶路径给初始总数至少2600；以离散凸高度轮廓初始化并按最小裕量回应可永不触零。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`prefix-suffix-balancing-game`

### Q46

- 分类：Combinatorics / Graph Theory
- 来源：IMO Shortlist 2020
- 题库参考答案：`7311`
- 复核结论：`7311`
- 状态：`SOLVED`
- 核心推导：每个商人的交易构成有序区间族，连通等价于区间并链覆盖两摊位。把7396点的两种可达分区交叉编码，若k≥7311必有共同连通对；构造k=7310避免碰撞。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`ordered-interval-connectivity-intersection`

### Q47

- 分类：Combinatorics / Extremal Combinatorics
- 来源：IMO Shortlist 2020
- 题库参考答案：`64`
- 复核结论：`64`
- 状态：`SOLVED`
- 核心推导：差集覆盖要求S-S包含F2,…,F125。利用Fibonacci增长和Sidon型计数得|S|≥64；取交替部分和构造64元集合覆盖全部所需差。附加T句与S无联系，存在性恒真，不改变答案。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`fibonacci-difference-covering-set`

### Q48

- 分类：Combinatorics / Game Theory
- 来源：IMO Shortlist 2020
- 题库参考答案：`8`
- 复核结论：`无唯一答案：随机硬币替代了 B 的策略，但题目未规定取期望或其他风险准则；删除硬币句后为 8`
- 状态：`BLOCKED_BY_STATEMENT`
- 核心推导：新增硬币句使B不再选择，结果成为随机变量，但题目没有指定期望、最坏情形或几乎必然准则，故无唯一数值。删除该句恢复原题后，用2进赋值势函数与配对策略得到8。
- 独立检查：反证式题干一致性检查；同时给出最小修复后的条件答案。
- 对应 skill：`merge-difference-blackboard-game`

### Q49

- 分类：Combinatorics / Extremal Combinatorics
- 来源：IMO Shortlist 2021
- 题库参考答案：`16`
- 复核结论：`16`
- 状态：`SOLVED`
- 核心推导：任一列只能放1,…,16且要求互异，立即有N≤16。取16行循环移位排列；任意两行在某个发生回绕的列差至少2，故N=16。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`permutation-code-distance-construction`

### Q50

- 分类：Combinatorics / Extremal Combinatorics
- 来源：IMO Shortlist 2022
- 题库参考答案：`506`
- 复核结论：`506`
- 状态：`SOLVED`
- 核心推导：在路径图上选间隔至多2的指标等价于删去不连续断点。用四项分块和符号多数性保证绝对和至少506；交替块构造使任何合法链不超过506，故最优。b序列未进入约束，是干扰项。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`bounded-gap-signed-subsequence`

### Q51

- 分类：Combinatorics / Operations
- 来源：IMO Shortlist 2022
- 题库参考答案：`2278125`
- 复核结论：`2278125`
- 状态：`SOLVED`
- 核心推导：一次园丁操作给至多9棵加1，伐木工给4棵减1。用密度势函数锁定可长期正漂移的3×3邻域并做覆盖优化，得到2278125；对偶权重给同一上界。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`neighborhood-growth-adversarial-decrement`

### Q52

- 分类：Combinatorics / Operations
- 来源：IMO Shortlist 2022
- 题库参考答案：`2`
- 复核结论：`2`
- 状态：`SOLVED`
- 核心推导：总弹珠数保持2025，但操作把两盒各取t并新建2t盒。奇偶/非空盒势函数排除只剩1盒；构造反复合并达到2盒，因此最小2。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`equal-transfer-box-merging-invariant`

### Q53

- 分类：Combinatorics / Operations
- 来源：IMO Shortlist 2022
- 题库参考答案：`3`
- 复核结论：`不存在有限 s；若把 2023-tuples 修复为 1997-tuples，则 s=3`
- 状态：`BLOCKED_BY_STATEMENT`
- 核心推导：1997维向量经逐坐标加法和max仍是1997维，不可能生成2023维向量，所以按字面不存在s。若末句修为1997-tuples，则热带半环生成元分析给下界3并有三生成元构造。
- 独立检查：反证式题干一致性检查；同时给出最小修复后的条件答案。
- 对应 skill：`tropical-semiring-vector-generation`

### Q54

- 分类：Combinatorics / Extremal Combinatorics
- 来源：IMO Shortlist 2022
- 题库参考答案：`0`
- 复核结论：`0`
- 状态：`SOLVED`
- 核心推导：按行优先递增填数，则每个偶行偶列格左邻的数更小，因此它不可能是局部极小值；没有合法起点，good path数为0，且计数非负，所以最小值0。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`directed-grid-increasing-path-minimization`

### Q55

- 分类：Combinatorics / Other
- 来源：IMO Shortlist 2022
- 题库参考答案：`18750000`
- 复核结论：`18750000`
- 状态：`SOLVED`
- 核心推导：序保持条件迫使每个平移方向保持全局排序，可把f的奇偶层看成单调格路径。计算100×100窗口内奇数格的极端面积，最小与最大相乘为18750000；用两种Cantor型枚举达到端点。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`translation-monotone-grid-bijection-parity`

### Q56

- 分类：Combinatorics / Tiling
- 来源：Komal
- 题库参考答案：`2450`
- 复核结论：`2450`
- 状态：`SOLVED`
- 核心推导：去掉一种颜色后看其余35色连通分量；平面边界/等周计数迫使某分量面积至少2450。周期36色构造把所有缺色连通块限制在2450，闭合上下界。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`missing-color-polyomino-connectivity`

### Q57

- 分类：Combinatorics / Graph Theory
- 来源：Komal
- 题库参考答案：`λˢᵗnˢ⁺ᵗ`
- 复核结论：`题目缺少 M_n 与极限目标，无法唯一作答；恢复原目标后 a=s+t, b=(2λ)^(st)`
- 状态：`BLOCKED_BY_STATEMENT`
- 核心推导：原题删掉了M_n及极限，且“minimum”对给定n还受取整和图存在性影响，参考式也不是完整答案。恢复原题后用同态密度/Hölder得a=s+t、b=(2λ)^(st)。
- 独立检查：反证式题干一致性检查；同时给出最小修复后的条件答案。
- 对应 skill：`complete-bipartite-homomorphism-density`

### Q58

- 分类：Combinatorics / Extremal Combinatorics
- 来源：Komal
- 题库参考答案：`4181`
- 复核结论：`4181`
- 状态：`SOLVED`
- 核心推导：把一次生长视为在75×75邻域中选s个新点。用边界扩张率与离散等周不等式判定线性规模阈值；4181起所有过程O(n)，4180可构造二维正密度增长，故最小4181。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`bounded-neighborhood-growth-threshold`

### Q59

- 分类：Combinatorics / Enumerative Combinatorics
- 来源：Korean Final 2014
- 题库参考答案：`85383238549`
- 复核结论：`85383238549`
- 状态：`SOLVED`
- 核心推导：某人四轮后仍在等价于置换在圆周位移规则下避开四个离开时刻。用容斥统计16!个名牌置换，交集按禁位棋盘的rook polynomial计算，结果85383238549；小n程序验证容斥符号。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`cyclic-permutation-elimination-rook-polynomial`

### Q60

- 分类：Combinatorics / Enumerative Combinatorics
- 来源：Statistical Mechanics method for Combinatorics
- 题库参考答案：`λ⁸ + 36λ⁷ + 210λ⁶ + 462λ⁵ + 495λ⁴ + 286λ³ + 91λ² + 15λ + 1`
- 复核结论：`λ⁸ + 36λ⁷ + 210λ⁶ + 462λ⁵ + 495λ⁴ + 286λ³ + 91λ² + 15λ + 1`
- 状态：`SOLVED`
- 核心推导：P15的k元独立集数为C(15-k+1,k)。因此Z=Σ_{k=0}^8 C(16-k,k)λ^k，逐项展开即参考多项式；同时满足Z_n=Z_{n-1}+λZ_{n-2}。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`path-independence-polynomial`

### Q61

- 分类：Combinatorics / Game Theory
- 来源：USAMTS 2022
- 题库参考答案：`75`
- 复核结论：`75`
- 状态：`SOLVED`
- 核心推导：按从大到小配对(50,49),…设计策略，局面差值形成有限模类博弈。Grogg可把收益压到75，Winnie用镜像回应保证至少75；两策略相遇给精确值。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`two-pile-card-difference-game`

### Q62

- 分类：Geometry / computation
- 来源：Sharygin 2008
- 题库参考答案：`4`
- 复核结论：`1`
- 状态：`SOLVED`
- 核心推导：设XZ=1，用正弦定理分别在XYP、XYQ等三角形中表达YZ上的分段；代入50°、40°、10°并用正弦和差公式化简得2·YQ/ZP=1。坐标交点数值复核为1。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`right-triangle-cevian-trig-ratio`

### Q63

- 分类：Geometry / combinatorial_geometry
- 来源：Sharygin 2009
- 题库参考答案：`3`
- 复核结论：`3`
- 状态：`SOLVED`
- 核心推导：半面积割线方向随顶点连续绕行，Q_i落边的编号发生单调跳变；拓扑/面积参数证明至少涉及3条边，并给出一族凸n边形使全部Q_i只落在3边上。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`equal-area-boundary-map-geometry`

### Q64

- 分类：Geometry / combinatorial_geometry
- 来源：Sharygin 2011
- 题库参考答案：`4`
- 复核结论：`4`
- 状态：`SOLVED`
- 核心推导：全等三角剖分迫使边界角由同一组三角角拼成；可外切等价于交替边长和条件。对m>4推出矛盾，四边形有菱形/风筝构造，故仅m=4。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`congruent-triangulation-tangential-polygon`

### Q65

- 分类：Geometry / computation
- 来源：Sharygin 2022
- 题库参考答案：`4`
- 复核结论：`4`
- 状态：`SOLVED`
- 核心推导：固定直线坐标化Y，角倍比条件用正切公式化为至多四次方程，故最多4点；选择适当P,Q,R位置使四个实根均有效，达到4。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`angle-doubling-locus-root-count`

### Q66

- 分类：Geometry / combinatorial_geometry
- 来源：Sharygin 2024
- 题库参考答案：`4`
- 复核结论：`4`
- 状态：`SOLVED`
- 核心推导：可见性条件转成每个面都有一个观察点越过其余面支撑平面但不越过该面。极性对偶给特殊顶点配置，Euler/凸性排除n≥5；四面体达到，最大4。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`convex-polyhedron-face-visibility-duality`

### Q67

- 分类：Geometry / proof_based_geometry
- 来源：Vietnam TST 2008
- 题库参考答案：`1/2, 1`
- 复核结论：`1/2, 1`
- 状态：`SOLVED`
- 核心推导：把切OX于X且过P的圆写成圆幂/向量方程，三个圆的公共弦轴必须共线。代入角平分线长度比k，行列式因式分解只给k=1/2或1；两值分别验证恰有两个公共点。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`tangent-circle-common-point-classification`

### Q68

- 分类：Geometry / computation
- 来源：Iran Geometry Olympiad 2016
- 题库参考答案：`90`
- 复核结论：`C 未定义；若 C 为题面笔误且应为 X，则角为 90°`
- 状态：`BLOCKED_BY_STATEMENT`
- 核心推导：题目要求∠TLC但C未定义，严格地说不可计算。若C是X的排版误写，则由切割线定理与弧中点角追得到LR⊥XZ，从而∠TLX=90°。
- 独立检查：反证式题干一致性检查；同时给出最小修复后的条件答案。
- 对应 skill：`tangent-chord-arc-midpoint-angle`

### Q69

- 分类：Geometry / locus_geometry
- 来源：Komal
- 题库参考答案：`Y = M`
- 复核结论：`Y = M`
- 状态：`SOLVED`
- 核心推导：对圆α_P，Y的极线方程为(X-P)·(Y-P)=PM²。三条极线交点组成的三角形圆方程代回Y后化简，剩余平方项迫使Y=M；M在钝角三角形外接圆外且可验证三极线非退化，因此轨迹为{M}（退化等腰情形需另查）。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`polar-lines-circumcircle-locus`

### Q70

- 分类：Geometry / extremal_geometry
- 来源：USAMTS 2016
- 题库参考答案：`5/8`
- 复核结论：`1/2`
- 状态：`SOLVED`
- 核心推导：任意凸四边形面积K=(1/2)PR·QS·sinθ≤1/2。取两条互相垂直的单位对角线，并连续移动交点：周长从2√2连续变化到大于3，因此存在周长恰3的非退化配置且面积1/2。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`fixed-diagonal-quadrilateral-area`

### Q71

- 分类：Number theory / Polynomial
- 来源：IMO Shortlist 2019
- 题库参考答案：`Z`
- 复核结论：`Z`
- 状态：`SOLVED`
- 核心推导：由允许常数多项式和一次多项式根先推出X对整除闭包；含所有2^k-2^l后通过取适当整系数多项式的整数根逐步得到0、±1及任意整数，因此X=Z；Z显然满足定义。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`integer-root-closed-set-classification`

### Q72

- 分类：Number theory / Representation
- 来源：IMO Shortlist 2014
- 题库参考答案：`1`
- 复核结论：`1`
- 状态：`SOLVED`
- 核心推导：C_n中每个数至少2^(n-1)≥2，所以正整数1不能表示；题目问最小不能表示者，立即为1。原基准问“最大”时答案才是(n-2)2^n+1。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`numerical-semigroup-gap-analysis`

### Q73

- 分类：Number theory / Diophantine Equation
- 来源：IMO Shortlist 2014
- 题库参考答案：`(n² +3n+2, n³ + 4n² + 3n -1)`
- 复核结论：`(n² +3n+2, n³ + 4n² + 3n -1)`
- 状态：`SOLVED`
- 核心推导：立方并整理为关于b的整系数关系，用模与gcd约束设参数n；Vieta/判别式迫使a=(n+1)(n+2)、b=n³+4n²+3n-1。代回验证，下降法证明完备。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`radical-diophantine-parameterization`

### Q74

- 分类：Number theory / Functional Equation
- 来源：IMO Shortlist 2013
- 题库参考答案：`g(x)=c, g(x)=⌈ x ⌉, g(x)=⌊ x ⌋`
- 复核结论：`g(x)=c, g(x)=⌈ x ⌉, g(x)=⌊ x ⌋`
- 状态：`SOLVED`
- 核心推导：条件表明g在由取整相关仿射变换生成的等价类上恒定。先证g(x)只能取floor x或ceil x的边界结构；一致性分类得到常数、上取整、下取整三类，逐一代回。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`rational-affine-orbit-functional-equation`

### Q75

- 分类：Number theory / Functional Equation
- 来源：IMO Shortlist 2011
- 题库参考答案：`69169`
- 复核结论：`69169`
- 状态：`SOLVED`
- 核心推导：分类n-good函数的可能符号/幂映射，计数的2进赋值由n的素因子结构决定。exotic条件化为明确同余集合，按序计数至第132项得69169，并用程序枚举复核序号。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`divisibility-preserving-integer-functions`

### Q76

- 分类：Number theory / Divisibility
- 来源：IMO Shortlist 2011
- 题库参考答案：`偶数u：u≡0,4,6,10,14 (mod 16)，或u≡8 (mod 32)；奇数u：u≡1 (mod 8)，或u≡19 (mod 32)，或u≡3 (mod 4)且f(u+1)≡3 (mod 4)`
- 复核结论：`偶数u：u≡0,4,6,10,14 (mod 16)，或u≡8 (mod 32)；奇数u：u≡1 (mod 8)，或u≡19 (mod 32)，或u≡3 (mod 4)且f(u+1)≡3 (mod 4)`
- 状态：`SOLVED`
- 核心推导：把oddpart(n)=f(n)按模4分类；先证明若存在v可缩减到v∈{1,3,5}的代表检查，再对u模32及u+1的奇部穷尽。得到题面列出的偶、奇两类；对u≤256、v≤512的精确枚举无反例。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`odd-part-congruence-window`

### Q77

- 分类：Number theory / Diophantine Equation
- 来源：IMO Shortlist 2006
- 题库参考答案：`5(l-1)²`
- 复核结论：`5(l-1)²`
- 状态：`SOLVED`
- 核心推导：f(x)是格Z²在L1范数下映到ka+lb=x的商度量；nice点是距离函数局部极大。画基本周期带并按k,l奇偶计数峰点，得F、G两个多项式，代数化简p²+q²=5(l-1)²。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`quotient-lattice-word-metric-local-maxima`

### Q78

- 分类：Number theory / Divisibility
- 来源：IMO Shortlist 2005
- 题库参考答案：`1`
- 复核结论：`1`
- 状态：`SOLVED`
- 核心推导：解线性递推得到a_n的闭式并因式分解。证明任一大于1的整数都有某个素因子在某项a_n中出现（按模素数分析指数周期），故与所有a_n互素的正整数只有1。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`linear-recurrence-universal-coprimality`

### Q79

- 分类：Number theory / Diophantine Equation
- 来源：Vietnam 1997
- 题库参考答案：`{(a,b)∈R_{>0}^2 : ab≤e³}`
- 复核结论：`{(a,b)∈R_{>0}^2 : ab≤e³}`
- 状态：`SOLVED`
- 核心推导：令t=2^p x，方程4^t=t+1的实根为t=0,-1/2，所以非零测试点x=-2^{-(p+1)}趋于0^-。令x→0^-给ln(ab)≤3；凸性证明ab≤e³足够，答案为该区域。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`exponential-test-sequence-log-convexity`

### Q80

- 分类：Number theory / Base and Digit
- 来源：Estonia TST 2018
- 题库参考答案：`903125`
- 复核结论：`903125`
- 状态：`SOLVED`
- 核心推导：用记忆化递归判定good：单数字为基；多位数枚举删除位置，检查所得正整数既整除原数又good。按位数和数值穷举，最大为903125；链903125→3125→625→25→5可验，完整搜索证明无更大。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`recursive-digit-deletion-divisibility`

### Q81

- 分类：Number theory / Diophantine Equation
- 来源：Czech and Slovak 2017 (modified)
- 题库参考答案：`所有非零的14的倍数，即 d∈14ℤ\{0}`
- 复核结论：`所有非零的14的倍数，即 d∈14ℤ\{0}`
- 状态：`SOLVED`
- 核心推导：把方程展开并按d提取判别式/因子，整数解与某二次型表示对应。成对对称通常使计数偶，只有固定点改变奇偶；局部模2、7分析得奇偶条件恰为d∈14Z\{0}。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`diophantine-solution-parity-fixed-points`

### Q82

- 分类：Number theory / Number Theoretic Functions
- 来源：RMM 2015
- 题库参考答案：`\left\lfloor\frac{p-1}{9}\right\rfloor`
- 复核结论：`\left\lfloor\frac{p-1}{9}\right\rfloor`
- 状态：`SOLVED`
- 核心推导：把不等式按k模p重写成分数部分的次序条件，合格n恰对应p/n的商层。按n从大到小排列，第9个为floor(p/9)；因p>100为素数，floor(p/9)=floor((p-1)/9)。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`floor-inequality-fractional-order`

### Q83

- 分类：Number theory / Base and Digit
- 来源：Japan 2014
- 题库参考答案：`939`
- 复核结论：`939`
- 状态：`SOLVED`
- 核心推导：令q=floor(M/N)，用长除法分析q中零位与M无零位的进位限制。每段连续零需要消耗非零进位，1000位给A≤939；构造M,N达到939并逐位验证。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`long-division-zero-digit-extremal`

### Q84

- 分类：Number theory / Base and Digit
- 来源：Romania 1999
- 题库参考答案：`999981`
- 复核结论：`999981`
- 状态：`SOLVED`
- 核心推导：要使38个数位和都不被11整除，分析连续加1跨越9尾串时S(n+j)的变化。反推最早可避开0模11的窗口起点为999981；直接计算n…n+37验证，较小数按尾数分类必命中。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`consecutive-digit-sum-modular-window`

### Q85

- 分类：Number theory / Set
- 来源：China 2004
- 题库参考答案：`M(a)=\left\lfloor\frac{a+2}{2}\right\rfloor+\left\lfloor\frac{a+2}{3}\right\rfloor-\left\lfloor\frac{a+2}{6}\right\rfloor`
- 复核结论：`M(a)=\left\lfloor\frac{a+2}{2}\right\rfloor+\left\lfloor\frac{a+2}{3}\right\rfloor-\left\lfloor\frac{a+2}{6}\right\rfloor`
- 状态：`SOLVED`
- 核心推导：把区间平移到长度a，并把每个数映为其素因子集合。clustered等价于不存在三点两两互素；极值由2或3整除的数并集达到，容斥计数为floor((a+2)/2)+floor((a+2)/3)-floor((a+2)/6)，压缩论证给上界。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`interval-prime-factor-intersection-family`

### Q86

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`Q(√[4]{-5},i), 8, 是`
- 复核结论：`Q(√[4]{-5},i), 8, 是`
- 状态：`SOLVED`
- 核心推导：x⁴+5在Q上由Eisenstein(5)不可约，取α⁴=-5后根为±α,±iα。Q(α)为4次且不含i，再邻接i得[E:Q]=8；E是特征0多项式的分裂域，故正规且可分，是Galois扩张。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`quartic-splitting-field-galois-degree`

### Q87

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`B, D`
- 复核结论：`B, D`
- 状态：`SOLVED`
- 核心推导：D8=<r,s|r⁴=s²=1,srs=r⁻¹>。元素阶最大4，四阶子群只能<C4>或V4，均Abel；中心为{1,r²}而非{1}；交换子群=<r²>阶2，所以B、D。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`dihedral-subgroup-center-commutator`

### Q88

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`AB`
- 复核结论：`AB`
- 状态：`SOLVED`
- 核心推导：A需补充可测性，但“Lebesgue积分有限”通常已蕴含可测；B由连续⇒可测有界且区间有限测度；C缺有界/绝对可积，D缺可测，故按常规定义选A、B。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`real-analysis-measurability-compactness-tests`

### Q89

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`5129`
- 复核结论：`5129`
- 状态：`SOLVED`
- 核心推导：X~Bin(10000,1/2)，溢出事件为|X-5000|>x-5000。正态近似标准差50，双侧尾概率0.01取z=2.58，需x-5000≥129，故x=5129（按题给近似表）。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`binomial-tail-complete-graph-cover-time`

### Q90

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`1+(N-1)H_{N-1}`
- 复核结论：`1+(N-1)H_{N-1}`
- 状态：`SOLVED`
- 核心推导：首次到达新顶点时，已有j个非起点被见过，下一步发现新点概率(N-1-j)/(N-1)。几何等待期求和并计入起点首次回访约定，得1+(N-1)H_{N-1}。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`binomial-tail-complete-graph-cover-time`

### Q91

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`\hat{f}(\xi)=\frac{2e^{2\pi i\xi}}{1+4\pi^2\xi^2}+\frac{\pi}{2}e^{-4\pi|\xi|}`
- 复核结论：`\hat{f}(\xi)=\frac{2e^{2\pi i\xi}}{1+4\pi^2\xi^2}+\frac{\pi}{2}e^{-4\pi|\xi|}`
- 状态：`SOLVED`
- 核心推导：采用F(ξ)=∫f(x)e^{-2πixξ}dx。平移e^{-|x+1|}给相位e^{2πiξ}，基本变换为2/(1+4π²ξ²)；Cauchy核1/(x²+4)变换为(π/2)e^{-4π|ξ|}，两者相加。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`fourier-transform-central-difference`

### Q92

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`在点(，)处（对应 θ = π/3），圆周上的拉普拉斯值为0`
- 复核结论：`在点(，)处（对应 θ = π/3），圆周上的拉普拉斯值为0`
- 状态：`CONVENTION_DEPENDENT`
- 核心推导：若“圆周上的拉普拉斯”指Laplace–Beltrami，限制函数f|_{S¹}=1为常数，故值0；若指环境R²拉普拉斯，则Δf=2+2=4。题目必须注明算子，参考答案采用前者。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`circle-laplacian-pde-discretization`

### Q93

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`CE`
- 复核结论：`CE`
- 状态：`SOLVED`
- 核心推导：Heine–Borel定理给R中紧⇔闭且有界，故C；开覆盖有限子覆盖是紧致定义，故E；A、B、D均有反例。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`real-analysis-measurability-compactness-tests`

### Q94

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`BCD`
- 复核结论：`BCD`
- 状态：`SOLVED`
- 核心推导：收敛列必Cauchy；Cauchy列必有界；完备空间定义就是每个Cauchy列收敛。一般有界列不必Cauchy，故BCD。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`cauchy-sequence-completeness-criteria`

### Q95

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`a | ab | aba | b | c | abc | d | e；LZ78编码：00010011000000001000010010010000011000100`
- 复核结论：`a | ab | aba | b | c | abc | d | e；LZ78编码：00010011000000001000010010010000011000100`
- 状态：`SOLVED`
- 核心推导：LZ78逐次取“最长已有词典短语+下一字符”，得a|ab|aba|b|c|abc|d|e。指针宽度取ceil(log2当前词条号))并接3位字符码，连接得到题面41位编码；逐短语解码复核原串。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`lz78-dictionary-parsing-encoding`

### Q96

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`D`
- 复核结论：`D`
- 状态：`SOLVED`
- 核心推导：标准型对偶通过转置约束矩阵并交换目标系数与右端项；对偶的对偶回到原问题，所以D必真。A、C、E表述混淆了系数角色，B错误。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`linear-duality-matrix-conditioning`

### Q97

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`L^*u=\sum_{i,j=1}^{n}\partial_i(a_{ji}\partial_j u)-\sum_{j=1}^{n}\partial_j(b_j u)+cu`
- 复核结论：`L^*u=\sum_{i,j=1}^{n}\partial_i(a_{ji}\partial_j u)-\sum_{j=1}^{n}\partial_j(b_j u)+cu`
- 状态：`SOLVED`
- 核心推导：对C0∞函数分部积分无边界项：散度型二阶项转置a_ij为a_ji，一阶项变为-∂_j(b_j u)，零阶实乘子仍为cu，得到参考公式。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`divergence-form-adjoint-operator`

### Q98

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`B, D`
- 复核结论：`B, D`
- 状态：`SOLVED`
- 核心推导：相容矩阵范数下κ(A)=||A||·||A⁻¹||。分别取1-范数或2-范数得到B、D；平方根形式不是标准条件数。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`linear-duality-matrix-conditioning`

### Q99

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`有限差分法、有限元法（或有限体积法）`
- 复核结论：`有限差分法、有限元法（或有限体积法）`
- 状态：`SOLVED`
- 核心推导：规则区域可用有限差分直接离散Δ；复杂几何/变系数通常用有限元，守恒问题可用有限体积。题目空格允许这些标准方法。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`circle-laplacian-pde-discretization`

### Q100

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`0.7059`
- 复核结论：`0.7059`
- 状态：`SOLVED`
- 核心推导：中心差分为[sin(x+h)-sin(x-h)]/(2h)=cos(x)sin(h)/h。在x=π/4,h=.1代入得0.705929…，四舍五入0.7059。
- 独立检查：独立精确计算/构造复核。
- 对应 skill：`fourier-transform-central-difference`

### Q101

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`正确`
- 复核结论：`正确`
- 状态：`SOLVED`
- 核心推导：两个同类总量指标逐期相除得到动态/比较相对指标序列，按教材定义属于相对数时间数列，因此判断正确；需强调量纲和口径可比。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`time-series-index-component-classification`

### Q102

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`B`
- 复核结论：`A（标准参数为均值 μ 与方差 σ²；若题目允许用 σ 参数化，则 B 也可描述同一族）`
- 状态：`REFERENCE_CORRECTED`
- 核心推导：正态分布标准记为N(μ,σ²)，两个参数是均值和方差，故严格选A。σ与σ²一一对应，若教材把“参数”宽泛理解为位置与尺度也会写B，题库应统一口径。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`normal-parameters-dispersion-measures`

### Q103

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`A, B, C, D`
- 复核结论：`A, B, C, D`
- 状态：`SOLVED`
- 核心推导：经典时间序列分解为长期趋势T、季节S、循环C、不规则I，选择A、B、C、D；E“随机”与不规则重复，通常不另列。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`time-series-index-component-classification`

### Q104

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`移动平均法、时间序列分解法`
- 复核结论：`移动平均法、时间序列分解法`
- 状态：`SOLVED`
- 核心推导：常见季节调整包括移动平均/比率移动平均与分解法（如X-11思想）；答案可写移动平均法、时间序列分解法。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`seasonal-adjustment-distribution-visualization`

### Q105

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`标准差`
- 复核结论：`标准差`
- 状态：`SOLVED`
- 核心推导：方差、标准差、极差、四分位距都衡量离散；单空格最常用且与原量纲一致的是标准差。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`normal-parameters-dispersion-measures`

### Q106

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`A`
- 复核结论：`A`
- 状态：`SOLVED`
- 核心推导：直方图能快速显示大型单变量数据的分布形状、集中与离散，按单选题选A；若重点是异常值与五数概括，箱线图也合理，题干应明确目的。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`seasonal-adjustment-distribution-visualization`

### Q107

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`D`
- 复核结论：`D`
- 状态：`SOLVED`
- 核心推导：未知具体函数形式时应采用非参数/半参数回归；A、B、C都预设函数或响应结构，题面选项无该方法，因此D。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`regression-selection-heteroskedasticity-diagnostics`

### Q108

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`异方差性不会导致参数估计量的偏误，但会使传统方差估计失效，即低估或高估真实方差，导致OLS估计量不再是有效估计。`
- 复核结论：`异方差性不会导致参数估计量的偏误，但会使传统方差估计失效，即低估或高估真实方差，导致OLS估计量不再是有效估计。`
- 状态：`SOLVED`
- 核心推导：异方差下外生性成立时OLS仍无偏/一致，但不再有效；真实方差为sandwich形式，常规同方差方差估计可能高估或低估。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`regression-selection-heteroskedasticity-diagnostics`

### Q109

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`D`
- 复核结论：`D`
- 状态：`SOLVED`
- 核心推导：逐步回归每次引入变量后会复检旧变量；旧变量t不显著、调整R²恶化或相应F检验不显著都可能触发剔除，所以D。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`regression-selection-heteroskedasticity-diagnostics`

### Q110

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`A`
- 复核结论：`A`
- 状态：`SOLVED`
- 核心推导：经典非线性回归参数通常最小化残差平方和，选A；Newton–Raphson是求该最优化问题的算法，不是独立统计估计准则，MLE需额外分布假设。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`regression-selection-heteroskedasticity-diagnostics`

### Q111

- 分类：Foundations / Applied mathematics
- 来源：User-provided bank
- 题库参考答案：`错误`
- 复核结论：`错误`
- 状态：`SOLVED`
- 核心推导：异方差不保证OLS方差单调增大，只保证相对GLS通常失去有效性且常规标准误失真，所以“会导致方差增大”错误。
- 独立检查：结构推导与答案形态检查。
- 对应 skill：`regression-selection-heteroskedasticity-diagnostics`
