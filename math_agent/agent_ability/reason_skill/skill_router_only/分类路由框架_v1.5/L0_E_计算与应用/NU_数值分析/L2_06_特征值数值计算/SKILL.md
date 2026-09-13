# 特征值数值计算调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`NU_数值分析`
- **二级子域名称**：`特征值数值计算`
- **教材对应单元**：`矩阵特征值问题的数值方法`
- **核心关键词**：数值分析, 特征值, 幂法, 反幂法, QR迭代, Householder, Jacobi方法, 对称矩阵, Rayleigh商

## 二、基础通法清单 (Base Methods)
- **幂法求主特征值（模最大）**
- **反幂法与原点位移求指定特征值**
- **Householder 变换与 QR 分解**
- **QR 迭代（含位移加速）**
- **Jacobi 旋转法（实对称矩阵）**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 幂法收敛速度取决于次大/最大特征值模之比，重根或模接近时收敛极慢；
- 反幂法位移必须接近目标特征值，位移过远则收敛慢；
- Householder 变换符号选择不当会发生灾难性抵消，应取 $\sigma=\operatorname{sign}(x_1)$；
- Jacobi 方法只适用于实对称矩阵，非对称矩阵只能上三角化（实 Schur 形）。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`幂法与反幂法.md`](references/幂法与反幂法.md) | 幂法、反幂法、Rayleigh 商加速 | 幂法 A^k v、主特征值 λ1、反幂法 (A-μI)^{-1}、Rayleigh 商 |
| [`QR迭代与Householder变换.md`](references/QR迭代与Householder变换.md) | Householder 变换、QR 分解、QR 迭代 | Householder H=I-2vv^T/v^Tv、QR 分解、QR 迭代 A_{k+1}=R_k Q_k |
| [`Jacobi方法与对称矩阵特征值.md`](references/Jacobi方法与对称矩阵特征值.md) | Jacobi 旋转、Givens 旋转、对称矩阵对角化 | Jacobi 旋转、Givens、实对称矩阵、off(A) 递减、对角化 |


## 三、实战技能卡列表 (References)
- [Jacobi方法与对称矩阵特征值](references/Jacobi方法与对称矩阵特征值.md)
- [QR迭代与Householder变换](references/QR迭代与Householder变换.md)
- [幂法与反幂法](references/幂法与反幂法.md)
- [特征值数值计算核心定理与标准化推导](references/特征值数值计算核心定理与标准化推导.md)
