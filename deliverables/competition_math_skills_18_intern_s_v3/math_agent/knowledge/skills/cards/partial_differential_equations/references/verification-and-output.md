# 偏微分方程验证与输出

## 强制检查清单

- [ ] 候选解同时满足PDE、初值和全部边界条件
- [ ] 二阶分类只由主部决定
- [ ] 坐标变换Jacobian非零
- [ ] 分离模态的特征值符号与时间行为一致
- [ ] Fourier系数重构初值
- [ ] Green函数源点归一化正确
- [ ] 能量非负且边界通量处理正确
- [ ] Neumann兼容性和常数不唯一性说明

## 禁止步骤

- 不得只解PDE而漏掉初/边值。
- 不得把椭圆、抛物、双曲分类用于低阶项。
- 不得在非特征条件失败时声称特征初值问题唯一。
- 不得默认所有边界数据都兼容经典解。
- 不得在纯Neumann问题忽略兼容条件和常数核。
- 不得把形式级数当作已证收敛的经典解。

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
