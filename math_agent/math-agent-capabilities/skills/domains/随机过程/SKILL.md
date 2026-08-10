---
name: stochastic-processes
description: Route and solve stochastic process problems involving discrete-time Markov chains, CTMC, Poisson/counting/renewal processes, birth-death and reliability models, queueing systems, Brownian motion, martingales, Ito diffusion methods, branching processes, stationary processes, time series, spectral analysis, and advanced stochastic-process topics.
---

# 随机过程

## 子领域路由

```text
SP01 离散时间 Markov 链与随机游走
  -> transition matrix, n-step transition, communicating classes, recurrence, hitting time, stationary distribution, random walk

SP02 连续时间 Markov 链 CTMC
  -> generator Q, Kolmogorov equations, holding times, embedded chain, stationary distribution, reversibility

SP03 Poisson、计数与更新过程
  -> Poisson process, thinning, superposition, arrival times, renewal equation, renewal reward

SP04 生灭过程、纯生过程与可靠性模型
  -> birth-death rates, pure birth/Yule, extinction/explosion, reliability, failure/repair models

SP05 排队论与排队网络
  -> M/M/1, M/M/c, M/G/1, Little law, Burke theorem, Jackson network, workload

SP06 Brown 运动及路径性质
  -> Brownian scaling, reflection principle, hitting time, maximum distribution, quadratic variation

SP07 鞅、下鞅与鞅不等式
  -> martingale verification, optional stopping, Doob inequalities, submartingale/supermartingale

SP08 随机微积分、Itô 方法与扩散模型
  -> Itô formula, SDE, generator, Feynman-Kac, geometric Brownian motion

SP09 分支过程
  -> Galton-Watson, offspring generating function, extinction probability, mean growth, total progeny

SP10 平稳随机过程、时间序列与谱分析
  -> stationarity, autocovariance, ARMA, spectral density, Wold-type reasoning

SP11 高阶随机过程专题与随机矩阵
  -> random matrices, interacting processes, advanced limit theorems, specialized stochastic models
```

## 总体解题协议

1. 先识别时间索引：discrete time、continuous time、event time、stopping time。
2. 再识别状态空间：finite/countable/continuous，是否 Markov。
3. 明确目标：distribution、expectation、hitting probability、stationary law、limit theorem、sample path property。
4. 选择工具：matrix/generator、first-step analysis、conditioning、martingale、renewal equation、transform、PDE/ODE。
5. 输出时检查边界条件、初始条件、归一化、稳定性条件和是否存在唯一解。

## 交叉边界

- 纯概率分布和极限定理：优先 `概率论`。
- Markov/Poisson/renewal/queueing 等含时间演化的模型：进入本大类。
- Brownian/Itô 与 PDE 边界值问题交叉时，可联动 PDE/随机微积分。
- 排队网络中的优化问题可联动 `运筹学`。
