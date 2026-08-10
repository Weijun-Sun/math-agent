---
name: lr07-transform-linearization-model-selection
description: 线性回归 LR07 子领域。用于变量变换、可线性化非线性回归与模型形式选择等题型；根据具体题目信号读取 references 中的方法文件。
---

# LR07_变量变换可线性化非线性回归与模型形式选择

本子领域包含 8 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [散点图判断模型基本形态](references/散点图判断模型基本形态.md)
- [x取对数_Log_x变换](references/x取对数_Log_x变换.md)
- [y取对数_指数模型线性化](references/y取对数_指数模型线性化.md)
- [x_y同时取对数_幂函数模型线性化](references/x_y同时取对数_幂函数模型线性化.md)
- [倒数变换1除以x](references/倒数变换1除以x.md)
- [变换空间中进行OLS估计](references/变换空间中进行OLS估计.md)
- [相关系数与R2比较候选模型](references/相关系数与R2比较候选模型.md)
- [反变换恢复原模型并用于预测优化](references/反变换恢复原模型并用于预测优化.md)

## 使用方式

先判断题目是拟合、解释、预测、区间推断、变换建模、异方差修正、分类变量编码还是变量选择，再只加载主方法和必要辅助方法。
