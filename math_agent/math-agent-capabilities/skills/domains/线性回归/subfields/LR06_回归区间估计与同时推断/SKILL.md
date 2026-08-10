---
name: lr06-regression-intervals-simultaneous
description: 线性回归 LR06 子领域。用于回归区间估计与同时推断等题型；根据具体题目信号读取 references 中的方法文件。
---

# LR06_回归区间估计与同时推断

本子领域包含 6 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [均值响应E_Y_given_x0置信区间](references/均值响应E_Y_given_x0置信区间.md)
- [单个新观测Y0预测区间](references/单个新观测Y0预测区间.md)
- [均值置信区间与预测区间区分](references/均值置信区间与预测区间区分.md)
- [逆回归x0的区间估计](references/逆回归x0的区间估计.md)
- [Bonferroni联合置信区间](references/Bonferroni联合置信区间.md)
- [Working_Hotelling同时置信带](references/Working_Hotelling同时置信带.md)

## 使用方式

先判断题目是拟合、解释、预测、区间推断、变换建模、异方差修正、分类变量编码还是变量选择，再只加载主方法和必要辅助方法。
