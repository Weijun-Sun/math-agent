# 统计推断验证与输出

## 强制检查清单

- [ ] likelihood基于样本而参数是变量
- [ ] 候选估计量位于参数空间
- [ ] MSE分解正确
- [ ] 置信区间覆盖概率的随机性对象正确
- [ ] 检验size在H0下控制
- [ ] p值方向与备择一致
- [ ] 渐近标准化尺度与信息矩阵正确
- [ ] 后验和预测分布归一化

## 禁止步骤

- 不得把似然当作参数上的概率密度。
- 不得只解score=0而忽略参数边界和全局最大。
- 不得把置信度解释为固定参数落入已观测区间的概率。
- 不得把p值解释为H0为真的概率。
- 不得将NP简单假设结论无条件推广到复合假设。
- 不得在非正则模型照搬常规渐近卡方/正态。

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
