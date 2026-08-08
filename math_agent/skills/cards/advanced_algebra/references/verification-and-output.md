# 高等代数验证与输出

## 强制检查清单

- [ ] 所有矩阵乘法维度相容
- [ ] 逆矩阵左右回代为I
- [ ] 行列式变换符号和因子正确
- [ ] 秩与解空间维数一致
- [ ] 相似保迹、行列式、特征/最小多项式
- [ ] 合同保惯性而非特征值
- [ ] Jordan块数/大小与核维数吻合
- [ ] 正交/酉矩阵重构误差为零

## 禁止步骤

- 不得把矩阵乘法当作交换。
- 不得在未证可逆时写A^{-1}。
- 不得把行变换用于保持特征值或相似性。
- 不得混淆相似与合同。
- 不得只凭特征值个数表面判断对角化。
- 不得在实域无条件使用复Jordan结论。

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
