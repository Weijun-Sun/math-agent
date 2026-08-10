---
name: geometric-measure-and-advanced-analysis
description: 处理 Hausdorff 测度与维数、Haar 测度、Brunn–Minkowski 不等式、Marcinkiewicz 插值及其几何/调和分析接口。用于分形维数估计、局部紧群上的不变测度、集合和的体积不等式，以及把弱型估计升级为中间 Lp 强型估计。
---

# M11：几何测度与进阶专题

## 这张能力卡解决什么问题

M11 处理“普通 Lebesgue 测度不够表达结构”的题：

```text
覆盖数量随尺度变化          -> Hausdorff 测度/维数
群作用下的不变积分          -> Haar 测度
集合相加后的体积增长        -> Brunn–Minkowski
端点弱估计如何传到中间指数  -> Marcinkiewicz 插值
```

## 高难题通用流程

1. 先识别对象是集合尺度、群结构、和集几何，还是算子分布函数；
2. 把目标写成可迭代的量：覆盖和、球质量、切片体积、超水平集；
3. 找单调性、凸性、平移不变性或次线性；
4. 先做一个方向的估计，再寻找反向下界/等号条件；
5. 最后检查分离条件、局部紧性、端点指数和归一化常数。

## 方法导航

- `Hausdorff测度与维数.md`
- `Haar测度.md`
- `Brunn_Minkowski不等式.md`
- `Marcinkiewicz插值.md`

## 边界警告

- 自相似维数方程需要分离/开集条件才能作为等式；
- Haar 测度存在依赖局部紧群结构；
- Brunn–Minkowski 等号与凸性/同心结构有关；
- Marcinkiewicz 插值要求线性或次线性及正确端点估计。
