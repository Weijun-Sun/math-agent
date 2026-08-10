---
name: stochastic-processes-ctmc
description: Solve continuous-time Markov chain problems involving generator matrices, holding times, jump chains, Kolmogorov forward/backward equations, transition semigroups, stationary distributions, reversibility, hitting times, and explosion checks.
---

# SP02 连续时间 Markov 链 CTMC

方法族数：8。

优先覆盖：generator `Q`、holding time、embedded jump chain、Kolmogorov equations、matrix exponential、stationary distribution、detailed balance、hitting/explosion analysis。

后续具体方法文件放入 `references/`。

## 方法文件

- [生成元Q构造](references/生成元Q构造.md)
- [指数停留时间与跳转率](references/指数停留时间与跳转率.md)
- [Kolmogorov前向方程](references/Kolmogorov前向方程.md)
- [Kolmogorov后向方程](references/Kolmogorov后向方程.md)
- [转移矩阵P(t)_矩阵指数或ODE](references/转移矩阵P(t)_矩阵指数或ODE.md)
- [两状态CTMC闭式求解](references/两状态CTMC闭式求解.md)
- [平稳分布_piQ=0](references/平稳分布_piQ=0.md)
- [首次通过返回与状态访问概率](references/首次通过返回与状态访问概率.md)
