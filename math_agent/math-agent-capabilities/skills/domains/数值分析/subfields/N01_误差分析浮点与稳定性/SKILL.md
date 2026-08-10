---
name: numerical-analysis-error-stability
description: Numerical analysis skill for error analysis, floating-point arithmetic, conditioning, forward/backward error, truncation error, error propagation, cancellation, and numerical stability. Use when a problem asks about absolute/relative error, significant digits, machine epsilon, IEEE754 floating-point representation, rounding, floating-point operation models, truncation order, condition number, residual versus solution error, stable reformulation, pivoting, or stability of numerical recurrences/algorithms.
---

# 误差分析、浮点与稳定性

这是数值分析中所有算法题的“地基层”。遇到题目不是单纯要求算一个近似值，而是要求解释近似值为什么可信、误差从哪里来、算法是否稳定、输入扰动如何放大时，优先使用本 skill。

## 使用方式

先判断题目的主问题，然后只读取对应 reference：

- 近似数、测量值、有效数字、绝对/相对误差：读 [绝对误差相对误差与有效数字](references/绝对误差相对误差与有效数字.md)。
- 机器精度、unit roundoff、`fl(1+u)`、单/双精度舍入单位：读 [机器精度与单位舍入误差](references/机器精度与单位舍入误差.md)。
- IEEE754 位结构、阶码、尾数、ulp、规格化/非规格化数：读 [IEEE754浮点数模型](references/IEEE754浮点数模型.md)。
- 浮点四则运算、累加误差、求和顺序、舍入模型：读 [舍入误差分析](references/舍入误差分析.md)。
- 差分、插值、积分、ODE 方法的阶数和 Taylor 余项：读 [截断误差分析](references/截断误差分析.md)。
- 多个输入误差传到函数值、Jacobian 线性化、测量误差放大：读 [误差传播分析](references/误差传播分析.md)。
- 条件数、病态问题、残差和解误差关系、输入敏感性：读 [条件数分析](references/条件数分析.md)。
- 已算近似解与真实解相比的误差界、残差推出解误差：读 [前向误差分析](references/前向误差分析.md)。
- 把计算结果解释为扰动输入的精确解、算法向后稳定性、LU 后向误差：读 [向后误差分析](references/向后误差分析.md)。
- 消去误差、灾难性相消、稳定改写、递推稳定、选主元：读 [数值稳定性与消去误差](references/数值稳定性与消去误差.md)。

## 总体解题入口

处理高难误差题时按这个顺序建立思路：

1. 分清误差来源：数据误差、舍入误差、截断误差、模型误差、迭代终止误差。
2. 分清评价对象：前向误差看“答案错多少”，向后误差看“输入需改多少才能让答案精确”，条件数看“问题本身会放大多少”。
3. 使用基本分解：
   `forward error ≈ condition number × backward/input error + algorithmic instability`
4. 如果题目出现两个算法或两个公式，不急着代数化简，先寻找：
   小量相减、巨大数抵消、递推误差放大、矩阵小主元、求和顺序、步长过小导致舍入占优。
5. 最后做量纲检查：绝对误差有单位，相对误差无单位；舍入误差通常是机器精度量级；截断误差随步长减小而下降；病态问题的小残差不保证小解误差。
