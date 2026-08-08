# 微分几何验证与输出

## 强制检查清单

- [ ] 参数化秩和维数正确
- [ ] 几何量在允许坐标变换下不变
- [ ] 标架正交归一
- [ ] 形式次数与积分维数匹配
- [ ] 定向改变引起的符号一致
- [ ] 曲率张量对称性满足
- [ ] 特殊模型平面/球/圆柱可回归

## 禁止步骤

- 不得把坐标分量本身当作几何不变量。
- 不得在曲线不正则处直接使用Frenet公式。
- 不得混淆Gaussian曲率、平均曲率和截面曲率。
- 不得漏写边界定向或曲率符号约定。
- 不得把Christoffel符号当张量。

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
