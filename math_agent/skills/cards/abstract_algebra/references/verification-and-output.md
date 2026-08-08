# 抽象代数验证与输出

## 强制检查清单

- [ ] 运算封闭且单位/逆元属于底集
- [ ] 商运算与代表元无关
- [ ] 有限群的阶数整除约束满足
- [ ] 同态核与像类型正确
- [ ] 多项式因子乘回原式
- [ ] 扩张基维数和塔式次数一致
- [ ] 有限域阶为素数幂且乘法群阶q-1

## 禁止步骤

- 不得在未证正规时构造商群。
- 不得把任意子群当同态核。
- 不得把元素交换默认成群或环交换。
- 不得只凭无根判高次多项式不可约。
- 不得在未声明底环性质时使用UFD/PID/Euclidean结论。
- 不得把Sylow数目的必要条件当作存在分类的充分条件。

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
