# 调和分析基础调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`ADV_非基础及进阶课程`
- **二级子域名称**：`调和分析基础`
- **教材对应单元**：`Fourier分析初步`
- **核心关键词**：Fourier变换, 卷积, Plancherel定理, Parseval恒等式, 调和函数, Laplace方程, 最大模原理, Poisson积分, Hilbert变换, Riesz变换, Calderon-Zygmund

## 二、基础通法清单 (Base Methods)
- **Fourier 变换与卷积定理**
- **Plancherel/Parseval 恒等式化积分**
- **平均值性质与最大模原理**
- **Poisson 积分公式解 Dirichlet 问题**
- **Hilbert/Riesz 变换的 Fourier 乘子与 L^p 有界性**

## 三、常见解题误区与避坑指南 (Pitfalls)
- Fourier 变换需 L¹/L²（或缓增分布）条件，逐点逆变换需额外正则，否则只在 a.e./L² 意义；
- 卷积需可积性匹配（一 L¹ 一 L^∞），两个 L² 函数的卷积未必存在；
- 最大模原理仅对调和函数；次调和（Δu≥0）对最大值、超调和（Δu≤0）对最小值，方向不可混；
- Hilbert 变换在 L¹ 与 L^∞ 端点无界，仅在 1<p<∞ 有界。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Fourier变换与卷积.md`](references/Fourier变换与卷积.md) | Fourier 变换、卷积定理、Plancherel | Fourier 变换 卷积 Plancherel Parseval 热方程 高斯 方波 |
| [`调和函数与最大模原理.md`](references/调和函数与最大模原理.md) | 平均值性质、最大模原理、Poisson 公式 | 调和函数 Laplace 最大模原理 平均值性质 Poisson 积分 Liouville |
| [`奇异积分与Calderon-Zygmund初步.md`](references/奇异积分与Calderon-Zygmund初步.md) | Hilbert/Riesz 变换、主值积分、L^p 有界性 | Hilbert 变换 Riesz 变换 主值积分 Cauchy 主值 Calderon-Zygmund |


## 三、实战技能卡列表 (References)
- [Fourier变换与卷积](references/Fourier变换与卷积.md)
- [奇异积分与Calderon-Zygmund初步](references/奇异积分与Calderon-Zygmund初步.md)
- [调和函数与最大模原理](references/调和函数与最大模原理.md)
- [调和分析基础核心定理与标准化推导](references/调和分析基础核心定理与标准化推导.md)
