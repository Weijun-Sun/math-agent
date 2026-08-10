---
name: ca01-complex-plane-geometry
description: 复分析 CA01 子领域。用于复数运算、模与辐角、Euler公式、单位根、复数方程、复平面几何与不等式等题型；根据具体题目信号读取 references 中的方法文件。
---

# CA01_复数运算与复平面几何

本子领域包含 6 个方法族。具体方法文件名不加 M01_ 等编号前缀。

## 方法文件

- [代数形式a+bi运算](references/代数形式a+bi运算.md)
- [模与辐角](references/模与辐角.md)
- [极形式与Euler公式](references/极形式与Euler公式.md)
- [n次单位根与De_Moivre公式](references/n次单位根与De_Moivre公式.md)
- [复数方程求解](references/复数方程求解.md)
- [复平面距离角度与几何不等式](references/复平面距离角度与几何不等式.md)

## 使用方式

先根据题目关键词、公式结构和目标选择一个主方法；若题目跨多个方法，只加载主方法和一个最相关的辅助方法。输出时保留关键合法性条件，例如全纯区域、路径位置、收敛圆环、分支选择、边界估计或唯一性条件。