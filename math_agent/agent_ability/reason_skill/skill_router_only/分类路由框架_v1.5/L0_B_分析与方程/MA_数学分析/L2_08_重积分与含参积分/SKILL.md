# 重积分与含参积分 (MA08)

> L1 域：MA_数学分析 | 教材单元：重积分与含参变量积分

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：重积分, Jacobi行列式, 含参变量积分, 一致收敛, Gamma函数, Beta函数, Dirichlet积分, Frullani积分
- **边界声明**：测度论抽象 Fubini 定理归入 MT08；流形上积分与微分形式归入 DG04；曲线曲面积分归入 L2_09。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：极坐标/柱面/球坐标代换, 积分限轮换对称性, 含参积分求导法(Feynman技巧), Gamma函数与Beta函数转换
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：含参反常积分未验证导函数一致收敛即直接在积分号下求导
- ❌ **陷阱**：多重积分坐标变换时遗漏 Jacobi 行列式绝对值 |J|
- ❌ **陷阱**：在非对称区域上盲目套用对称性奇偶抵消

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`含参反常积分积分号下求导与Feynman技巧.md`](references/含参反常积分积分号下求导与Feynman技巧.md) | 含参反常积分积分号下求导与Feynman技巧 | 计算确定定积分 int_0^infty (e^{-ax}-e^{-bx})/x dx、含参数 alpha 的定积分求闭式 |
| [`二重与三重积分计算_坐标变换与对称性.md`](references/二重与三重积分计算_坐标变换与对称性.md) | 二重与三重积分计算_坐标变换与对称性 | 计算二重积分/三重积分、利用极坐标、柱坐标、球坐标变换 |
| [`Euler积分_Gamma函数与Beta函数性质.md`](references/Euler积分_Gamma函数与Beta函数性质.md) | Euler积分_Gamma函数与Beta函数性质 | 计算定积分 int_0^1 x^p (1-x)^q dx、阶乘与半整数阶乘 Gamma(1/2)=sqrt(pi) |
| [`Frullani广义积分公式与参数对数化求解.md`](references/Frullani广义积分公式与参数对数化求解.md) | Frullani广义积分公式与参数对数化求解 | 定积分形如 int_0^infty (f(ax)-f(bx))/x dx、指数差商积分 (e^{-ax}-e^{-bx})/x |


## 三、实战技能卡列表 (References)
- [Euler积分_Gamma函数与Beta函数性质](references/Euler积分_Gamma函数与Beta函数性质.md)
- [Frullani广义积分公式与参数对数化求解](references/Frullani广义积分公式与参数对数化求解.md)
- [二重与三重积分计算_坐标变换与对称性](references/二重与三重积分计算_坐标变换与对称性.md)
- [含参反常积分积分号下求导与Feynman技巧](references/含参反常积分积分号下求导与Feynman技巧.md)
