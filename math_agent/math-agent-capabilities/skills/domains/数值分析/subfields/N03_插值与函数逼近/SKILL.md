---
name: numerical-analysis-interpolation-approximation
description: Numerical analysis skill for interpolation and elementary function approximation. Use when a problem asks for linear interpolation, piecewise linear interpolation, extrapolation, Lagrange interpolation, Newton divided-difference interpolation, Hermite interpolation with derivative data, interpolation error/uniqueness, polynomial construction from tabulated values, or Stirling-type asymptotic approximation for factorial/Gamma-related quantities.
---

# 插值与函数逼近

本 skill 处理“用有限信息构造近似函数”的问题。核心判断不是先选公式，而是先问：题目给的是函数值、导数值、等距节点、局部区间、还是远离节点的预测？不同信息结构决定不同方法。

## 路由

- 只给两个节点，在两点之间估值：读 [线性插值](references/线性插值.md)。
- 给多个节点，但目标点落在某一个小区间内，要求按每段直线估值：读 [分段线性插值](references/分段线性插值.md)。
- 目标点在已知节点区间之外，用邻近趋势预测：读 [线性外推](references/线性外推.md)。
- 给若干互异节点函数值，要求构造唯一低次插值多项式或推导误差项：读 [Lagrange插值](references/Lagrange插值.md)。
- 节点可能逐步增加，要求差商表、嵌套计算或增量更新插值多项式：读 [Newton插值](references/Newton插值.md)。
- 同时给函数值和导数值，或要求节点重合条件：读 [Hermite插值](references/Hermite插值.md)。
- 近似阶乘、组合数、Gamma 函数、含大参数的乘积或概率尾部量级：读 [Stirling渐近近似](references/Stirling渐近近似.md)。

## 总体解题策略

1. 先识别数据类型：函数值、导数值、等距表、非等距表、局部区间、外推点。
2. 再判断目标：构造多项式、求某点近似值、估计误差、证明唯一性，还是比较稳定性。
3. 插值多项式次数由条件数决定：`n+1` 个互异函数值决定次数不超过 `n` 的多项式；若含导数条件，要把每条导数条件也计入约束数。
4. 计算时优先使用结构稳定的形式：少量节点可用 Lagrange；需要增量添加节点或表格计算时用 Newton 差商；重复节点用 Hermite。
5. 误差分析必须写节点乘积因子：`ω(x)=∏(x-x_i)`。目标点靠近节点时误差天然小，远离节点时误差和外推风险会迅速放大。
6. 遇到最小二乘、正交多项式拟合、曲线拟合，路由到 `N07_最小二乘与拟合`；遇到 Richardson 外推，路由到 `N09_外推与收敛加速`；遇到差商求导，路由到 `N04_数值微分`。
