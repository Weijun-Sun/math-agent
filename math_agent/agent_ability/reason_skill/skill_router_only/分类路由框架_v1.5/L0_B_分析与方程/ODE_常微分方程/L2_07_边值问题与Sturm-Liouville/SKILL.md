# 边值问题与Sturm-Liouville调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`ODE_常微分方程`
- **二级子域名称**：`边值问题与Sturm-Liouville`
- **教材对应单元**：`边值问题与Sturm-Liouville`
- **核心关键词**：边值问题与Sturm-Liouville, 常微分方程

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
| [`Green函数构造.md`](references/Green函数构造.md) | Green函数构造 | -u''=f 边值 Green、两段 u(x_<)v(x_>)/C、pW 常数 Abel 恒等式、导数跳跃 ±1/p、对称性 G(x,ξ)=G(ξ,x) |
| [`Sturm-Liouville特征值问题与正交性.md`](references/Sturm-Liouville特征值问题与正交性.md) | Sturm-Liouville特征值问题与正交性 | -(py')'+qy=λwy 分离边界、自伴性边界项 0、特征函数关于权 w 正交、Rayleigh 商特征值实 |
| [`边值问题可解性与Fredholm择一.md`](references/边值问题可解性与Fredholm择一.md) | 边值问题可解性与Fredholm择一 | 齐次零解⟺任意 f 唯一可解、齐次非零解需 ⟨f,φ⟩=0、共振 λ=(nπ)² 时 f 与 sin(nπx) 正交、Green 表示 |
| [`变分法与Euler-Lagrange方程.md`](references/变分法与Euler-Lagrange方程.md) | 变分法与Euler-Lagrange方程 | 泛函 J[y]=∫F dx、y+εη 变分、分部消边界项、变分基本引理、F_y-(F_y')'=0、高阶变体交替符号 |


## 三、实战技能卡列表 (References)
- [Green函数构造](references/Green函数构造.md)
- [Sturm-Liouville特征值问题与正交性](references/Sturm-Liouville特征值问题与正交性.md)
- [变分法与Euler-Lagrange方程](references/变分法与Euler-Lagrange方程.md)
- [边值问题与Sturm-Liouville核心定理与标准化推导](references/边值问题与Sturm-Liouville核心定理与标准化推导.md)
- [边值问题可解性与Fredholm择一](references/边值问题可解性与Fredholm择一.md)
