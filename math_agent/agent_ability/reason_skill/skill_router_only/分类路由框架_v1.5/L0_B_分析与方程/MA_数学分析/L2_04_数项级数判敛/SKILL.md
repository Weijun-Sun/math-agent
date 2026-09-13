# 数项级数判敛 (MA04)

> L1 域：MA_数学分析 | 教材单元：数项级数

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：数项级数, 正项级数, Raabe判别法, Gauss判别法, Leibniz判别法, Abel判别法, Riemann重排
- **边界声明**：函数项级数一致收敛归入 L2_05；幂级数展开求和归入 L2_06；Fourier 级数点态收敛归入 L2_06。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：对数比值法, 积分判别法, 等价无穷小代换, Abel求和变换, 裂项相消
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：达朗贝尔比值极限为 1 时仍强行断言敛散性（需升级为 Raabe 或 Gauss 判别法）
- ❌ **陷阱**：交错级数未验证项绝对值单调递减即套用 Leibniz 判别法
- ❌ **陷阱**：对条件收敛级数随意重排求和导致和值改变

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`正项级数审敛法_比较_比值_根值_Raabe.md`](references/正项级数审敛法_比较_比值_根值_Raabe.md) | 正项级数审敛法_比较_比值_根值_Raabe | 正项级数 sum a_n、比值 lim a_{n+1}/a_n = 1 的临界情形 |
| [`任意项级数审敛_Leibniz_Abel_Dirichlet.md`](references/任意项级数审敛_Leibniz_Abel_Dirichlet.md) | 任意项级数审敛_Leibniz_Abel_Dirichlet | 交错级数 sum (-1)^n a_n、乘积项级数 sum a_n b_n 判敛 |
| [`级数求和闭式_裂项_Abel变换与微分方程法.md`](references/级数求和闭式_裂项_Abel变换与微分方程法.md) | 级数求和闭式_裂项_Abel变换与微分方程法 | 求具体数项级数和值 S、分母为等差数列乘积 1/(n(n+1)...) |
| [`Kummer与Bertrand精细正项级数判别法.md`](references/Kummer与Bertrand精细正项级数判别法.md) | Kummer与Bertrand精细正项级数判别法 | 比值判别法与 Raabe 判别法同时失效（R=1）、含有 ln n, ln(ln n) 对数缓慢衰减因子的级数 |


## 三、实战技能卡列表 (References)
- [Kummer与Bertrand精细正项级数判别法](references/Kummer与Bertrand精细正项级数判别法.md)
- [任意项级数审敛_Leibniz_Abel_Dirichlet](references/任意项级数审敛_Leibniz_Abel_Dirichlet.md)
- [正项级数审敛法_比较_比值_根值_Raabe](references/正项级数审敛法_比较_比值_根值_Raabe.md)
- [级数求和闭式_裂项_Abel变换与微分方程法](references/级数求和闭式_裂项_Abel变换与微分方程法.md)
