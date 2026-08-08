# 泛函分析验证与输出

## 强制检查清单

- [ ] 空间完备性在使用Baire类定理前确认
- [ ] 算子线性、有界、定义域和值域明确
- [ ] 弱/弱星/范数收敛不混淆
- [ ] 投影残差正交
- [ ] 紧性指相对紧像而非仅有界
- [ ] 谱结论与有限维特例一致
- [ ] 复内积线性槽约定一致

## 禁止步骤

- 不得把有限维直觉无条件推广到无限维。
- 不得把有界集合当作相对紧集合。
- 不得在非Banach空间套用三大基本定理。
- 不得把闭算子自动当有界算子。
- 不得由弱收敛推出范数收敛。
- 不得把所有谱点都当特征值。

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
