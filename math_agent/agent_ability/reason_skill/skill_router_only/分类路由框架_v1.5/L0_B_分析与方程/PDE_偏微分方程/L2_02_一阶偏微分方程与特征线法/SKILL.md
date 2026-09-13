# 一阶偏微分方程与特征线法 (PDE02)

> L1 域：PDE_偏微分方程 | 教材单元：一阶拟线性偏微分方程

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：特征线法, Burgers方程, 激波与Rankine-Hugoniot条件, Lax熵条件, 稀疏波, Cauchy问题
- **边界声明**：线性一阶方程与首次积分通解归入 PDE01；二阶方程分类与标准形归入 PDE03。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：特征线法求解一阶拟线性PDE, 隐式解 u=f(x-ut), 激波破裂时间 t_b, Rankine-Hugoniot 跳跃速度, Lax熵条件与熵解选取
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：多值解出现后未用熵条件选取物理允许的弱解（任何间断并不都合法）
- ❌ **陷阱**：Rankine-Hugoniot 与 Lax 熵条件混淆（RH 是必要条件，熵条件才是充分选取准则）
- ❌ **陷阱**：凸守恒律 $f'' > 0$ 时 $u_l < u_r$ 用稀疏波、$u_l > u_r$ 用激波——方向搞反
- ❌ **陷阱**：特征线相交时直接用隐式解（多值），必须取激波

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`特征线法求解一阶拟线性PDE与Cauchy问题.md`](references/特征线法求解一阶拟线性PDE与Cauchy问题.md) | 特征线法与爆破时间 | Burgers 方程、特征相交、t_b |
| [`凸守恒律熵解与中心稀疏波.md`](references/凸守恒律熵解与中心稀疏波.md) | 稀疏波解构造 | u_l < u_r 凸通量、x/t 自相似解 |
| [`激波Rankine-Hugoniot与Lax熵条件.md`](references/激波Rankine-Hugoniot与Lax熵条件.md) | 激波速度与熵条件 | u_l > u_r、间断传播、熵解唯一 |


## 三、实战技能卡列表 (References)
- [凸守恒律熵解与中心稀疏波](references/凸守恒律熵解与中心稀疏波.md)
- [激波Rankine-Hugoniot与Lax熵条件](references/激波Rankine-Hugoniot与Lax熵条件.md)
- [特征线法求解一阶拟线性PDE与Cauchy问题](references/特征线法求解一阶拟线性PDE与Cauchy问题.md)
