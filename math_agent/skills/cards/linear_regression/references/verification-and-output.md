# 线性回归验证与输出

## 强制检查清单

- [ ] X维度、秩和参数数目一致
- [ ] 正规方程X'e=0
- [ ] 帽子矩阵对称幂等且trace等于秩
- [ ] 平方和与自由度分解正确
- [ ] 检验统计量与备择方向一致
- [ ] 预测区间包含额外观测噪声
- [ ] 杠杆值范围与总和正确
- [ ] WLS/GLS协方差矩阵正定

## 禁止步骤

- 不得把相关性解释为因果关系。
- 不得在秩亏时直接求(X'X)^{-1}。
- 不得把高R²当作模型正确证据。
- 不得混淆置信区间与预测区间。
- 不得把稳健标准误说成修复内生性。
- 不得只依赖自动阈值删除异常点。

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
