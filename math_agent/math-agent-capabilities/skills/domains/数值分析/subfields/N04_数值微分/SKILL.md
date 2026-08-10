---
name: numerical-analysis-numerical-differentiation
description: Numerical analysis skill for numerical differentiation and finite-difference derivative approximation. Use when a problem asks for forward/backward/central difference quotients, three-point/four-point/five-point formulas, first or second derivative approximations, partial derivative finite differences, differentiating interpolation polynomials, Richardson extrapolation for derivatives, truncation-vs-roundoff tradeoff, optimal step size, or deriving high-order finite difference formulas by Taylor expansion.
---

# 数值微分

本 skill 处理用函数值近似导数的问题。数值微分的核心困难是：导数本身是极限，实际计算却只能用有限步长；步长太大有截断误差，步长太小又会因相消放大舍入误差。因此每道题都要同时看“差分公式的阶”和“有限精度下的可靠性”。

## 路由

- 题目给 `f(x+h)` 和 `f(x)`，要求一阶导数：读 [向前差商](references/向前差商.md)。
- 题目给 `f(x+h)` 和 `f(x-h)`，要求一阶导数并说明二阶精度：读 [中心差商](references/中心差商.md)。
- 题目说三点公式，或在左端点/右端点/中心点用三个节点求一阶导数：读 [三点公式](references/三点公式.md)。
- 题目要求四点高阶差分、端点高阶导数近似、非对称多点公式：读 [四点高阶差分](references/四点高阶差分.md)。
- 题目要求五点公式、四阶精度中心一阶导数或二阶导数高阶公式：读 [五点公式](references/五点公式.md)。
- 题目求 `f''(x)`，出现 `f(x+h)-2f(x)+f(x-h)`：读 [二阶导数中心差分](references/二阶导数中心差分.md)。
- 多元函数求偏导数、梯度或 Laplacian 的中心差分：读 [偏导数中心差分](references/偏导数中心差分.md)。
- 题目要求先构造插值多项式再求导，或给非均匀节点表格求导：读 [插值多项式求导](references/插值多项式求导.md)。
- 同一公式在 `h,h/2,h/4` 下计算并消去低阶误差：读 [Richardson外推](references/Richardson外推.md)。
- 题目问步长选择困难、截断误差和舍入误差平衡、`h_opt`：读 [最优步长选择](references/最优步长选择.md)。

## 总体策略

1. 先定位导数类型：一阶、二阶、偏导，还是插值多项式导数。
2. 看点的位置：内点优先中心公式；端点或边界只能用单边/非对称公式，除非有外部数据。
3. 看节点结构：等距节点用标准差分；非等距节点优先插值多项式求导或解 Taylor 矩条件。
4. 需要推公式时，不背系数；设线性组合 `Σ c_j f(x+a_j h)`，用 Taylor 展开让低阶项满足矩条件。
5. 需要高精度时，先确认基础公式误差展开，再用 Richardson 消去主误差项。
6. 任何数值微分答案都要警惕相消：小步长不是越小越好。
