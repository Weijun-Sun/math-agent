# 线性方程组与矩阵指数调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`ODE_常微分方程`
- **二级子域名称**：`线性方程组与矩阵指数`
- **教材对应单元**：`线性方程组与矩阵指数`
- **核心关键词**：线性方程组与矩阵指数, 常微分方程

## 二、基础通法清单 (Base Methods)
- **标准理论推导**
- **特征分解与变换**
- **反例与构造法**
- **渐近与极值分析**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 严密检查定义域、充要条件与收敛性边界前提；
- 避免混淆充分条件与必要条件；
- 涉及极限、导数、积分交换次序时必须验证一致收敛或可积条件。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`矩阵指数eAt计算.md`](references/矩阵指数eAt计算.md) | 矩阵指数eAt计算 | x'=Ax 常系数系统、e^{At}、对角化 Pe^{Dt}P^{-1}、Jordan 块 e^{λt}e^{Nt}、Re λ 判稳定 |
| [`基本解矩阵与常数变易.md`](references/基本解矩阵与常数变易.md) | 基本解矩阵与常数变易 | Φ'=AΦ 且 Φ(t0)=I、非齐次通解 Φx0+Φ∫Φ^{-1}b、有界解积分限 -∞ |
| [`Wronskian与Liouville公式.md`](references/Wronskian与Liouville公式.md) | Wronskian与Liouville公式 | W'=tr(A)W、W(t)=W(t0)e^{∫trA}、线性相关判据、Jacobi 公式 |
| [`Floquet定理与周期系数系统.md`](references/Floquet定理与周期系数系统.md) | Floquet定理与周期系数系统 | A(t+T)=A(t)、单值矩阵 M=X(T)X(0)^{-1}、分解 X=Φe^{tR}、特征乘子判稳定 |


## 三、实战技能卡列表 (References)
- [Floquet定理与周期系数系统](references/Floquet定理与周期系数系统.md)
- [Wronskian与Liouville公式](references/Wronskian与Liouville公式.md)
- [基本解矩阵与常数变易](references/基本解矩阵与常数变易.md)
- [矩阵指数eAt计算](references/矩阵指数eAt计算.md)
- [线性方程组与矩阵指数核心定理与标准化推导](references/线性方程组与矩阵指数核心定理与标准化推导.md)
