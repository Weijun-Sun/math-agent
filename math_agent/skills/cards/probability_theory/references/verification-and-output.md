# 概率论验证与输出

## 强制检查清单

- [ ] 概率与CDF范围正确并归一化
- [ ] 支持集完整且不重不漏
- [ ] 条件概率分母为正
- [ ] 独立性未被凭空假设
- [ ] 方差与协方差矩阵非负/半正定
- [ ] 变换Jacobian和分支数正确
- [ ] 极限定理的中心化、尺度与收敛模式明确

## 禁止步骤

- 不得把互斥与独立混淆。
- 不得把密度值当作点概率。
- 不得只由协方差为零推出一般独立。
- 不得用边缘分布唯一决定相关变量的和。
- 不得把依分布收敛自动升级为概率或几乎处处收敛。
- 不得把静态Poisson分布误路由为Poisson过程，反之亦然。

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
