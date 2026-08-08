# 数学分析验证与输出

## 强制检查清单

- [ ] 量词顺序与定义一致
- [ ] 极限过程不跨越定义域奇点
- [ ] 使用中值/Taylor前连续可微条件齐全
- [ ] 级数通项先趋零
- [ ] 换极限/积分/导数有统一条件
- [ ] 多元Jacobian维度与绝对值正确
- [ ] 极值候选含内部、边界和不可微点
- [ ] 结论用端点/特殊函数/数值高精度复核

## 禁止步骤

- 不得用有限数值试验证明极限或全称不等式。
- 不得把逐点收敛当一致收敛。
- 不得在条件收敛级数任意重排。
- 不得无条件交换极限、积分和导数。
- 不得由所有偏导存在推出可微。
- 不得在变量换元时漏掉Jacobian绝对值或区域重数。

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
