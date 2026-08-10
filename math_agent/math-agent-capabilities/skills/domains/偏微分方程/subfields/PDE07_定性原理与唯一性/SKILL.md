---
name: pde07-maximum-comparison-energy-methods
description: 偏微分方程 PDE07 子领域。用于最大值原理、比较原理与能量方法等题型；根据具体题目信号读取 references 中的方法文件。
---

# PDE07_定性原理与唯一性

本子领域包含 8 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [椭圆型弱最大值原理](references/椭圆型弱最大值原理.md)
- [椭圆型强最大值原理](references/椭圆型强最大值原理.md)
- [抛物型最大值原理](references/抛物型最大值原理.md)
- [比较原理](references/比较原理.md)
- [差函数法证明唯一性](references/差函数法证明唯一性.md)
- [扰动_辅助函数构造](references/扰动_辅助函数构造.md)
- [波动方程能量恒等式](references/波动方程能量恒等式.md)
- [能量法证明唯一性](references/能量法证明唯一性.md)

## 使用方式

先判断 PDE 类型、区域、初始/边界条件和题目目标，再只加载主方法和必要辅助方法。输出时必须检查初边值条件、相容性和唯一性边界。
