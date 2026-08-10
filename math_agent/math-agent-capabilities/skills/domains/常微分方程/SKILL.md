---
name: ordinary-differential-equations
description: 常微分方程能力域。用于一阶常微分方程、高阶线性方程、线性微分方程组、矩阵指数、存在唯一性、最大存在区间、定性理论、稳定性、周期动力系统、边值问题、Sturm-Liouville 理论、变系数与级数解法、特殊方程及 ODE 应用建模。
---

# 常微分方程

使用本域处理 ordinary differential equations。先按题目核心目标进入 ODE01-ODE08 子领域，再读取对应 `references/` 中的具体方法文件。

## 子领域

- [ODE01_一阶常微分方程](subfields/ODE01_一阶常微分方程/SKILL.md)：一阶常微分方程，可分离变量、一阶线性积分因子、齐次型、恰当方程、积分因子、Bernoulli 与 Riccati 降阶。
- [ODE02_高阶常微分方程与线性理论](subfields/ODE02_高阶常微分方程与线性理论/SKILL.md)：高阶常微分方程与线性理论，常系数齐次与非齐次、特征方程、待定系数、Laplace 变换、Heaviside、Dirac 冲激与降阶代换。
- [ODE03_线性微分方程组](subfields/ODE03_线性微分方程组/SKILL.md)：线性微分方程组与矩阵方法，特征值特征向量、矩阵指数、Jordan 标准形、复特征值实解、基本解矩阵与常数变易。
- [ODE04_存在唯一性与解的区间](subfields/ODE04_存在唯一性与解的区间/SKILL.md)：解的存在唯一性与最大存在区间，Picard-Lindelof、Lipschitz 判定、非唯一解构造、爆破分析与 Gronwall 不等式。
- [ODE05_定性理论稳定性与周期系统](subfields/ODE05_定性理论稳定性与周期系统/SKILL.md)：定性理论、稳定性与周期动力系统，平衡点、相线、相平面、线性化、特征值稳定性、Lyapunov、极限环、分岔、周期解、Floquet 与 Hill 方程。
- [ODE06_边值问题与Sturm_Liouville](subfields/ODE06_边值问题与Sturm_Liouville/SKILL.md)：边值问题与 Sturm-Liouville 理论，两点边值问题、特征值条件、自伴算子、特征函数正交性、Green 函数和可解性判定。
- [ODE07_变系数级数与特殊方程](subfields/ODE07_变系数级数与特殊方程/SKILL.md)：变系数、级数与特殊方程，Euler-Cauchy 方程、幂级数解法、递推关系、Legendre 方程与特殊变系数方程特解构造。
- [ODE08_应用建模](subfields/ODE08_应用建模/SKILL.md)：常微分方程应用建模，增长衰减、大气密度、阻力运动、振动、电路、火箭方程、中心力轨道、种群资源耦合与运动学模型。

## 总路由

- 一阶可解型：ODE01。一看到可分离、一阶线性、齐次型、恰当、Bernoulli、Riccati，先走这里。
- 高阶线性方程与 Laplace：ODE02。核心结构是 `P(D)y=f(x)`。
- 线性系统与矩阵指数：ODE03。核心结构是 `x'=Ax` 或 `x'=A(t)x+b(t)`。
- 存在唯一性、Lipschitz、最大存在区间、爆破：ODE04。
- 平衡点、相线、相平面、稳定性、Lyapunov、分岔、周期系统：ODE05。
- 两点边值、特征值问题、Sturm-Liouville、Green 函数：ODE06。
- 变系数、Euler-Cauchy、幂级数、Legendre：ODE07。
- 物理、生物、工程应用建模：ODE08。

## 关键边界

- `x'=Ax` 求解析解：优先 ODE03；判断稳定性或画相图：优先 ODE05。
- `y(a), y(b)` 型条件：优先 ODE06，而不是按初值问题处理。
- Laplace、矩阵指数、Green 函数、Floquet 是方法，不上升为子领域。
- 应用题先建模再求解；模型错误时后面的解法全会跑偏。
