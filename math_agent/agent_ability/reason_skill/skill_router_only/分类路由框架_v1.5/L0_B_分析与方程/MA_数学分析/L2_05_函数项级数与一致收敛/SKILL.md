# 函数项级数与一致收敛 (MA05)

> L1 域：MA_数学分析 | 教材单元：函数项级数

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：一致收敛, Weierstrass_M, Dini定理, 极限与积分交换, 极限与求导交换, 等度连续, Arzela-Ascoli
- **边界声明**：纯数项级数归入 L2_04；幂级数内部求和归入 L2_06；泛函空间赋范完备性归入 FA01。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：优级数M判别法, 上确界范数距离计算, Dini定理单调性, Abel一致判别法
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：仅证明逐点收敛即擅自将极限与积分号互换
- ❌ **陷阱**：在非紧区间上滥用 Dini 定理
- ❌ **陷阱**：求导交换时未验证导数序列一致收敛及原序列存在一点收敛

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`函数列与函数项级数一致收敛判定_Weierstrass_M_Dini.md`](references/函数列与函数项级数一致收敛判定_Weierstrass_M_Dini.md) | 函数列与函数项级数一致收敛判定_Weierstrass_M_Dini | 证明函数项级数 sum u_n(x) 一致收敛、证明和函数连续或可微 |
| [`Abel与Dirichlet函数项级数一致收敛判别法.md`](references/Abel与Dirichlet函数项级数一致收敛判别法.md) | Abel与Dirichlet函数项级数一致收敛判别法 | 振荡因子 a_n(x) 部分和一致有界、b_n(x) 单调一致趋于 0、M判别法失效时 |
| [`极限交换定理_连续性_可导性_可积性.md`](references/极限交换定理_连续性_可导性_可积性.md) | 极限交换定理_连续性_可导性_可积性 | 证明级数和函数在区间上可导并求导数、对函数项级数逐项积分 |


## 三、实战技能卡列表 (References)
- [Abel与Dirichlet函数项级数一致收敛判别法](references/Abel与Dirichlet函数项级数一致收敛判别法.md)
- [函数列与函数项级数一致收敛判定_Weierstrass_M_Dini](references/函数列与函数项级数一致收敛判定_Weierstrass_M_Dini.md)
- [极限交换定理_连续性_可导性_可积性](references/极限交换定理_连续性_可导性_可积性.md)
