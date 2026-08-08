# 非基础及进阶课程验证与输出

## 强制检查清单

- [ ] 先排除可归入其他17类的情况
- [ ] 所有非常规术语有明确定义
- [ ] 凸性、闭性、下半连续与适当性分开检查
- [ ] KKT各条件和乘子符号齐全
- [ ] 变分边界项完整
- [ ] 弱导数符号与测试空间正确
- [ ] 高级结论能回归有限维/光滑特例
- [ ] 任何外部定理的假设逐项映射
- [ ] 引理 `conclusion_id` 唯一，`depends_on` 只引用先前引理，`final` 闭合原题全部目标
- [ ] 几何构型不依赖示意图猜测；博弈策略对任意合法应对都可执行并保证终止

## 禁止步骤

- 不得把“题目难”当作进入本板块的理由。
- 不得引用不存在或无法陈述条件的定理。
- 不得在非凸问题把KKT当充分条件。
- 不得忽略扩展实值函数的+∞与有效域。
- 不得用数值现象证明紧性、弱收敛或分岔。
- 不得掩盖定义歧义；必须给条件化分支。
- 不得从几何示意图读取题设没有给出的关系。
- 不得给依赖对手未来选择的非因果策略。

## 证明型答案

1. 写清对象、量词和假设；
2. 非平凡证明给出最小引理依赖图：唯一 `conclusion_id`，`depends_on` 仅指向先前节点；
3. 必要充分问题分别证明两个方向；
4. 标出等号、唯一性、存在性或边界条件；
5. 用 `final` 节点闭合原题，并用定义回代、第二种表示或反例搜索复核结论。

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
