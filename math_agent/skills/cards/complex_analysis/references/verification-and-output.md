# 复分析验证与输出

## 强制检查清单

- [ ] 展开环域不跨奇点
- [ ] 围道方向与绕数正确
- [ ] 所有围道内奇点完整列出
- [ ] 留数与极点阶匹配
- [ ] 全纯定理的域连通/单连通条件核对
- [ ] 共形映射内部点落在目标区域
- [ ] 实积分答案实值性和符号合理

## 禁止步骤

- 不得只在一点满足CR就断言邻域全纯。
- 不得在含奇点的洞域无条件使用Cauchy定理。
- 不得把Taylor展开用于跨越最近奇点的区域。
- 不得忽略边界上的极点和主值处理。
- 不得只映射边界而不验证内部落在哪一侧。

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
