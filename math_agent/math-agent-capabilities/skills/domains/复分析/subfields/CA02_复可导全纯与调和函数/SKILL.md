---
name: ca02-holomorphic-harmonic
description: 复分析 CA02 子领域。用于复导数、Cauchy-Riemann方程、dbar判定、全纯性、调和函数、调和共轭、Poisson积分与Dirichlet边值问题等题型；根据具体题目信号读取 references 中的方法文件。
---

# CA02_复可导全纯与调和函数

本子领域包含 8 个方法族。具体方法文件名不加 M01_ 等编号前缀。

## 方法文件

- [复导数定义法](references/复导数定义法.md)
- [Cauchy_Riemann直角坐标形式](references/Cauchy_Riemann直角坐标形式.md)
- [Cauchy_Riemann极坐标形式](references/Cauchy_Riemann极坐标形式.md)
- [dbar偏导判定](references/dbar偏导判定.md)
- [全纯性判定](references/全纯性判定.md)
- [调和函数判定](references/调和函数判定.md)
- [调和共轭构造](references/调和共轭构造.md)
- [Poisson积分与Dirichlet边值问题](references/Poisson积分与Dirichlet边值问题.md)

## 使用方式

先根据题目关键词、公式结构和目标选择一个主方法；若题目跨多个方法，只加载主方法和一个最相关的辅助方法。输出时保留关键合法性条件，例如全纯区域、路径位置、收敛圆环、分支选择、边界估计或唯一性条件。