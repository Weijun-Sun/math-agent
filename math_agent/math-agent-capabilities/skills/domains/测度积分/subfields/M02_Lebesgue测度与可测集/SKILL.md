---
name: measure-theory-lebesgue-measure-measurable-sets
description: 深入处理 Lebesgue 测度、Lebesgue 可测集、Borel 完备化、Fσ/Gδ 逼近、内外正则性、平移不变性和测度连续性。用于证明集合可测、构造开集/紧集近似、处理零测集扰动、验证测度不变性或组织实变函数中的集合逼近证明。
---

# M02 Lebesgue 测度与可测集

## 0. 这类题的核心结构

Lebesgue 测度题通常不是直接“算长度”，而是在以下四个层级之间切换：

\[
\text{外测度 }m^*
\longrightarrow
\text{Carathéodory 可测性}
\longrightarrow
\text{Borel 集}
\longrightarrow
\text{零测集完备化}.
\]

当题目要求逼近时，再加入拓扑层：

\[
\text{可测集}
\xrightarrow{\text{外正则}}
\text{开集}
\xrightarrow{\text{补集}}
\text{紧集/F_\sigma/G_\delta}.
\]

## 总体路由

| 题面信号 | 读取方法 | 主要证明对象 |
|---|---|---|
| 判断 \(E\) 是否 Lebesgue 可测、用外测度判定 | `Lebesgue可测性判定.md` | Carathéodory 分割等式、零测扰动 |
| 区分 Borel 与 Lebesgue、证明完备化 | `Borel集与Lebesgue完备化.md` | \(E=B\triangle N\) |
| 要求 \(F_\sigma\subset E\subset G_\delta\) 且差为零测 | `Fσ与Gδ逼近.md` | 可数开集交与闭集并 |
| 从外部用开集逼近 | `外正则性与开集逼近.md` | \(m(G\setminus E)<\varepsilon\) |
| 从内部用紧集逼近 | `内正则性与紧集逼近.md` | \(K\subset E,\ m(E\setminus K)<\varepsilon\) |
| 证明平移后测度不变 | `Lebesgue测度平移不变性.md` | 外测度覆盖不变 + 可测性保持 |
| 处理 \(E_n\uparrow E\)、\(E_n\downarrow E\) 或集合差趋零 | `测度的连续性.md` | 从下连续、从上连续、对称差 |

## Agent 的强制步骤

1. 先问：集合是 Borel、Lebesgue 可测、还是任意子集？
2. 若出现 \(\varepsilon\)，先判断是外正则、内正则，还是 \(F_\sigma/G_\delta\) 双逼近。
3. 若出现“几乎处处”，寻找零测集并使用完备化，不要要求点态相等。
4. 若出现平移、缩放或线性变换，优先作用在覆盖区间/矩形上，再传递到外测度。
5. 若出现递增/递减集合列，明确是否需要 \(\mu(E_1)<\infty\)。

## 高难题的统一证明模板

### 集合可测性

先用外测度证明候选集合满足 Carathéodory 分割，再利用已知 σ-代数闭性或零测集完备性收尾。

### 正则性

外逼近来自外测度的开集覆盖；内逼近通常对补集使用外逼近，再在有限测度/有界截断下取补。

### 平移不变性

先证明基本区间/矩形的长度不变，再证明任意覆盖整体平移后仍是合法覆盖，得到外测度不变，最后说明可测性保持。

## 易错点

- Borel 集不等于 Lebesgue 集；后者包含所有零测集的子集；
- \(m(G\setminus E)<\varepsilon\) 需要 \(G\supset E\)，方向写反就失去外逼近意义；
- 内正则性在无限测度集合上要先局部化；
- 从上连续性必须检查起始集合有限；
- “零测集的任意子集可测”依赖 Lebesgue 完备化，不适用于未完备 Borel 测度。
