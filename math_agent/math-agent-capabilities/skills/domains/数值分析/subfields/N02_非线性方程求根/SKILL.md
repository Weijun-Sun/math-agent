---
name: numerical-analysis-nonlinear-root-finding
description: Numerical analysis skill for solving nonlinear equations and analyzing iterative root-finding methods. Use when a problem asks about bisection, Newton iteration, damped Newton/Newton downhill, secant or chord method, fixed-point iteration, convergence criteria, convergence order, error bounds, stopping rules, Aitken acceleration, complex Newton basins, or Lobachevsky-Gräffe root-squaring for polynomial roots.
---

# 非线性方程求根

本 skill 处理一元非线性方程 `f(x)=0`、等价不动点方程 `x=φ(x)`、多项式根估计，以及求根迭代的收敛性与误差分析。使用时不要把它当“套公式计算器”：先判断题目是在要可靠包根、快速局部收敛、全局化保护、理论收敛阶，还是多项式根模估计。

## 路由

- 题目给区间 `[a,b]` 且有异号条件、要求保证误差或迭代次数：读 [二分法](references/二分法.md)。
- 题目给 `f(x)=0` 和初值，出现导数、切线、平方根迭代或二阶收敛：读 [Newton法](references/Newton法.md)。
- Newton 步跑出区间、残差变大、要求“下山”“阻尼”“全局收敛”：读 [Newton下山法](references/Newton下山法.md)。
- 题目给两个初值，或要求不用导数、证明黄金分割收敛阶：读 [割线法与弦截法](references/割线法与弦截法.md)。
- 题目写成 `x_{k+1}=φ(x_k)`，要求判断收敛/发散、比较多个迭代函数、压缩映射：读 [不动点迭代](references/不动点迭代.md)。
- 题目问收敛阶、误差递推、终止条件、Aitken 加速、残差和误差关系：读 [收敛阶误差界与停止准则](references/收敛阶误差界与停止准则.md)。
- 题目是多项式根的模估计、根平方化、Gräffe/Lobachevsky 方法：读 [Lobachevsky_Gräffe根平方化](references/Lobachevsky_Gräffe根平方化.md)。

## 总体策略

1. 先判断“根是否被可靠包住”。若只知道连续函数在区间端点异号，二分法是基线方案。
2. 再判断是否能用导数和局部信息。若有好初值且根为单根，Newton 通常最快；但它需要防止远离根时跳飞。
3. 若导数昂贵或不可用，用割线法；若希望保留区间保护，用弦截/假位类方法。
4. 若题目给了迭代函数 `φ`，不要直接迭代，先检查 `φ(α)=α`、`|φ'(α)|` 或区间压缩条件。
5. 分析收敛速度时不要只看数值变小；应写误差递推 `e_{k+1}=C e_k^p+o(e_k^p)`。
6. 停止准则要配合方法和问题条件：区间法看半区间长；Newton/割线常看步长、残差，并用导数下界把残差转成误差。
