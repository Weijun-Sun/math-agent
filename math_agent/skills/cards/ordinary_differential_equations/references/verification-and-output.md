# 常微分方程验证与输出

## 强制检查清单

- [ ] 解代回微分方程与全部初/边值
- [ ] 除法前保留可能丢失的平衡解
- [ ] 解的定义区间不跨系数奇点
- [ ] 线性解空间维数正确
- [ ] 矩阵基本解满足Φ'=AΦ且可逆
- [ ] 稳定性结论与特征值实部/ Lyapunov条件一致
- [ ] 级数幂次和指标根处理完整

## 禁止步骤

- 不得除以未知函数后遗漏零解。
- 不得只写形式积分而不处理定义域和常数。
- 不得在非双曲平衡点仅凭线性化下结论。
- 不得把局部存在唯一性说成全局。
- 不得把初值问题与边值问题的唯一性条件混用。
- 不得忽略共振和重根导致的乘x因子。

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
