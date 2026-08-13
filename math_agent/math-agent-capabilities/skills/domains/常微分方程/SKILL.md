---
name: ordinary-differential-equations
description: 常微分方程能力域。用于一阶常微分方程、高阶线性方程与降阶、Laplace 变换、线性微分方程组与矩阵指数、存在唯一性、比较定理、平衡点与稳定性、Lyapunov、周期轨道与极限环、分岔、非线性微分不等式与函数方程、边值问题与 Sturm-Liouville、Green 函数。基于 8.12 常微分方程 77 题实测校准。
---

# 常微分方程

处理 ordinary differential equations。先按题目核心目标进入 ODE01-ODE09 子领域，再读取对应 `references/` 中的具体方法文件。每张方法卡含七板块：适用信号 → 核心解题思想 → 标准流程 → 高难题启发（配例题）→ 易错点 → **报错纠错（实测记录+纠错方法）** → 输出检查。跨类通用方法见 `shared-methods/`。

## 子领域

- [ODE01_一阶常微分方程](subfields/ODE01_一阶常微分方程/SKILL.md)：一阶常微分方程，可分离变量、一阶线性积分因子、等斜线与方向场、级数换元、一阶线性系统求解。
- [ODE02_高阶线性方程与降阶](subfields/ODE02_高阶线性方程与降阶/SKILL.md)：高阶常系数线性方程、已知特解降阶法、特征方程与欧拉方程、三阶方程求通解。
- [ODE03_Laplace变换与常系数线性方程](subfields/ODE03_Laplace变换与常系数线性方程/SKILL.md)：Laplace 变换、初值问题、部分分式分解、逆变换、周期驱动与谐振、复数域的求解。
- [ODE04_线性微分方程组与矩阵理论](subfields/ODE04_线性微分方程组与矩阵理论/SKILL.md)：线性微分方程组、基本解矩阵、常数变易、矩阵指数、Floquet 定理、相流与 Liouville。
- [ODE05_存在唯一性与比较定理](subfields/ODE05_存在唯一性与比较定理/SKILL.md)：Picard-Lindelöf、Lipschitz、最大存在区间、比较定理、零点个数与符号、爆破解。
- [ODE06_平衡点与稳定性](subfields/ODE06_平衡点与稳定性/SKILL.md)：平衡点求法与分类、线性化、Lyapunov 函数、LaSalle、稳定流形定理。
- [ODE07_周期轨道极限环与分岔](subfields/ODE07_周期轨道极限环与分岔/SKILL.md)：Poincaré-Bendixson、Dulac、Lyapunov 函数证周期轨道、分岔分析、相平面、行波。
- [ODE08_非线性微分不等式与函数方程](subfields/ODE08_非线性微分不等式与函数方程/SKILL.md)：微分不等式、比较与能量法、函数方程、零点与导数的零点、振荡问题。
- [ODE09_边值问题与Sturm_Liouville](subfields/ODE09_边值问题与Sturm_Liouville/SKILL.md)：两点边值问题、Green 函数、Sturm-Liouville、特征值特征函数、自伴性、Euler-Lagrange 变分。

## 总路由

- 一阶方程求解（可分离/线性/等斜线/换元/一阶系统）：ODE01。
- 已知特解、高阶方程、降阶：ODE02。核心结构 `y^{(n)} + a_{n-1}y^{(n-1)} + ... + a_0 y = 0` 或给一个特解 `y1`。
- Laplace 变换、初值问题、部分分式：ODE03。核心信号：`y'' + ... = f(t)`, `y(0)=.., y'(0)=..`。
- 方程组、矩阵、常数变易、Floquet：ODE04。核心结构 `x'=Ax` 或 `x'=A(t)x+b(t)`。
- 存在唯一性、Lipschitz、比较、最大区间、零点：ODE05。
- 平衡点、稳定性、Lyapunov：ODE06。核心信号：求平衡点 + 判断稳定。
- 周期轨道、极限环、分岔、相平面：ODE07。核心信号：证明存在周期解、分岔值、相图。
- 微分不等式、函数方程、零点问题：ODE08。核心信号：证明 `f(x) ≥ g(x)`、所有满足 `f''f ≥ 2(f')²` 的函数、`f(x) > 0`。
- 边值、Green、Sturm-Liouville、变分：ODE09。

## 关键边界

- 一阶方程 vs 高阶：一阶线性用积分因子 ODE01；二阶以上常系数用特征方程/降阶 ODE02。
- Laplace 与待定系数：给了初值且含非齐次项 → ODE03 优先；只求通解 → 特征方程 ODE02。
- 线性系统求解析解 → ODE04；判断稳定性/画相图 → ODE06。
- 微分不等式（不是等式）→ ODE08，不要当等式求通解。
- Green 函数、边值、特征函数正交 → ODE09，不要按初值问题处理。
- 证明存在周期解 → ODE07，用 Poincaré-Bendixson / Dulac / Lyapunov。

## 报错纠错总览

实测 77 题暴露的高频错误（详见各方法卡"报错纠错"板块与 `shared-methods/`）：
- **部分分式/Laplace 系数错**（ODE03）：Y(s) 的分子、分解系数反复算错，需先代数验证再逆变换。
- **待定系数法符号错**（ODE02/03）：`(2B+2A)` 与 `(2B-2A)` 混用，系数方程组列错。
- **微分不等式当等式解**（ODE08）：`f''f ≥ 2(f')²` 应证明结论而非求"通解"。
- **三阶导数链式法则系数错**（ODE02）：`(e^{2x}f)'''` 展开系数反复错。
- **降阶法不回代/代换错误**（ODE02）：令 `y=e^x v` 后代入整理出错。
- **Lyapunov 函数求导符号**（ODE06）：`\dot V` 计算代数错。
- **极值判定反号**（ODE08）：二阶导符号判错。
