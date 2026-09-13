# 黎曼度量联络与曲率调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`DG_微分几何`
- **二级子域名称**：`黎曼度量联络与曲率`
- **教材对应单元**：`黎曼度量与联络`
- **核心关键词**：黎曼度量, Levi-Civita联络, Christoffel符号, 协变导数, Riemann曲率张量, 截面曲率, Ricci曲率, 标量曲率, Einstein流形

## 二、基础通法清单 (Base Methods)
- **黎曼度量与Christoffel符号计算**
- **Levi-Civita联络(无挠+度量兼容)**
- **Riemann曲率张量与对称性**
- **截面曲率计算**
- **Ricci曲率、标量曲率与Einstein流形判定**

## 三、常见解题误区与避坑指南 (Pitfalls)
- Christoffel 符号 $\Gamma^k_{ij}$ 不是张量，不能在坐标变换下按张量分量变换；
- 协变导数与偏导数之差正是 Christoffel 项，把 $\nabla$ 当普通偏导会丢掉曲率中的非线性项；
- Riemann 曲率的指标约定（上下标与反对称符号）因书而异，计算前必须统一 $R^l_{ijk}$ 定义；
- 截面曲率 $K$ 的分母是 $|u|^2|v|^2-\langle u,v\rangle^2$，非正交向量时不能简化成 $R(u,v,u,v)/(|u||v|)^2$。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Riemann度量与Levi-Civita联络.md`](references/Riemann度量与Levi-Civita联络.md) | 度量与 Christoffel 符号、Levi-Civita 联络 | Christoffel 符号、Levi-Civita 联络、无挠、度量兼容、协变导数 |
| [`Riemann曲率张量与截面曲率.md`](references/Riemann曲率张量与截面曲率.md) | Riemann 曲率张量与截面曲率 | Riemann 曲率张量、截面曲率、Bianchi 恒等式、常曲率空间 |
| [`Ricci曲率标量曲率与Einstein流形.md`](references/Ricci曲率标量曲率与Einstein流形.md) | Ricci/标量曲率与 Einstein 流形 | Ricci 曲率、标量曲率、Einstein 流形、Ricci 收缩、Schur 引理 |


## 三、实战技能卡列表 (References)
- [Ricci曲率标量曲率与Einstein流形](references/Ricci曲率标量曲率与Einstein流形.md)
- [Riemann度量与Levi-Civita联络](references/Riemann度量与Levi-Civita联络.md)
- [Riemann曲率张量与截面曲率](references/Riemann曲率张量与截面曲率.md)
- [黎曼度量联络与曲率核心定理与标准化推导](references/黎曼度量联络与曲率核心定理与标准化推导.md)
