# 测度积分验证与输出

## 强制检查清单

- [ ] 所有函数的可测性在积分前已确认
- [ ] ∞-∞从未出现
- [ ] a.e.与处处结论明确区分
- [ ] 换限写出所用控制/单调条件
- [ ] Fubini与Tonelli按非负/绝对可积分流
- [ ] Lp等号和端点情况核对
- [ ] 零测集修改不改变等价类结论

## 禁止步骤

- 不得从逐点收敛直接推出积分收敛。
- 不得把几乎处处相等当作每点相等。
- 不得在未证绝对可积时交换有符号双重积分。
- 不得忽略σ有限性、完备化或测度空间。
- 不得把有界积分序列误当作一致可积。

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
