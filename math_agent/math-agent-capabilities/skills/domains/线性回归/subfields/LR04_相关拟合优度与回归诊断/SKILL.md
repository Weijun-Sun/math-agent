---
name: lr04-correlation-fit-diagnosis
description: 线性回归 LR04 子领域。用于相关性、拟合优度与回归诊断等题型；根据具体题目信号读取 references 中的方法文件。
---

# LR04_相关拟合优度与回归诊断

本子领域包含 5 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [Pearson样本相关系数r](references/Pearson样本相关系数r.md)
- [残差平方和SSE_RSS](references/残差平方和SSE_RSS.md)
- [决定系数R2](references/决定系数R2.md)
- [残差分析与拟合偏差识别](references/残差分析与拟合偏差识别.md)
- [离群点对OLS回归的影响分析](references/离群点对OLS回归的影响分析.md)

## 使用方式

先判断题目是拟合、解释、预测、区间推断、变换建模、异方差修正、分类变量编码还是变量选择，再只加载主方法和必要辅助方法。
