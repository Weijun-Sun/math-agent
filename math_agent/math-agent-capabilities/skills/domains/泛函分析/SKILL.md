---
name: functional-analysis
description: 泛函分析能力域。用于赋范空间、Banach空间、Hilbert空间、有界线性算子、算子范数、Hahn-Banach、Banach空间基本定理、对偶空间、弱拓扑、弱*拓扑、自反性、紧算子、Fredholm理论、算子谱理论、自伴正规算子、压缩映射、不动点理论、Lp/Sobolev/Fourier函数空间专题。
---

# 泛函分析

使用本域处理 functional analysis 题目。先按主要求解机制进入 FA01-FA10 子领域，再读取对应 `references/` 中的方法文件。

## 子领域

- [FA01_赋范空间Banach空间与基本结构](subfields/FA01_赋范空间Banach空间与基本结构/SKILL.md)：赋范空间、Banach 空间与基本结构。
- [FA02_Hilbert空间正交性与表示](subfields/FA02_Hilbert空间正交性与表示/SKILL.md)：Hilbert 空间、正交性与表示理论。
- [FA03_有界线性算子与算子范数](subfields/FA03_有界线性算子与算子范数/SKILL.md)：有界线性算子、线性泛函与算子范数。
- [FA04_Hahn_Banach与分离延拓](subfields/FA04_Hahn_Banach与分离延拓/SKILL.md)：Hahn-Banach 定理与分离延拓理论。
- [FA05_Banach基本定理与算子连续性](subfields/FA05_Banach基本定理与算子连续性/SKILL.md)：Banach 空间基本定理与算子连续性原理。
- [FA06_对偶空间弱拓扑与自反性](subfields/FA06_对偶空间弱拓扑与自反性/SKILL.md)：对偶空间、弱拓扑、弱*拓扑与自反性。
- [FA07_紧性紧算子与Fredholm](subfields/FA07_紧性紧算子与Fredholm/SKILL.md)：紧性、紧算子与 Fredholm 理论。
- [FA08_算子谱理论](subfields/FA08_算子谱理论/SKILL.md)：算子谱理论、自伴算子与正规算子。
- [FA09_压缩映射与不动点](subfields/FA09_压缩映射与不动点/SKILL.md)：压缩映射与不动点理论。
- [FA10_经典函数空间与进阶专题](subfields/FA10_经典函数空间与进阶专题/SKILL.md)：经典函数空间与进阶函数空间专题。

## 总路由

- 空间本身的完备、可分、稠密、商空间、完备化：FA01。
- Hilbert 正交、投影、最佳逼近、Riesz 表示、正交基、RKHS：FA02。
- 有界线性算子、线性泛函、算子范数、伴随范数：FA03。
- Hahn-Banach 延拓、保范延拓、分离泛函、距离泛函：FA04。
- 一致有界、开映射、有界逆、闭图像、Baire 类定理：FA05。
- 对偶表示、弱收敛、弱*收敛、Banach-Alaoglu、自反性：FA06。
- 相对紧、Arzela-Ascoli、紧算子、Fredholm 择一：FA07。
- 谱、预解集、点/连续/剩余谱、自伴/正规/紧算子谱：FA08。
- 压缩映射、Picard 迭代、Banach 不动点：FA09。
- Lp、Sobolev、Fourier 等经典函数空间专题：FA10。

## 关键边界

- 看到 Banach 不一定进 FA01；若主目标是开映射、一致有界、闭图像，进 FA05。
- 证明 T 紧：FA07；已知 T 紧并研究 σ(T)：FA08。
- 最佳逼近/最短距离在 Hilbert 闭子空间中走 FA02；一般 Banach 空间分离泛函走 FA04。
- Sobolev embedding 与 Fourier transform 可 cross-domain 到 PDE 或调和分析。
