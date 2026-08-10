---
name: pde09-mathematical-physics-advanced-pde
description: 偏微分方程 PDE09 子领域。用于数学物理方程与进阶 PDE 专题等题型；根据具体题目信号读取 references 中的方法文件。
---

# PDE09_数学物理与进阶专题

本子领域包含 7 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [平面波ansatz](references/平面波ansatz.md)
- [行波代入法](references/行波代入法.md)
- [色散关系omega(k)推导](references/色散关系omega(k)推导.md)
- [扩散方程色散分析](references/扩散方程色散分析.md)
- [Schrodinger_Klein_Gordon色散分析](references/Schrodinger_Klein_Gordon色散分析.md)
- [热核短时间渐近展开](references/热核短时间渐近展开.md)
- [特殊PDE结构恒等式与不变量分析](references/特殊PDE结构恒等式与不变量分析.md)

## 使用方式

先判断 PDE 类型、区域、初始/边界条件和题目目标，再只加载主方法和必要辅助方法。输出时必须检查初边值条件、相容性和唯一性边界。
