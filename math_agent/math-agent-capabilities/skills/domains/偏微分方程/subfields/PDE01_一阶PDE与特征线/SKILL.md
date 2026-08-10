---
name: pde01-first-order-characteristics
description: 偏微分方程 PDE01 子领域。用于一阶偏微分方程与特征线等题型；根据具体题目信号读取 references 中的方法文件。
---

# PDE01_一阶PDE与特征线

本子领域包含 9 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [建立特征常微分方程组](references/建立特征常微分方程组.md)
- [求特征曲线与第一积分](references/求特征曲线与第一积分.md)
- [沿特征线传播初始数据](references/沿特征线传播初始数据.md)
- [初始曲线参数化](references/初始曲线参数化.md)
- [非特征初始曲线与适定性判定](references/非特征初始曲线与适定性判定.md)
- [一阶线性PDE沿特征线积分](references/一阶线性PDE沿特征线积分.md)
- [拟线性PDE特征线法](references/拟线性PDE特征线法.md)
- [Burgers方程与激波形成时间](references/Burgers方程与激波形成时间.md)
- [守恒律与连续性方程的通量关系](references/守恒律与连续性方程的通量关系.md)

## 使用方式

先判断 PDE 类型、区域、初始/边界条件和题目目标，再只加载主方法和必要辅助方法。输出时必须检查初边值条件、相容性和唯一性边界。
