---
name: lr10-variable-selection-collinearity-pcr
description: 线性回归 LR10 子领域。用于变量选择、多重共线性与降维回归等题型；根据具体题目信号读取 references 中的方法文件。
---

# LR10_变量选择共线性与降维回归

本子领域包含 5 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [向前变量选择](references/向前变量选择.md)
- [向后变量剔除](references/向后变量剔除.md)
- [逐步回归](references/逐步回归.md)
- [多重共线性识别](references/多重共线性识别.md)
- [主成分回归PCR](references/主成分回归PCR.md)

## 使用方式

先判断题目是拟合、解释、预测、区间推断、变换建模、异方差修正、分类变量编码还是变量选择，再只加载主方法和必要辅助方法。
