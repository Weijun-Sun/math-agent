---
name: lr03-ols-properties-residual-geometry
description: 线性回归 LR03 子领域。用于OLS 估计量性质与残差几何等题型；根据具体题目信号读取 references 中的方法文件。
---

# LR03_OLS估计量性质与残差几何

本子领域包含 7 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [OLS估计量公式推导](references/OLS估计量公式推导.md)
- [beta_hat无偏性证明](references/beta_hat无偏性证明.md)
- [误差方差与估计量性质分析](references/误差方差与估计量性质分析.md)
- [sigma平方_hat等于SSE除以n减p的无偏性](references/sigma平方_hat等于SSE除以n减p的无偏性.md)
- [回归线经过样本中心点](references/回归线经过样本中心点.md)
- [残差和为零与X转置e等于0正交性](references/残差和为零与X转置e等于0正交性.md)
- [斜率与相关系数关系](references/斜率与相关系数关系.md)

## 使用方式

先判断题目是拟合、解释、预测、区间推断、变换建模、异方差修正、分类变量编码还是变量选择，再只加载主方法和必要辅助方法。
