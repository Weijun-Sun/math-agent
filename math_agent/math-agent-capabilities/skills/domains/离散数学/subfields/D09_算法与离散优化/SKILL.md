---
name: d09-algorithms-discrete-optimization
description: 离散数学 D09 子领域。用于算法设计、图算法、搜索、最短路、最小生成树、拓扑排序、KMP、排序、复杂度分析、循环不变量、贪心、动态规划、二分搜索、子集和、装箱、整数/0-1规划、约束满足与组合优化等题目。
---

# D09 算法与离散优化

本子领域处理“如何设计、证明和分析离散算法”的题目。不要只输出算法名；必须说明状态/不变量/松弛/交换论证/递推/复杂度证书。遇到图论对象时，如果目标是“跑算法求最短路、MST、遍历、SCC、线性扩展”，优先走 D09；如果目标是纯图性质证明，再回图论子域。

## 方法文件

- [BFS](references/BFS.md)
- [DFS](references/DFS.md)
- [Dijkstra](references/Dijkstra.md)
- [Floyd](references/Floyd.md)
- [KMP](references/KMP.md)
- [Kruskal](references/Kruskal.md)
- [Prim](references/Prim.md)
- [二分搜索](references/二分搜索.md)
- [动态规划](references/动态规划.md)
- [复杂度](references/复杂度.md)
- [子集和与装箱](references/子集和与装箱.md)
- [拓扑排序](references/拓扑排序.md)
- [排序](references/排序.md)
- [整数与0_1规划](references/整数与0_1规划.md)
- [正确性证明](references/正确性证明.md)
- [约束满足与组合优化](references/约束满足与组合优化.md)
- [贪心](references/贪心.md)

## 快速路由

- 无权图最短路、层次、二分图检测：读 `BFS`。
- 图遍历、环检测、边分类、SCC、回溯搜索：读 `DFS`。
- 非负权单源最短路：读 `Dijkstra`。
- 全源最短路、传递闭包、动态规划式路径矩阵：读 `Floyd`。
- 字符串匹配、前缀函数、失败指针：读 `KMP`。
- MST 按边权从小到大选边：读 `Kruskal`。
- MST 从一个连通块逐步扩张：读 `Prim`。
- 单调答案、最小可行值、最大可行值：读 `二分搜索`。
- 最优子结构、子问题重叠、背包、路径计数、序列优化：读 `动态规划`。
- Big-O、递归树、主定理、摊还分析：读 `复杂度`。
- subset sum、partition、bin packing、容量分组：读 `子集和与装箱`。
- DAG 排序、偏序线性扩展、先修关系：读 `拓扑排序`。
- 比较排序、排序下界、堆/归并/快排思想：读 `排序`。
- 建模为 0-1 变量、线性约束、逻辑约束：读 `整数与0_1规划`。
- 要证明算法正确：读 `正确性证明`，并配合具体算法文件。
- 满足约束、排列/分配/调度/离散可行性：读 `约束满足与组合优化`。
- 局部最优选择、交换论证、Huffman、区间选择：读 `贪心`。
