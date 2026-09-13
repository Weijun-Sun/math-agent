# 极值图论与组合博弈调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`DM_离散数学`
- **二级子域名称**：`极值图论与组合博弈`
- **教材对应单元**：`极值图论与组合博弈`
- **核心关键词**：极值图论, Turan定理, Mantel定理, 禁子图, 完全多部图, 博弈论, SG函数, Nim和, mex运算

## 二、基础通法清单 (Base Methods)
- **Mantel无三角形最大边数定理**
- **Turan极值图定理与T(n, r)构造**
- **Erdos-Stone渐近极值定理**
- **公平不完全信息博弈Sprague-Grundy定理**
- **Nim和异或运算与P/N态判定**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 严密检查微积分、极端原理与测度绝对连续性条件；
- 区分公平博弈的正常赛制与反常赛制；
- 极值图论 Turan 定理仅对完全子图团成立，禁圈图不可生搬硬套。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`极值图论Turan定理与Mantel最大边数定理.md`](references/极值图论Turan定理与Mantel最大边数定理.md) | 极值图论Turan定理与Mantel最大边数定理 | 无三角形图 K_3-free 最大边数 Mantel 定理 |E| <= floor(n^2 / 4)、不含完全图 K_{r+1}-free Turan 定理 与图兰图 T(n, r) |
| [`公平组合博弈Sprague-Grundy定理与SG函数Nim和.md`](references/公平组合博弈Sprague-Grundy定理与SG函数Nim和.md) | 公平组合博弈Sprague-Grundy定理与SG函数Nim和 | 公平无偏博弈 (Impartial Game) 终止状态与无环有向图 DAG、Sprague-Grundy 函数 g(u) = mex{g(v) | u -> v} |
