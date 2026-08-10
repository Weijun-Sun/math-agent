---
name: numerical-analysis-quadrature
description: Numerical analysis skill for numerical integration and quadrature. Use when a problem asks for trapezoidal, composite trapezoidal, midpoint, Simpson, composite Simpson, variable-step refinement, Romberg extrapolation, Gauss-Legendre, Gauss-Hermite, weighted Gaussian quadrature, Peano-kernel error bounds, adaptive quadrature, or numerical treatment of improper/infinite-interval integrals.
---

# 数值积分

数值积分题的核心不是“把节点代进公式”，而是先判断被积函数的结构、区间是否有限、需要的精度、公式的代数精确次数和误差来源。求积方法应按“光滑性 + 节点结构 + 精度要求 + 是否有奇异性”选择。

## 路由

- 单个区间、两个端点、低阶近似：读 [梯形公式](references/梯形公式.md)。
- 均匀网格多个小区间：读 [复合梯形公式](references/复合梯形公式.md)。
- 用 `h` 和 `h/2` 比较并估计误差：读 [变步长梯形法](references/变步长梯形法.md)。
- 区间中点函数值近似积分：读 [中矩形公式](references/中矩形公式.md)。
- 单个 Simpson `1/3` 公式：读 [Simpson公式](references/Simpson公式.md)。
- 偶数子区间、奇偶节点交替加权：读 [复合Simpson公式](references/复合Simpson公式.md)。
- 梯形结果逐级外推、构造表格：读 [Romberg积分](references/Romberg积分.md)。
- 节点为 Legendre 多项式根、有限区间高精度求积：读 [Gauss_Legendre求积](references/Gauss_Legendre求积.md)。
- 权函数 `e^{-x^2}`、正态期望或无穷区间高斯权：读 [Gauss_Hermite求积](references/Gauss_Hermite求积.md)。
- 一般权函数 `w(x)`、正交多项式、要求构造节点权重：读 [加权Gaussian求积](references/加权Gaussian求积.md)。
- 题目要求从泛函精确性推导误差界、Peano 核：读 [Peano核误差估计](references/Peano核误差估计.md)。
- 函数局部变化剧烈、奇异、区间很大或要求自动精度控制：读 [自适应求积](references/自适应求积.md)。

## 总体规划

1. 先检查积分区间和被积函数：有限且光滑时优先复合公式或 Gaussian；无穷区间/端点奇异时先变换或分区；有尖峰时优先自适应。
2. 看题目是否指定方法；若未指定，按光滑性和精度要求选方法。
3. 计算公式时先写网格 `h` 和节点，避免权重错位。
4. 误差估计要区分单区间误差、复合误差、外推误差和实际舍入误差。
5. 检查代数精确次数：n 点 Gaussian 通常精确到 `2n-1` 次多项式，Simpson 精确到三次多项式。
6. 数值结果必须做量级、单调性、上下界或已知精确值检查。
