---
name: pde02-second-order-classification-normal-forms
description: 偏微分方程 PDE02 子领域。用于二阶线性 PDE 分类与标准形等题型；根据具体题目信号读取 references 中的方法文件。
---

# PDE02_二阶PDE分类与标准形

本子领域包含 7 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [主部系数与判别式分类](references/主部系数与判别式分类.md)
- [椭圆抛物双曲型判定](references/椭圆抛物双曲型判定.md)
- [变系数方程的分区域分类](references/变系数方程的分区域分类.md)
- [双曲型特征方程求解](references/双曲型特征方程求解.md)
- [构造特征坐标xi_eta](references/构造特征坐标xi_eta.md)
- [线性变量变换与主部对角化](references/线性变量变换与主部对角化.md)
- [连同低阶项一起化规范形](references/连同低阶项一起化规范形.md)

## 使用方式

先判断 PDE 类型、区域、初始/边界条件和题目目标，再只加载主方法和必要辅助方法。输出时必须检查初边值条件、相容性和唯一性边界。
