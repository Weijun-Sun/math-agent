---
name: ca09-entire-meromorphic-families
description: 复分析 CA09 子领域。用于整函数增长、增长条件推出多项式、Weierstrass乘积、Mittag-Leffler构造、Blaschke乘积、正规族、紧收敛、Runge型逼近等题型；根据具体题目信号读取 references 中的方法文件。
---

# CA09_整函数亚纯函数与函数族

本子领域包含 8 个方法族。具体方法文件名不加 M01_ 等编号前缀。

## 方法文件

- [整函数增长_Cauchy估计](references/整函数增长_Cauchy估计.md)
- [增长条件推出多项式](references/增长条件推出多项式.md)
- [Weierstrass乘积构造](references/Weierstrass乘积构造.md)
- [Mittag_Leffler主部构造](references/Mittag_Leffler主部构造.md)
- [Blaschke乘积](references/Blaschke乘积.md)
- [正规族与Montel思想](references/正规族与Montel思想.md)
- [紧收敛与导数一致收敛](references/紧收敛与导数一致收敛.md)
- [Runge型有理逼近](references/Runge型有理逼近.md)

## 使用方式

先根据题目关键词、公式结构和目标选择一个主方法；若题目跨多个方法，只加载主方法和一个最相关的辅助方法。输出时保留关键合法性条件，例如全纯区域、路径位置、收敛圆环、分支选择、边界估计或唯一性条件。