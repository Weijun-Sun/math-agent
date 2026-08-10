# Euler Trail、Euler Circuit 与中国邮路

## 1. 无向图判据

忽略孤立顶点后：

```text
存在 Euler circuit <=> 图连通且所有顶点度为偶数；
存在 open Euler trail <=> 图连通且恰有 2 个奇度顶点；
```

open trail 的起终点必须是两个奇度顶点。奇度顶点超过 2 时无法一笔画且每条边恰一次。

题库 ID `5826`、`5742` 直接使用该充要条件。

## 2. 题库快速判定（ID 5255）

- `K_5` 每点度 4，连通，存在 Euler circuit。
- `K_4` 每点度 3，有 4 个奇度点，不存在 Euler trail/circuit。
- `K_(3,3)` 每点度 3，有 6 个奇度点，不存在 Euler trail/circuit。

注意 `K_(3,3)` 是二分图但不是 Eulerian；图类标签不能替代度数判据。

## 3. Hierholzer 构造

1. 从允许的起点沿未使用边走，直到回到起点或到达另一个奇点。
2. 若仍有未用边，在当前 trail 上某个关联未用边的顶点开始构造新 closed trail。
3. 将新 trail splice 进原 trail。

每条边处理一次，可在线性时间构造。Fleury 每步避免 bridge，直观但若反复检测 bridge 效率较低。

## 4. 有向图判据

存在 directed Euler circuit 要求所有非孤立顶点属于同一相关连通部分，并且

```text
d^+(v)=d^-(v) 对每个 v.
```

open directed Euler trail 要求一个起点 `out=in+1`、一个终点 `in=out+1`，其余平衡，并满足相应可达性。不能只检查 underlying graph 连通。

## 5. 一笔画题（ID 6034）

题图若所有顶点偶度，可 closed 一笔画；若恰两个奇点，可从一个奇点出发到另一个结束。解答需同时写 connectivity，不能只列奇点数。

## 6. Chinese Postman（ID 5515、5904）

目标是经过每条边至少一次的最短 closed walk：

1. 若图 Eulerian，答案是所有边权和。
2. 求所有奇度顶点集合 `O`。
3. 计算 `O` 中顶点两两 shortest-path distances。
4. 在 complete metric graph on `O` 上求 minimum-weight perfect matching。
5. 重复 matching 对应的最短路径，使所有度变偶，再做 Euler circuit。

握手定理保证 `|O|` 偶数。无权图也需最小化重复边数，不是任意配对都最优。

## 7. 与 Hamilton 的边界

Euler 访问每条 edge 一次，允许重复 vertex；Hamilton 访问每个 vertex 一次，不要求覆盖所有 edge。Euler 有简单度数充要条件，Hamilton 一般没有同等级局部判据且是 NP-complete。

## 8. 高难启发

- De Bruijn sequence：构造 de Bruijn directed graph 后求 Euler circuit。
- 单词拼接/多米诺首尾匹配：片段作 edge，首尾符号作 vertex。
- 路径分解：奇度点决定 trail decomposition 的最少条数。
- Mixed/route inspection variants：转 matching、flow 或 integer programming。

## 9. 常见错误

- 忘记检查非孤立部分连通。
- 恰两个奇点却声称有 Euler circuit。
- 把“一笔画顶点”理解为每个顶点只访问一次。
- 有向图只检查总入度和等于总出度和，未逐点平衡。
- Chinese postman 任意配对奇点，未最小化权重。

## 10. Agent Router

```text
每条边恰一次 -> Euler criterion/Hierholzer
每条边至少一次且最短 -> Chinese postman
每个顶点恰一次 -> switch Hamilton
片段首尾拼接 -> edges in directed multigraph
奇度点很多 -> trail decomposition/matching
```

## 11. 验证协议

- 输出 edge sequence，检查每条原边出现要求次数。
- circuit 检查首尾相同；open trail 检查奇点端点。
- Chinese postman 验证新增 multiplicities 使所有度偶，并核算总权。
