# 微分中值定理、Taylor展开与函数不等式 (MA02)

> L1 域：MA_数学分析 | 教材单元：一元微分与不等式

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：Rolle定理, Lagrange中值, Cauchy中值, Taylor余项, Jensen不等式, 导数零点, 凹凸性
- **边界声明**：多元微分与极值归入 L2_07；变分法泛函不等式归入 ADV02；测度论 Lp 范数不等式归入 MT07。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：构造辅助函数, 求导分析单调性, 端点极限求极值, 凹凸性二阶导判定
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：构造辅助函数时未验证端点值相等即直接使用 Rolle 定理
- ❌ **陷阱**：在不连通或不可微区间上应用 Lagrange 中值定理
- ❌ **陷阱**：证明两点中值时错误假定中值点相同
- ❌ **陷阱**：利用导数正负证不等式时遗漏端点初值等号成立的检验

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Rolle定理与辅助函数构造技巧.md`](references/Rolle定理与辅助函数构造技巧.md) | Rolle定理与辅助函数构造技巧 | 证明方程 f(x)=0 或导数线性组合有零点、证明存在 xi 满足 f'(xi) + g'(xi) f(xi) = 0 |
| [`凸函数Jensen不等式与次微分.md`](references/凸函数Jensen不等式与次微分.md) | 凸函数Jensen不等式与次微分 | 证明对任意正数的对称不等式、利用二阶导 f''(x) >= 0 放缩 |
| [`Lagrange与Cauchy中值定理不等式证明.md`](references/Lagrange与Cauchy中值定理不等式证明.md) | Lagrange与Cauchy中值定理不等式证明 | 证明形如 f(b)-f(a) 不等式、两端含差商的中值放缩 |
| [`Taylor展开带余项的高阶不等式逼近.md`](references/Taylor展开带余项的高阶不等式逼近.md) | Taylor展开带余项的高阶不等式逼近 | 高阶导数有界 $M_k$ 下函数值放缩、在展开点附近证明全局不等式 |
| [`Darboux导数介值定理与不连续导函数反例.md`](references/Darboux导数介值定理与不连续导函数反例.md) | Darboux导数介值定理与不连续导函数反例 | 证明导函数 f'(x) 具有介值性质、导函数存在非连续点（振荡间断点） |


## 三、实战技能卡列表 (References)
- [Darboux导数介值定理与不连续导函数反例](references/Darboux导数介值定理与不连续导函数反例.md)
- [Lagrange与Cauchy中值定理不等式证明](references/Lagrange与Cauchy中值定理不等式证明.md)
- [Rolle定理与辅助函数构造技巧](references/Rolle定理与辅助函数构造技巧.md)
- [Taylor展开带余项的高阶不等式逼近](references/Taylor展开带余项的高阶不等式逼近.md)
- [凸函数Jensen不等式与次微分](references/凸函数Jensen不等式与次微分.md)
