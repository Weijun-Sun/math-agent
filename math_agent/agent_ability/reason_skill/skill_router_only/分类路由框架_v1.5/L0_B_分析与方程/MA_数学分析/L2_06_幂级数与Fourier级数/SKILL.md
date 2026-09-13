# 幂级数与Fourier级数 (MA06)

> L1 域：MA_数学分析 | 教材单元：幂级数与Fourier

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：幂级数, 收敛半径, Cauchy-Hadamard, Fourier展开, Dirichlet核, Parseval等式, Fejer核
- **边界声明**：复变解析函数 Taylor/Laurent 展开归入 CA02；泛函 Hilbert 空间 Fourier 基归入 FA06；调和分析奇异积分归入 ADV03。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：Abel第二定理端点延拓, 逐项求导与逐项积分, 三角正交性积分, Parseval等式求和
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：在收敛区间端点未检验即假定一致收敛（必须使用 Abel 第二定理）
- ❌ **陷阱**：对不满足 Dirichlet 条件的病态函数计算 Fourier 级数点态值
- ❌ **陷阱**：在开区间外错误使用逐项求导公式

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Parseval能量等式与特殊级数求和.md`](references/Parseval能量等式与特殊级数求和.md) | Parseval能量等式与特殊级数求和 | 求 sum 1/n^2 或 sum 1/n^4 等高阶反比例和、利用 Fourier 系数平方和求积分 |
| [`收敛半径与Abel第一引理.md`](references/收敛半径与Abel第一引理.md) | 收敛半径与Abel第一引理 | 求幂级数 sum a_n x^n 的收敛区间与收敛域、已知一点收敛判定另一点敛散性 |
| [`幂级数和函数求导积分与微分方程法.md`](references/幂级数和函数求导积分与微分方程法.md) | 幂级数和函数求导积分与微分方程法 | 求幂级数和函数 S(x) 的闭式表达式、建立和函数满足的常微分方程 |


## 三、实战技能卡列表 (References)
- [Parseval能量等式与特殊级数求和](references/Parseval能量等式与特殊级数求和.md)
- [幂级数和函数求导积分与微分方程法](references/幂级数和函数求导积分与微分方程法.md)
- [收敛半径与Abel第一引理](references/收敛半径与Abel第一引理.md)
