# Spin、Dirac、Thom 与指标型方法

## 障碍与构造

定向黎曼流形可提升到 Spin 结构，当且仅当 (w_2(TM)=0)。Spin 主丛的旋量表示产生旋量丛 (S)，Clifford 乘法和联络给 Dirac 算子 (D:S^+\to S^-)。定向向量丛的 Thom 类是相对上同调中的纤维顶维基本类，Thom 同构把底空间与丛空间的上同调联系起来。

## 解题流程

1. 先检查定向、度量和 (w_2)；若题目只给稳定切丛，说明稳定 Spin 与真实 Spin 的区别。
2. 写 Dirac 的主符号，确认椭圆性；在紧致无边条件下指标有限。
3. 用 Atiyah--Singer：
$
\operatorname{ind}D=\langle \widehat A(TM)\operatorname{ch}(E),[M]\rangle.
$
4. 若使用热核，说明 McKean--Singer 超迹与时间无关，短时展开给拓扑密度。

## 启发与边界

指标是解析核的维数差，不是算子所有特征值之和。边界问题需要 APS 边界条件并出现 eta 不变量；非紧流形需 Fredholm/衰减假设。Thom 类的积分配对可把零点计数、Euler 类和 Poincare 对偶串起来。

## 识别信号

出现 w2=0、Spin 结构、旋量、Dirac 算子、解析指标、Thom 同构、热核超迹时调用；若没有椭圆算子或紧致条件，不能直接写指标公式。

## 选择路线

先确认定向、Spin 和 Clifford 约定；再验证算子椭圆性；紧致无边走 Atiyah--Singer，边界走 APS，非紧走 Fredholm/衰减；零点计数则走 Thom/Euler。

## 推导/计算骨架

用主符号说明椭圆，构造旋量丛和 Dirac 联络；热核超迹在时间上恒定，短时系数给 Â 类与 Chern character 的顶维项。Thom 类通过纤维积分给 Thom 同构，再与零点集合配对。

## 检查与失败条件

指标是核与余核维数差；符号、定向和 Â 类归一化需统一。边界缺少 APS 条件会漏 eta 项，非紧空间缺少衰减会使算子不 Fredholm。

## 高难题启发

把“分析上难算的核维数”转成“曲率多项式的拓扑积分”；遇到零点、障碍和指标同时出现时，优先寻找 Thom 同构和热核不变量的桥。
