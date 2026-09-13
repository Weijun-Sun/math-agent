# 曲线曲面积分、Green_Gauss_Stokes公式与场论 (MA09)

> L1 域：MA_数学分析 | 教材单元：曲线曲面积分与场论

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：第一型曲线积分, 第二型曲线积分, Green公式, 路径无关, 第一型曲面积分, 第二型曲面积分, Gauss公式, Stokes公式, 散度, 旋度
- **边界声明**：抽象微分流形与 de Rham 同调归入 DG04；偏微分方程弱解散度定理归入 PDE09；向量分析电磁场归入应用数学。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：补线补面闭合化, 曲线曲面投影法, 向量场势函数求解, 外微分形式统一表达
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：使用 Green/Gauss/Stokes 公式时未检验边界闭合性与方向定则（右手定则/外侧正向）
- ❌ **陷阱**：在有奇点（如原点奇异场）的区域内盲目使用 Green 公式导致算错
- ❌ **陷阱**：混淆第一型（对弧长/面积，无方向）与第二型（对坐标，有方向）

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Green公式与平面曲线积分路径无关判定.md`](references/Green公式与平面曲线积分路径无关判定.md) | Green公式与平面曲线积分路径无关判定 | 第二型曲线积分 oint_L P dx + Q dy、证明曲线积分与路径无关 |
| [`Gauss公式与Stokes公式三维空间通量环量计算.md`](references/Gauss公式与Stokes公式三维空间通量环量计算.md) | Gauss公式与Stokes公式三维空间通量环量计算 | 计算闭曲面积分 oiint_S P dydz + Q dzdx + R dxdy、计算空间第二型曲线积分 oint_C P dx + Q dy + R dz |
| [`第一型与第二型曲面积分转换与计算.md`](references/第一型与第二型曲面积分转换与计算.md) | 第一型与第二型曲面积分转换与计算 | 计算对面积的曲面积分 iint_S f(x,y,z) dS、第一型曲面积分转换为投影重积分 |
| [`复连通区域Green公式与割线法奇点消除.md`](references/复连通区域Green公式与割线法奇点消除.md) | 复连通区域Green公式与割线法奇点消除 | 原点奇异向量场 P = -y/(x^2+y^2), Q = x/(x^2+y^2)、曲线包含内部多个奇点或中空区域 |


## 三、实战技能卡列表 (References)
- [Gauss公式与Stokes公式三维空间通量环量计算](references/Gauss公式与Stokes公式三维空间通量环量计算.md)
- [Green公式与平面曲线积分路径无关判定](references/Green公式与平面曲线积分路径无关判定.md)
- [复连通区域Green公式与割线法奇点消除](references/复连通区域Green公式与割线法奇点消除.md)
- [第一型与第二型曲面积分转换与计算](references/第一型与第二型曲面积分转换与计算.md)
