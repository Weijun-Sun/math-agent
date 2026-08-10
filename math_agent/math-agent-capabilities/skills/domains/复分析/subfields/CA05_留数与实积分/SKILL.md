---
name: ca05-residue-real-integrals
description: 复分析 CA05 子领域。用于留数计算、留数定理、半圆围道、单位圆代换、三角积分、钥匙孔围道、扇形围道、Jordan型估计与实积分复方法等题型；根据具体题目信号读取 references 中的方法文件。
---

# CA05_留数与实积分

本子领域包含 10 个方法族。具体方法文件名不加 M01_ 等编号前缀。

## 方法文件

- [Laurent系数法求留数](references/Laurent系数法求留数.md)
- [简单极点留数公式](references/简单极点留数公式.md)
- [高阶极点导数公式](references/高阶极点导数公式.md)
- [留数定理](references/留数定理.md)
- [半圆围道有理函数实积分](references/半圆围道有理函数实积分.md)
- [单位圆代换z等于e的iθ次方](references/单位圆代换z等于e的iθ次方.md)
- [三角函数积分](references/三角函数积分.md)
- [钥匙孔围道Log与幂函数积分](references/钥匙孔围道Log与幂函数积分.md)
- [扇形围道Fresnel型积分](references/扇形围道Fresnel型积分.md)
- [指数因子与Jordan型围道估计](references/指数因子与Jordan型围道估计.md)

## 使用方式

先根据题目关键词、公式结构和目标选择一个主方法；若题目跨多个方法，只加载主方法和一个最相关的辅助方法。输出时保留关键合法性条件，例如全纯区域、路径位置、收敛圆环、分支选择、边界估计或唯一性条件。