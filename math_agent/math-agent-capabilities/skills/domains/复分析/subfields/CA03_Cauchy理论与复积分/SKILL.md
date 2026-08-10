---
name: ca03-cauchy-integration
description: 复分析 CA03 子领域。用于复线积分、ML估计、Cauchy积分定理、路径无关、同伦变形、Cauchy积分公式、高阶导数公式与Morera定理等题型；根据具体题目信号读取 references 中的方法文件。
---

# CA03_Cauchy理论与复积分

本子领域包含 8 个方法族。具体方法文件名不加 M01_ 等编号前缀。

## 方法文件

- [复线积分参数化](references/复线积分参数化.md)
- [ML积分估计](references/ML积分估计.md)
- [Cauchy积分定理](references/Cauchy积分定理.md)
- [单连通性与路径无关](references/单连通性与路径无关.md)
- [同伦变形与积分不变](references/同伦变形与积分不变.md)
- [Cauchy积分公式](references/Cauchy积分公式.md)
- [Cauchy高阶导数公式](references/Cauchy高阶导数公式.md)
- [Morera定理](references/Morera定理.md)

## 使用方式

先根据题目关键词、公式结构和目标选择一个主方法；若题目跨多个方法，只加载主方法和一个最相关的辅助方法。输出时保留关键合法性条件，例如全纯区域、路径位置、收敛圆环、分支选择、边界估计或唯一性条件。