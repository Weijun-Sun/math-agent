# 网络流与运输问题调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`OR_运筹学`
- **二级子域名称**：`网络流与运输问题`
- **教材对应单元**：`图与网络优化`
- **核心关键词**：网络流, 最大流, 最小割, 运输问题, 表上作业法, 位势法, 最短路, Dijkstra, 最小生成树, Prim, Kruskal

## 二、基础通法清单 (Base Methods)
- **Ford-Fulkerson / Edmonds-Karp 增广路最大流**
- **最大流-最小割定理**
- **运输问题表上作业法（最小元素法+位势法+闭回路）**
- **Dijkstra 与 Bellman-Ford 最短路**
- **Prim / Kruskal 最小生成树**

## 三、常见解题误区与避坑指南 (Pitfalls)
- Ford-Fulkerson 在非整数容量下可能不收敛，需用 BFS 的 Edmonds-Karp；增广时必须更新反向边残量以保留退流能力；
- 最小元素法得到的只是初始可行解，非最优，必须经位势法检验并闭回路迭代；
- 运输问题退化时基变量数少于 $m+n-1$，位势法无法求解，需补 0 基格；
- Dijkstra 不适用于负权边，负权图须用 Bellman-Ford；最小生成树与最短路树目标不同不可混淆。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`最大流与最小割定理.md`](references/最大流与最小割定理.md) | Ford-Fulkerson 增广路、残量网络、最大流=最小割 | 最大流、最小割、增广路径、残量网络、瓶颈容量 |
| [`运输问题与表上作业法.md`](references/运输问题与表上作业法.md) | 最小元素法、位势法检验数、闭回路调整 | 运输问题、产销平衡、表上作业法、位势法 sigma_ij = c_ij - u_i - v_j |
| [`最短路与最小生成树.md`](references/最短路与最小生成树.md) | Dijkstra/Bellman-Ford 最短路、Prim/Kruskal MST | 最短路、Dijkstra、最小生成树、Prim、Kruskal、连通图最小总权 |


## 三、实战技能卡列表 (References)
- [最大流与最小割定理](references/最大流与最小割定理.md)
- [最短路与最小生成树](references/最短路与最小生成树.md)
- [网络流与运输问题核心定理与标准化推导](references/网络流与运输问题核心定理与标准化推导.md)
- [运输问题与表上作业法](references/运输问题与表上作业法.md)
