# 运筹学验证与输出

## 强制检查清单

- [ ] 变量单位与目标量纲一致
- [ ] 每个候选解满足原约束和变量域
- [ ] LP原对偶目标界方向正确
- [ ] 网络流满足容量与节点守恒
- [ ] 整数解未由简单四舍五入产生
- [ ] DP状态足以决定未来
- [ ] 排队稳态满足负荷条件
- [ ] 最优结果带可复核证书或界

## 禁止步骤

- 不得在建模时遗漏变量域和单位。
- 不得用局部可行改进声称全局最优。
- 不得对含负边图使用Dijkstra。
- 不得把LP松弛解直接四舍五入为整数最优。
- 不得使用没有有效上界的大M。
- 不得在λ≥μ时套M/M/1稳态公式。

## 证明型答案

1. 写清对象、量词和假设；
2. 给出关键中间命题及其依据；
3. 必要充分问题分别证明两个方向；
4. 标出等号、唯一性、存在性或边界条件；
5. 用定义回代或反例搜索复核结论。

## 计算型答案

1. 先给精确值或结构化对象；
2. 展示决定结果的变换或方程；
3. 保留参数范围、分支和误差；
4. 用另一表示、逆运算、边界值或数值高精度复算；
5. 近似值必须说明精度，不能覆盖精确答案。

## 最终 JSON 约束

- `answer`：只含最终可判分答案；
- `reasoning`：必要推导，不混入未验证猜测；
- `verification`：列出实际执行的检查；
- `conditions`：仅在结果有条件成立时填写；
- 所有字段必须可序列化，不输出 NaN、Infinity、UNKNOWN、省略号占位或伪工具日志。

## Intern-S final gate

Before submission, check theorem hypotheses, boundary or counterexample cases,
an independent recomputation/invariant, and exact answer shape.  If a tool or
formatter fails, preserve verified mathematics but mark the failed stage as
invalid; never report a fabricated computation or a contradictory status.
