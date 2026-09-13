# 多项式整除与插值调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`HA_高等代数`
- **二级子域名称**：`多项式整除与插值`
- **教材对应单元**：`多项式代数`
- **核心关键词**：多项式, 整除, 不可约, 最大公因式, Bézout等式, 重根, 插值, Sturm定理

## 二、基础通法清单 (Base Methods)
- **Euclid辗转相除**
- **Eisenstein判别法**
- **Lagrange插值**
- **根与系数关系(Vieta定理)**
- **Sturm定理实根隔离**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 严密检查数域封闭性与不可约因式分解的唯一性前提；
- 注意区分整系数多项式与数域多项式（整环与数域的性质差异）；
- 涉及重根判定时切勿遗忘求导与最大公因式检验。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`多项式辗转相除法与Bézout等式构造.md`](references/多项式辗转相除法与Bézout等式构造.md) | 多项式辗转相除法与Bézout等式构造 | 多项式整除与最大公因式 gcd(f, g) = 1、证明存在 u(x), v(x) 使得 u(x)f(x) + v(x)g(x) = 1 |
| [`Eisenstein判别法与有理域不可约多项式.md`](references/Eisenstein判别法与有理域不可约多项式.md) | Eisenstein判别法与有理域不可约多项式 | 证明多项式在有理数域 Q 上不可约、Eisenstein 判别法找素数 p |
| [`Lagrange与Newton插值多项式及余项估计.md`](references/Lagrange与Newton插值多项式及余项估计.md) | Lagrange与Newton插值多项式及余项估计 | 已知节点值 (x_i, y_i) 构造插值多项式、Lagrange 插值基函数 l_i(x) |
| [`Sturm定理与实根隔离定界.md`](references/Sturm定理与实根隔离定界.md) | Sturm定理与实根隔离定界 | 计算多项式在开区间 (a, b) 内实根个数、构造 Sturm 符号差序列 f_0, f_1, ..., f_m |
