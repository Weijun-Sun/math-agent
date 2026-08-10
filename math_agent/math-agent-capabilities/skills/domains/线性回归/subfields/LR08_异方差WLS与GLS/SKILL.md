---
name: lr08-heteroscedastic-wls-gls
description: 线性回归 LR08 子领域。用于异方差、加权最小二乘与广义最小二乘等题型；根据具体题目信号读取 references 中的方法文件。
---

# LR08_异方差WLS与GLS

本子领域包含 6 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [异方差结构识别](references/异方差结构识别.md)
- [权重wi按逆方差构造](references/权重wi按逆方差构造.md)
- [WLS加权残差平方和最小化](references/WLS加权残差平方和最小化.md)
- [beta_WLS等于X转置WX逆X转置Wy](references/beta_WLS等于X转置WX逆X转置Wy.md)
- [加权残差正交性](references/加权残差正交性.md)
- [GLS协方差矩阵修正](references/GLS协方差矩阵修正.md)

## 使用方式

先判断题目是拟合、解释、预测、区间推断、变换建模、异方差修正、分类变量编码还是变量选择，再只加载主方法和必要辅助方法。
