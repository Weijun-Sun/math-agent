---
name: partial-differential-equations
description: 偏微分方程能力域。用于一阶 PDE 与特征线、二阶线性 PDE 分类与标准形、波动方程、热方程、Laplace-Poisson 边值问题、基本解、Green 函数、Fourier/Laplace 积分变换、最大值原理、比较原理、能量方法、弱解、变分法、Sobolev、谱问题和数学物理 PDE。
---

# 偏微分方程

使用本域处理 PDE 题目。先按主要求解机制进入 PDE01-PDE09 子领域，再读取对应 `references/` 中的方法文件。

## 子领域

- [PDE01_一阶PDE与特征线](subfields/PDE01_一阶PDE与特征线/SKILL.md)：一阶偏微分方程与特征线。
- [PDE02_二阶PDE分类与标准形](subfields/PDE02_二阶PDE分类与标准形/SKILL.md)：二阶线性 PDE 分类与标准形。
- [PDE03_双曲型与波动方程](subfields/PDE03_双曲型与波动方程/SKILL.md)：双曲型方程与波动方程。
- [PDE04_抛物型与热方程](subfields/PDE04_抛物型与热方程/SKILL.md)：抛物型方程与热方程。
- [PDE05_椭圆方程与边值问题](subfields/PDE05_椭圆方程与边值问题/SKILL.md)：椭圆型方程与 Laplace-Poisson 边值问题。
- [PDE06_基本解Green函数与积分变换](subfields/PDE06_基本解Green函数与积分变换/SKILL.md)：基本解、Green 函数与积分变换。
- [PDE07_定性原理与唯一性](subfields/PDE07_定性原理与唯一性/SKILL.md)：最大值原理、比较原理与能量方法。
- [PDE08_弱解变分与谱理论](subfields/PDE08_弱解变分与谱理论/SKILL.md)：弱解、变分法、Sobolev 与谱问题。
- [PDE09_数学物理与进阶专题](subfields/PDE09_数学物理与进阶专题/SKILL.md)：数学物理方程与进阶 PDE 专题。

## 总路由

- 一阶 PDE、特征线、守恒律、Burgers：PDE01。
- 二阶线性 PDE 分类、特征坐标、标准形：PDE02。
- 波动方程、双曲型传播、半直线延拓：PDE03。
- 热方程、抛物型问题、分离变量、Duhamel：PDE04。
- Laplace/Poisson、Dirichlet/Neumann 边值问题：PDE05。
- 整空间基本解、Green 函数、Fourier transform：PDE06。
- 最大值原理、比较原理、唯一性、能量法：PDE07。
- 弱解、变分、Sobolev、Lax-Milgram、谱问题：PDE08。
- 平面波、色散关系、Schrodinger/Klein-Gordon、热核渐近：PDE09。

## 关键边界

- 一阶 PDE 的特征线是求解路径；二阶双曲 PDE 的特征线主要用于化标准形。
- 有界区间 + 边界条件 + Fourier series：PDE03/PDE04/PDE05；整空间 + Fourier transform/kernel：PDE06。
- 证明唯一性/界/比较：PDE07，不要机械分离变量。
- 求弱形式或弱解存在唯一：PDE08，不要强行求经典显式解。
