# 拓扑学验证与输出

## 强制检查清单

- [ ] 所有集合属于同一底集且拓扑公理满足
- [ ] 连续性使用逆像而非像的错误方向
- [ ] 同胚候选双射且正逆连续
- [ ] 紧致/连通等不变量在映射方向上正确
- [ ] 一般空间不滥用序列判据
- [ ] 积拓扑与箱拓扑区分
- [ ] 基本群基点与道路连通性处理
- [ ] 链复形满足边界平方为零

## 禁止步骤

- 不得把连续双射自动当同胚。
- 不得把闭有界自动当一般空间中的紧致。
- 不得把道路连通与连通等同。
- 不得用序列刻画任意拓扑空间的所有闭包/连续性质。
- 不得混淆积拓扑与箱拓扑。
- 不得在Van Kampen条件不满足时直接拼基本群。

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
