# 极值原理与弱解变分 (PDE09)

> L1 域：PDE_偏微分方程 | 教材单元：极值原理与弱解变分

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：强极值原理与Hopf引理, 弱解与Sobolev空间初步, Lax-Milgram定理, 变分能量最小化
- **边界声明**：椭圆方程调和函数理论归入 PDE07；Green 函数与积分变换归入 PDE08。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：强极值原理(内部极值⟹常数), Hopf引理(边界法向导数符号), 弱解定义与分部积分, Lax-Milgram 存在唯一性, 能量泛函与 Ritz/Galerkin 方法
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：Hopf 引理要求内部最大值点存在（否则法向导数无符号结论）
- ❌ **陷阱**：弱解只需 $u \in H^1$，测试函数须 $C_c^\infty$（或 $H_0^1$）——条件方向不能反
- ❌ **陷阱**：Lax-Milgram 的强制性（coercivity）与连续性（boundedness）缺一不可
- ❌ **陷阱**：能量泛函凸性（强制性）未验证就断言极小元存在

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`强极值原理与Hopf引理.md`](references/强极值原理与Hopf引理.md) | 强极值+Hopf | 内部最大值、边界法向导数 |
| [`弱解与Sobolev空间初步.md`](references/弱解与Sobolev空间初步.md) | 弱形式与H1 | 分部积分定义、测试函数空间 |
| [`Lax-Milgram定理与变分方法.md`](references/Lax-Milgram定理与变分方法.md) | 强制性+连续双线性型 | 存在唯一性、能量最小化 |


## 三、实战技能卡列表 (References)
- [Lax-Milgram定理与变分方法](references/Lax-Milgram定理与变分方法.md)
- [弱解与Sobolev空间初步](references/弱解与Sobolev空间初步.md)
- [强极值原理与Hopf引理](references/强极值原理与Hopf引理.md)
