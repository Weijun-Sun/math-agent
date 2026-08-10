---
name: dg10-geometric-analysis-minimal-surfaces-flows
description: 极小曲面与面积变分、第二变分稳定性、调和映射、Bochner/Hodge 与 Laplace--Beltrami、热核谱几何、平均曲率流、Ricci 流及 Perelman 熵、Willmore 泛函、Weierstrass 表示、Yang--Mills 几何 PDE 能力卡。用于处理几何分析中的变分、椭圆估计、能量单调性和奇点分析高难题。
---

# DG10 几何分析、极小曲面与几何流

## 统一路线

先识别方程来源：面积/Dirichlet/Willmore/Yang--Mills 是变分问题，给椭圆 Euler--Lagrange；平均曲率流/Ricci 流是几何抛物方程，关键是最大原理、能量或熵单调性和尺度分析。任何“光滑解存在/唯一/奇点”结论都要写维数、边界、初值和正则性。

## 路由

- 面积与极小：`面积泛函第一变分与Euler_Lagrange.md`、`极小曲面_H=0判定.md`、`第二变分_Jacobi算子与稳定性.md`、`Weierstrass表示.md`。
- 调和映射：`调和映射与Dirichlet能量.md`。
- Bochner/谱：`Bochner_Hodge与Laplace_Beltrami方法.md`、`热核与谱几何.md`。
- 流：`平均曲率流.md`、`Ricci流.md`、`Perelman熵与Ricci流奇点.md`。
- 高阶变分/规范场：`Willmore变分.md`、`Yang_Mills_规范场与几何PDE.md`。

## 统一解题协议

1. 固定符号：平均曲率取迹还是平均、Laplace 取正还是负、曲率张量方向、法向取向。
2. 先算一阶变分给 PDE，再算二阶变分或单调量；不要仅凭“驻点”称为稳定/最小。
3. 对椭圆方程寻找最大原理、Bochner 恒等式、能量估计和 bootstrap 正则性；对流方程寻找尺度不变量、熵和 blow-up 模型。
4. 输出局部坐标计算与几何不变量两条互相校验的路线。

## 失败保护

- 平均曲率流的球面 ODE 只说明对称解，不证明一般解奇点结构。
- Ricci 流短时存在不等于长期光滑；需控制曲率或做手术/归一化。
- 调和/极小图方程的弱解正则性依赖维数和能量界；不能无条件声称光滑。
- 热核系数的符号随 Laplace 约定改变，先作欧氏模型检查。

## 方法卡执行协议

加载 reference 后严格按“识别信号 → 选择路线 → 推导/计算骨架 → 检查与失败条件 → 高难题启发”规划。先区分椭圆变分、抛物几何流、谱方法和规范退化；在检查阶段确认维数、符号、边界、规范和尺度，不能把对称模型的计算推广为一般定理。
