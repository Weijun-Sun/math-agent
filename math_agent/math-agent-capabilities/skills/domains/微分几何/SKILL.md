---
name: differential-geometry
description: 微分几何能力域。用于曲线与曲面几何、光滑流形、微分形式与 de Rham 理论、黎曼度量和曲率、测地线变分与比较几何、向量丛和示性类、李群与对称空间、复辛 Kähler 几何，以及极小曲面和几何流。
---

# 微分几何

先区分局部坐标计算、内蕴几何、外在嵌入、拓扑障碍与全局比较。坐标是工具，不是目标；优先寻找不变量、自然性、对称性和变分结构。

## 子领域

- [DG01 曲线微分几何](subfields/DG01_曲线微分几何/SKILL.md)：弧长、曲率、挠率、Frenet 标架、螺旋线、曲线基本定理和总曲率。
- [DG02 曲面微分几何](subfields/DG02_曲面微分几何/SKILL.md)：基本形式、形算子、主曲率、测地曲率、Gauss-Codazzi 与 Gauss-Bonnet。
- [DG03 光滑流形与微分拓扑](subfields/DG03_光滑流形与微分拓扑/SKILL.md)：切空间、光滑映射、流、秩定理、正则值、Sard、横截性、Frobenius 和 Morse 理论。
- [DG04 微分形式、积分与 de Rham](subfields/DG04_微分形式积分与de_Rham理论/SKILL.md)：楔积、外微分、定向、Stokes、Poincare 引理和上同调。
- [DG05 黎曼度量、联络与曲率](subfields/DG05_黎曼度量联络与曲率/SKILL.md)：Levi-Civita、Christoffel、平行移动、Riemann/Ricci/标量/Weyl 曲率和 Cartan 方程。
- [DG06 测地线变分与全局比较几何](subfields/DG06_测地线变分与全局比较几何/SKILL.md)：指数映射、Jacobi 场、Hopf-Rinow、Hadamard、Rauch、Bonnet-Myers 和体积比较。
- [DG07 向量丛、主丛与示性类](subfields/DG07_向量丛主丛与示性类/SKILL.md)：过渡函数、联络曲率、Chern-Weil、示性类、Spin 与指标型障碍。
- [DG08 李群、李代数与对称几何](subfields/DG08_李群李代数与对称几何/SKILL.md)：矩阵李群、指数映射、同态、齐性/对称空间与 Killing 场。
- [DG09 复几何、辛几何与 Kähler 几何](subfields/DG09_复几何辛几何与Kähler几何/SKILL.md)：复结构、型分解、Riemann 曲面、辛形式、Hamilton 流、约化和 Kähler 结构。
- [DG10 几何分析、极小曲面与几何流](subfields/DG10_几何分析极小曲面与几何流/SKILL.md)：变分、Jacobi 算子、调和映射、Bochner、Ricci/平均曲率流、热核和规范场。

## 总体协议

1. 先声明对象、维数、正则性、定向、度量与符号约定。
2. 判断结论是局部还是整体、内蕴还是外在、坐标依赖还是不变量。
3. 计算链按“度量 → 联络 → 曲率”，嵌入链按“第一基本形式 → 第二基本形式 → 形算子”。
4. 存在唯一性优先转化为可积系统、变分泛函或拓扑障碍。
5. 用对称性、正规坐标、活动标架和自然性减少指标计算。
6. 最后检查坐标变换、法向反转、曲率符号、完备性和边界项是否改变结论。
