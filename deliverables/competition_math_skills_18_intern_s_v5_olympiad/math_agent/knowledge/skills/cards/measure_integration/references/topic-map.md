# 测度积分专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="sigma-measures"></a>
## σ代数、外测度与测度构造 (`sigma-measures`)

- 识别：sigma algebra、Borel、outer measure、Carathéodory、extension
- 主线：先证集合族闭性或外测度性质，再用可测性判据和延拓定理
- 必查条件：区分代数、σ代数、π系统；延拓唯一性通常需σ有限或有限前测度
- 独立校验：空集、补集、可数并及可数可加逐项验证

<a id="measurable-functions"></a>
## 可测函数与简单函数 (`measurable-functions`)

- 识别：measurable、indicator、simple function、Borel measurable
- 主线：用逆像生成族判可测；以单调简单函数逼近非负函数
- 必查条件：定义域/值域σ代数明确；扩展实值函数处理±∞
- 独立校验：检查开区间或半无限区间逆像，注意零集修改

<a id="lebesgue-integral"></a>
## Lebesgue积分与可积性 (`lebesgue-integral`)

- 识别：Lebesgue integral、positive/negative parts、integrable
- 主线：先分正负部；非负函数用简单逼近；一般函数检验∫|f|<∞
- 必查条件：避免∞-∞；等价类按几乎处处理解
- 独立校验：单调性、线性所需可积性及指示函数积分

<a id="convergence"></a>
## 函数列收敛与积分换限 (`convergence`)

- 识别：MCT、Fatou、DCT、a.e. convergence、convergence in measure
- 主线：辨认收敛模式；选择单调、下极限或控制函数定理
- 必查条件：DCT需可积控制函数；Fatou针对非负或统一下界；测度收敛关系需有限测度等附加条件
- 独立校验：构造尖峰/移动峰反例测试缺失条件

<a id="product-measures"></a>
## 乘积测度、Tonelli与Fubini (`product-measures`)

- 识别：product measure、iterated integral、Tonelli、Fubini
- 主线：先判非负或绝对可积，再交换积分次序并处理截面可测性
- 必查条件：标准结论通常要求σ有限；Fubini需绝对可积，Tonelli可允许+∞
- 独立校验：两种迭代次序结果一致且不存在∞-∞

<a id="lp-spaces"></a>
## Lp空间与积分不等式 (`lp-spaces`)

- 识别：Lp、Holder、Minkowski、essential supremum、duality
- 主线：选共轭指数；先标准化再用Young/Hölder/Minkowski
- 必查条件：1≤p≤∞；等号条件及有限测度嵌入方向需核对
- 独立校验：齐次缩放、p=1/∞端点和等号条件

<a id="signed-rn"></a>
## 有符号测度与Radon-Nikodym (`signed-rn`)

- 识别：signed measure、Jordan decomposition、absolute continuity、density
- 主线：Hahn分解→Jordan分解→绝对连续→求密度
- 必查条件：Radon-Nikodym通常需σ有限；总变差与符号部分有限性分清
- 独立校验：密度积分重构原测度，正负部互相奇异

<a id="differentiation"></a>
## Lebesgue微分与最大函数 (`differentiation`)

- 识别：differentiation theorem、Hardy-Littlewood maximal、density point
- 主线：用最大不等式控制坏集，再由稠密类逼近推广
- 必查条件：局部可积；空间和球/区间基满足定理设定
- 独立校验：对连续函数和指示函数验证极限含义
