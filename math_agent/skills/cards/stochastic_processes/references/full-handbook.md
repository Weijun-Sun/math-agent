# 随机过程完整知识手册

本文件是按需读取的详细公式、定理条件、题型和答案模板。总控流程位于上级 `SKILL.md`。

目录：基础概念；Poisson与更新；离散/连续时间Markov链；分支过程；平稳过程；Brown运动；Itô积分与SDE；鞅与停时；混合题；错误清单；答案模板。

版本：1.0.0  
运行时标识：`stochastic_processes`  
路由：`probability_statistics / stochastic_processes`

## 1. 能力目标

本 skill 用于“随时间、空间或状态演化的随机系统”。它不是公式清单，而是一套可执行的竞赛解题规程：

1. 正确识别过程家族和信息结构；
2. 只在假设满足时调用定理；
3. 把路径问题转成条件期望、递推、矩阵、生成函数、协方差或随机积分；
4. 用概率、矩阵、边界、量纲和极限性质交叉验证；
5. 给出可复查的数学答案。

覆盖范围：

- 随机过程基础与有限维分布；
- Poisson、非齐次 Poisson、复合 Poisson、更新过程；
- 离散时间 Markov 链、状态分类、平稳分布、首达；
- Galton–Watson 分支过程；
- 连续时间 Markov 链与生灭过程；
- 严平稳、宽平稳、遍历性、协方差、功率谱、线性预测；
- Brown 运动、首次越界、反射原理、Brown 桥；
- Itô 积分、Itô 公式、线性 SDE、几何 Brown 运动；
- 鞅、次鞅、上鞅、Doob 鞅、停时、可选停止、Wald 恒等式。

## 2. 激活与排除

### 2.1 应激活

题面出现下列任一结构时优先激活：

- 随机变量族 \(\{X_t:t\in T\}\)；
- 到达数、等待时间、更新次数、跳变速率；
- 一步或 \(n\) 步状态转移、首达、常返、周期、平稳分布；
- 时间平均、相关函数、谱密度、最优线性预测；
- Brown 运动、Gaussian 增量、最大值、首次越界、Brown 桥；
- \(\int H_t\,dB_t\)、Itô 公式、SDE；
- “公平博弈”、条件期望不漂移、鞅、停时、破产问题。

### 2.2 不应激活

- 只有一个随机变量的静态概率、期望或方差；
- 普通排列组合概率；
- 仅含参数 \(t\) 但没有随机演化结构的微积分题；
- 题面出现“随机”一词，但目标完全是确定性优化。

## 3. 总工作流

### Step A：建立对象

必须先明确：

\[
(T,S,X_0,\theta,\mathcal F_t,\text{target}),
\]

其中 \(T\) 是指标集，\(S\) 是状态空间，\(\theta\) 是模型参数，\(\mathcal F_t\) 是信息流。

至少回答：

- 时间离散还是连续？
- 状态离散还是连续？
- 初始状态是什么？
- 参数是速率、概率、生成矩阵、协方差还是漂移/扩散系数？
- 求的是单时刻分布、路径事件、首达、长期行为、预测还是条件期望？

### Step B：识别结构

优先检查下列结构，而不是直接套题型：

| 结构 | 识别信号 | 主工具 |
|---|---|---|
| 独立平稳增量计数 | 不相交区间计数独立，速率恒定 | Poisson 增量 |
| 独立但非平稳增量计数 | 强度随时间变化 | 累积强度 \(\Lambda(t)\) |
| 更新 | 相邻事件间隔 i.i.d. | 更新方程、Wald |
| Markov | 给定现在后未来与过去无关 | \(P^n\)、首步分析 |
| 分支 | 个体独立繁殖 | 概率生成函数 |
| 平稳 | 平移后统计结构不变 | 协方差、谱 |
| Gaussian/Brown | 联合 Gaussian、独立增量 | 协方差、反射原理 |
| Itô/SDE | \(dB_t\)、随机积分 | Itô 等距/公式 |
| 鞅 | 条件期望无漂移 | 滤过、停时、补偿 |

### Step C：声明假设

每次使用定理时，把条件写在定理前。常见条件包括：

- 齐次性与独立增量；
- 时齐 Markov 性；
- 不可约、非周期、正常返；
- 二阶矩存在；
- 被积过程适应/可预测且平方可积；
- 鞅可积；
- 停时有界、增量有界加 \(E\tau<\infty\)，或鞅一致可积。

### Step D：求解与验证

精确推导优先，计算工具用于：

- Poisson PMF；
- 矩阵幂和线性方程；
- 生成函数根；
- 矩阵指数；
- 数值积分或模拟复核。

模拟只能作为 sanity check，不能替代理论证明。

## 4. 基础概念

随机过程是定义在同一概率空间上的随机变量族

\[
\{X_t:t\in T\}.
\]

有限维分布为

\[
P(X_{t_1}\le x_1,\ldots,X_{t_n}\le x_n).
\]

### 4.1 关键区分

- 独立增量：不相交时间段的增量独立；
- 过程取值独立：\(X_s\) 与 \(X_t\) 独立；
- 平稳增量：增量分布只依赖时间差；
- 平稳过程：整体或二阶统计量对平移不变。

这些概念不能互换。例如 Brown 运动有独立平稳增量，但 \(B_s,B_t\) 通常相关。

### 4.2 自然滤过

\[
\mathcal F_t^X=\sigma(X_s:0\le s\le t).
\]

所有鞅、停时和 Itô 积分问题都应显式或隐式固定滤过。若使用扩大的滤过，必须确认独立增量/鞅性质是否仍成立。

## 5. Poisson 与更新过程

### 5.1 齐次 Poisson 过程

强度为 \(\lambda>0\) 的 Poisson 过程满足：

\[
N(0)=0,\qquad
N(t)-N(s)\sim \operatorname{Poisson}(\lambda(t-s)),\quad 0\le s<t,
\]

且不相交区间的增量独立。因此

\[
P(N(t)-N(s)=k)
=e^{-\lambda(t-s)}
\frac{[\lambda(t-s)]^k}{k!}.
\]

数字特征：

\[
E[N(t)]=\lambda t,\qquad
\operatorname{Var}(N(t))=\lambda t,
\]

\[
\operatorname{Cov}(N(s),N(t))=\lambda\min(s,t).
\]

### 5.2 等待时间与条件到达时刻

相邻到达间隔 \(X_i\) i.i.d.：

\[
X_i\sim \operatorname{Exp}(\lambda).
\]

第 \(n\) 次到达时刻

\[
S_n=\sum_{i=1}^n X_i\sim \operatorname{Gamma}(n,\lambda)
\]

（这里采用 rate 参数化）。

给定 \(N(t)=n\)，有序到达时刻

\[
(S_1,\ldots,S_n)
\]

与 \(n\) 个独立 \(\operatorname{Unif}(0,t)\) 样本的次序统计量同分布。

常用等价事件：

\[
\{S_n\le t\}=\{N(t)\ge n\}.
\]

### 5.3 叠加、分流与条件分布

- 独立 \(N_i(t)\sim PP(\lambda_i)\) 的叠加仍为 Poisson，强度 \(\sum_i\lambda_i\)；
- 对每个到达独立保留，概率为 \(p\)，保留过程与删除过程相互独立，强度分别为 \(p\lambda\)、\((1-p)\lambda\)；
- 给定总计数时，各来源计数服从多项分布，来源概率与各强度成比例。

### 5.4 非齐次 Poisson

强度函数 \(\lambda(t)\ge0\)，累积强度

\[
\Lambda(t)=\int_0^t\lambda(u)\,du.
\]

则

\[
N(t)-N(s)\sim \operatorname{Poisson}(\Lambda(t)-\Lambda(s)).
\]

不能把 \(\lambda(t)(t-s)\) 当成一般区间参数。

### 5.5 复合 Poisson

\[
S(t)=\sum_{i=1}^{N(t)}Y_i,
\]

其中 \(Y_i\) i.i.d. 且与 \(N\) 独立。若二阶矩存在：

\[
E[S(t)]=\lambda tE[Y],
\]

\[
\operatorname{Var}(S(t))
=\lambda tE[Y^2]
=\lambda t\{\operatorname{Var}(Y)+(E[Y])^2\}.
\]

验证时不能漏掉随机计数带来的 \((E[Y])^2\) 项。

### 5.6 更新过程

令 \(X_i\) 为 i.i.d. 正等待时间，

\[
S_n=\sum_{i=1}^nX_i,\qquad
N(t)=\max\{n:S_n\le t\}.
\]

更新函数

\[
m(t)=E[N(t)]
\]

满足更新方程

\[
m(t)=F(t)+\int_0^t m(t-x)\,dF(x).
\]

若 \(\mu=E[X_1]<\infty\)，长期更新率满足

\[
\frac{N(t)}{t}\to\frac1\mu,
\qquad
\frac{m(t)}{t}\to\frac1\mu.
\]

若等待时间为指数分布，更新过程退化为 Poisson 过程；一般更新过程没有独立平稳增量。

## 6. 离散时间 Markov 链

### 6.1 Markov 性与矩阵

对时齐链：

\[
P(X_{n+1}=j\mid X_n=i,X_{n-1},\ldots,X_0)
=P(X_{n+1}=j\mid X_n=i)
=p_{ij}.
\]

转移矩阵 \(P=(p_{ij})\) 满足 \(p_{ij}\ge0\)、每行和为 1。

\[
P^{(n)}=P^n,\qquad
P^{(m+n)}=P^mP^n.
\]

初始分布为行向量 \(\mu_0\) 时：

\[
\mu_n=\mu_0P^n.
\]

### 6.2 状态分类

必须区分：

- 可达 \(i\to j\)；
- 互达 \(i\leftrightarrow j\)；
- 沟通类；
- 闭类与吸收态；
- 周期

\[
d(i)=\gcd\{n\ge1:p_{ii}^{(n)}>0\};
\]

- 常返与暂态；
- 正常返与零常返。

有限不可约链的所有状态正常返，且存在唯一平稳分布；但若周期大于 1，\(P^n\) 未必逐项收敛。

### 6.3 平稳分布与极限分布

平稳分布满足：

\[
\pi P=\pi,\qquad \pi_i\ge0,\qquad \sum_i\pi_i=1.
\]

“存在平稳分布”和“从任意初值收敛到它”是不同结论。有限状态链要得到

\[
P^n(i,j)\to\pi_j,
\]

典型充分条件是不可约且非周期。

### 6.4 首达与吸收：首步分析

设 \(h_i=P_i(T_A<\infty)\)，则

\[
h_i=
\begin{cases}
1,&i\in A,\\
\sum_jp_{ij}h_j,&i\notin A.
\end{cases}
\]

设 \(m_i=E_iT_A\)，则

\[
m_i=
\begin{cases}
0,&i\in A,\\
1+\sum_jp_{ij}m_j,&i\notin A.
\end{cases}
\]

解线性方程后必须检查：

- 边界值；
- \(0\le h_i\le1\)；
- \(m_i\ge0\)；
- 无穷期望的可能性。

## 7. 分支过程

Galton–Watson 过程：

\[
Z_{n+1}=\sum_{i=1}^{Z_n}\xi_{n,i},
\]

后代生成函数

\[
f(s)=E[s^\xi].
\]

若 \(Z_0=1\)，则 \(Z_n\) 的生成函数为 \(f_n(s)\)，即 \(f\) 的 \(n\) 次迭代。

灭绝概率

\[
q=P(\exists n:Z_n=0)
\]

是方程

\[
f(s)=s,\quad s\in[0,1]
\]

的最小根。

若 \(m=E[\xi]=f'(1)\)：

- \(m\le1\) 且非退化时，通常 \(q=1\)；
- \(m>1\) 时，\(q<1\)。

均值：

\[
E[Z_n]=Z_0m^n.
\]

当 \(m>0\) 时，

\[
W_n=\frac{Z_n}{m^n}
\]

是自然滤过下的非负鞅。这是分支过程与鞅的关键连接。

## 8. 连续时间 Markov 链

### 8.1 生成矩阵

有限状态 CTMC 的生成矩阵 \(Q=(q_{ij})\) 满足：

\[
q_{ij}\ge0\quad(i\ne j),\qquad
q_{ii}=-\sum_{j\ne i}q_{ij}.
\]

在状态 \(i\) 的停留时间为

\[
\operatorname{Exp}(-q_{ii}),
\]

跳到 \(j\ne i\) 的条件概率为

\[
\frac{q_{ij}}{-q_{ii}}.
\]

### 8.2 转移半群

\[
P(t+s)=P(t)P(s),\qquad P(0)=I.
\]

Kolmogorov 方程：

\[
P'(t)=QP(t)=P(t)Q.
\]

有限状态时：

\[
P(t)=e^{tQ}.
\]

平稳分布：

\[
\pi Q=0,\qquad \sum_i\pi_i=1.
\]

### 8.3 生灭过程

从 \(i\) 到 \(i+1\) 的速率为 \(\lambda_i\)，到 \(i-1\) 的速率为 \(\mu_i\)。若平稳分布存在，常用局部平衡：

\[
\pi_i\lambda_i=\pi_{i+1}\mu_{i+1}.
\]

于是

\[
\pi_n=\pi_0\prod_{k=0}^{n-1}\frac{\lambda_k}{\mu_{k+1}},
\]

并由总和是否有限判断能否归一化。

## 9. 平稳过程

### 9.1 严平稳与宽平稳

严平稳：任意有限维分布在时间平移后不变。

宽平稳（弱平稳）：

\[
E[X_t]=m,
\qquad
\operatorname{Cov}(X_{t+h},X_t)=C(h).
\]

若严平稳过程二阶矩存在，则它宽平稳；反向一般不成立。Gaussian 过程中，均值常数且协方差只依赖时差可推出严平稳。

### 9.2 协方差检查

实值宽平稳过程的协方差满足：

\[
C(-h)=C(h),\qquad |C(h)|\le C(0).
\]

对任意 \(t_1,\ldots,t_n\) 和系数 \(a_i\)：

\[
\sum_{i,j}a_ia_jC(t_i-t_j)\ge0.
\]

一个看似合理的函数若不满足半正定性，就不是合法协方差函数。

### 9.3 遍历性

均值遍历的典型目标：

\[
\frac1T\int_0^TX_t\,dt\to E[X_0].
\]

不能仅由平稳性推遍历性。常用二阶判据通过时间平均方差趋于 0 来验证，例如协方差足够快衰减。

### 9.4 功率谱

在一组固定的 Fourier 规范下，功率谱密度与自协方差互为 Fourier 变换：

\[
S(\omega)=\int_{-\infty}^{\infty}C(\tau)e^{-i\omega\tau}\,d\tau,
\]

\[
C(\tau)=\frac1{2\pi}\int_{-\infty}^{\infty}S(\omega)e^{i\omega\tau}\,d\omega.
\]

必须始终使用同一 \(2\pi\) 规范，并检查：

\[
S(\omega)\ge0,\qquad
C(0)=\frac1{2\pi}\int S(\omega)\,d\omega.
\]

### 9.5 最优线性预测

用过去 \(X_{t_1},\ldots,X_{t_n}\) 预测 \(X_t\)：

\[
\widehat X_t=\sum_{i=1}^na_iX_{t_i}.
\]

正交原理：

\[
E[(X_t-\widehat X_t)X_{t_j}]=0.
\]

因此系数满足 Toeplitz 型正规方程

\[
\sum_i a_iC(t_i-t_j)=C(t-t_j).
\]

解后检查协方差矩阵是否奇异；奇异时使用广义解并说明预测是否唯一。

## 10. Brown 运动

### 10.1 定义与联合分布

标准 Brown 运动 \(B_t\) 满足：

- \(B_0=0\)；
- 独立增量；
- \(B_t-B_s\sim N(0,t-s)\)；
- 样本路径几乎处处连续。

于是

\[
E[B_t]=0,\qquad
\operatorname{Cov}(B_s,B_t)=\min(s,t).
\]

有限维分布联合 Gaussian，因此许多条件分布只需算均值和协方差。

### 10.2 缩放与反射

缩放：

\[
\left\{\frac1{\sqrt c}B_{ct}\right\}_{t\ge0}
\stackrel d=
\{B_t\}_{t\ge0}.
\]

对 \(a>0\)：

\[
P\!\left(\max_{0\le s\le t}B_s\ge a\right)
=2P(B_t\ge a)
=2\left[1-\Phi\!\left(\frac a{\sqrt t}\right)\right].
\]

首次到达

\[
\tau_a=\inf\{t:B_t=a\}
\]

满足

\[
P(\tau_a\le t)
=2\left[1-\Phi\!\left(\frac a{\sqrt t}\right)\right].
\]

### 10.3 Brown 桥

标准 Brown 桥可写为

\[
\beta_t=B_t-tB_1,\qquad 0\le t\le1.
\]

\[
E[\beta_t]=0,\qquad
\operatorname{Cov}(\beta_s,\beta_t)=\min(s,t)-st.
\]

它也等价于 Brown 运动在 \(B_1=0\) 条件下的过程分布。

### 10.4 二次变差

沿网格变细：

\[
\sum_k(B_{t_{k+1}}-B_{t_k})^2\to t.
\]

因此形式规则为

\[
(dB_t)^2=dt,\qquad dt\,dB_t=0,\qquad (dt)^2=0.
\]

这解释了普通链式法则为何失效。

## 11. Itô 积分与 SDE

### 11.1 可积条件与等距

若 \(H_t\) 适应/可预测且

\[
E\int_0^T H_t^2\,dt<\infty,
\]

则 Itô 积分存在，且

\[
E\left[\int_0^T H_t\,dB_t\right]=0,
\]

\[
E\left[\left(\int_0^T H_t\,dB_t\right)^2\right]
=E\int_0^T H_t^2\,dt.
\]

过程

\[
M_t=\int_0^tH_s\,dB_s
\]

是平方可积鞅。

### 11.2 Itô 公式

若

\[
dX_t=b(t,X_t)\,dt+\sigma(t,X_t)\,dB_t
\]

且 \(f\in C^{1,2}\)，则

\[
df(t,X_t)
=\left(f_t+b f_x+\frac12\sigma^2f_{xx}\right)dt
+\sigma f_x\,dB_t.
\]

必检项：\(\frac12\sigma^2f_{xx}dt\)。

### 11.3 常用构造

取 \(f(x)=x^2\)：

\[
d(B_t^2)=2B_t\,dB_t+dt,
\]

故

\[
B_t^2-t
\]

是鞅。

取

\[
f(t,x)=\exp\left(\theta x-\frac12\theta^2t\right),
\]

得到指数鞅

\[
\exp\left(\theta B_t-\frac12\theta^2t\right).
\]

### 11.4 线性 SDE 与几何 Brown 运动

\[
dX_t=(a(t)X_t+f(t))dt+(b(t)X_t+g(t))dB_t
\]

用随机积分因子求解；结果必须代回验证。

几何 Brown 运动：

\[
dX_t=\mu X_tdt+\sigma X_tdB_t,\qquad X_0>0.
\]

对 \(\log X_t\) 用 Itô 公式：

\[
X_t=X_0\exp\left[\left(\mu-\frac12\sigma^2\right)t+\sigma B_t\right].
\]

注意 \(\log X_t\) 的漂移为 \(\mu-\sigma^2/2\)，不是 \(\mu\)。

## 12. 鞅模块

本节是一级能力，不能因课件略去而省略。

### 12.1 条件期望基础

对 \(\sigma\)-代数 \(\mathcal G\)，条件期望 \(E[X\mid\mathcal G]\) 满足：

- \(\mathcal G\)-可测；
- 可积；
- 对任意 \(A\in\mathcal G\)，

\[
\int_AE[X\mid\mathcal G]\,dP=\int_AX\,dP.
\]

塔式性质：

\[
\mathcal H\subseteq\mathcal G
\quad\Longrightarrow\quad
E[E[X\mid\mathcal G]\mid\mathcal H]=E[X\mid\mathcal H].
\]

### 12.2 定义检查清单

离散时间 \((M_n,\mathcal F_n)\) 为鞅，当且仅当：

1. \(M_n\) 对 \(\mathcal F_n\) 适应；
2. \(E|M_n|<\infty\)；
3. \(E[M_{n+1}\mid\mathcal F_n]=M_n\)。

连续时间用

\[
E[M_t\mid\mathcal F_s]=M_s,\qquad s\le t.
\]

次鞅与上鞅分别把等号改为 \(\ge\) 与 \(\le\)。

只有 \(E[M_n]\) 为常数不够，因为无条件期望看不到“给定过去后的漂移”。

### 12.3 鞅差与变换

鞅差：

\[
D_n=M_n-M_{n-1},\qquad E[D_n\mid\mathcal F_{n-1}]=0.
\]

若 \(H_n\) 是可预测的，即 \(H_n\) 对 \(\mathcal F_{n-1}\) 可测，并满足适当可积条件，则

\[
(H\cdot M)_n=\sum_{k=1}^nH_k(M_k-M_{k-1})
\]

仍是鞅。关键是“下注额由过去决定”，不能偷看当前增量。

### 12.4 标准构造模板

1. 独立零均值和：

\[
S_n=\sum_{k=1}^nX_k.
\]

2. 补偿平方：

\[
S_n^2-n\sigma^2
\]

（\(X_k\) i.i.d.，均值 0，方差 \(\sigma^2\)）。

3. Doob 鞅：

\[
M_n=E[Y\mid\mathcal F_n].
\]

4. Markov 调和函数：

若

\[
h(i)=\sum_jp_{ij}h(j),
\]

则 \(h(X_n)\) 是鞅。

5. 补偿 Poisson：

\[
N_t-\lambda t.
\]

6. Brown 标准鞅：

\[
B_t,\qquad B_t^2-t,\qquad
\exp(\theta B_t-\theta^2t/2).
\]

7. 分支归一化：

\[
Z_n/m^n.
\]

### 12.5 Jensen 与凸函数

若 \(M_n\) 是鞅，\(\varphi\) 凸，且可积条件成立，则

\[
\varphi(M_n)
\]

通常是次鞅，因为

\[
E[\varphi(M_{n+1})\mid\mathcal F_n]
\ge \varphi(E[M_{n+1}\mid\mathcal F_n])
=\varphi(M_n).
\]

### 12.6 停时

随机时间 \(\tau\) 是停时，当

\[
\{\tau\le n\}\in\mathcal F_n
\]

（连续时间同理）。首次到达时间通常是停时；依赖未来最后一次访问的时间通常不是停时。

停止过程：

\[
M_{n\wedge\tau}
\]

在适当条件下仍是鞅。

### 12.7 可选停止：安全调用规则

不能把

\[
E[M_\tau]=E[M_0]
\]

当作无条件公式。常用足够条件包括：

- \(\tau\) 有界；
- \(M_{n\wedge\tau}\) 被某可积随机变量一致控制；
- 鞅一致可积；
- 某些离散情形下，鞅增量一致有界且 \(E\tau<\infty\)。

安全流程：

1. 先对 \(\tau_n=\tau\wedge n\) 使用有界停时结论；
2. 得到 \(E[M_{\tau_n}]=E[M_0]\)；
3. 单独用支配收敛、一致可积或其他定理令 \(n\to\infty\)；
4. 若无法验证极限交换条件，只保留截断结论。

### 12.8 赌徒破产

对简单对称随机游走 \(S_n\)，从 0 出发，在 \(-a\) 与 \(b\) 停止：

\[
\tau=\inf\{n:S_n\in\{-a,b\}\}.
\]

对鞅 \(S_n\) 用可选停止：

\[
P(S_\tau=b)=\frac{a}{a+b}.
\]

再对 \(S_n^2-n\)：

\[
E[\tau]=ab.
\]

必须说明停时条件，例如先截断并利用有限区间吸收链性质完成极限。

### 12.9 Wald 恒等式

若 \(X_i\) i.i.d. 可积，\(\tau\) 是相对于自然滤过的停时，且满足适当可积/交换条件，则

\[
E\left[\sum_{i=1}^{\tau}X_i\right]
=E[\tau]E[X_1].
\]

不要在 \(\tau\) 依赖未来、\(E\tau=\infty\) 或和不可积时直接使用。

### 12.10 鞅收敛

非负鞅是统一 \(L^1\) 有界的次/上鞅框架中的重要对象，典型结论是几乎处处收敛；但要推出 \(L^1\) 收敛或保持期望，通常还需要一致可积。不能从“几乎处处收敛”直接推出“期望可交换极限”。

## 13. 混合题的标准打法

### 13.1 Poisson + 鞅

若目标涉及 \(N_t\) 的停时或累积报酬：

1. 构造补偿过程 \(M_t=N_t-\lambda t\)；
2. 明确自然滤过；
3. 核对停时和可选停止条件；
4. 再推 \(E[N_\tau]=\lambda E[\tau]\)。

### 13.2 Markov + 鞅

首达概率可同时用：

- 首步递推；
- 构造调和函数 \(h\) 使 \(h(X_{n\wedge\tau})\) 为鞅。

两条方法应给出相同边值问题。

### 13.3 Brown + 停时

首次到达/退出问题：

- 用 \(B_t\) 求命中概率；
- 用 \(B_t^2-t\) 求期望退出时间；
- 用指数鞅求带漂移或 Laplace 变换；
- 每次都先截断停时并验证极限。

### 13.4 SDE + 鞅

对 \(X_t\) 找 \(f(t,X_t)\)，使 Itô 公式中的 \(dt\) 漂移消失，即解

\[
f_t+b f_x+\frac12\sigma^2f_{xx}=0.
\]

此时 \(f(t,X_t)\) 成为局部鞅；要升级为真鞅，还需可积性或一致可积性检查。

## 14. 常见错误清单

- 把 \(N(t)\) 的不同时间取值当成独立；
- 非齐次 Poisson 仍用 \(\lambda(t-s)\)；
- 复合 Poisson 方差漏项；
- 只看 \(P\) 的特征值 1 就草率给出唯一平稳分布；
- 忽略 Markov 链周期；
- 灭绝概率取了 \(f(s)=s\) 的错误根；
- 把平稳等同于遍历；
- 功率谱与协方差的 \(2\pi\) 规范前后不一致；
- Brown 条件分布不用联合 Gaussian 协方差而凭直觉；
- Itô 公式漏掉二阶修正；
- 只因期望恒定便判鞅；
- 只因随机时间有限便判停时；
- 无条件使用可选停止；
- 把局部鞅直接当成真鞅。

## 15. 竞赛答案模板

建议输出：

```text
1. 模型识别
   过程家族、时间/状态空间、初始条件、参数、自然滤过。

2. 定理条件
   本题满足哪些独立性、齐次性、Markov性、平稳性、可积性或停时条件。

3. 主推导
   写出增量分布/递推/矩阵方程/生成函数/Itô展开/鞅构造。

4. 结论
   精确式 + 参数范围；如需数值，再给近似。

5. 验证
   至少两项：概率范围、归一化、边界、矩阵行和、极限、均值方差、
   协方差半正定、SDE代回、停时条件。
```

## 16. 仓库内参考与溯源

本文件已经包含运行和交接所需的完整知识，不依赖原始 PDF。仓库内的可访问证据包括：

- `skill.json`：运行时知识卡；
- `references/coverage_map.md`：知识章节与回归题覆盖矩阵；
- `data/eval_datasets/stochastic_processes_skill_regression.jsonl`：原创题目、答案和推导；
- `tests/test_stochastic_process_skill.py`：加载、路由、提示注入和覆盖测试。

教材与课件名称只作为离线溯源信息，不是运行时 source，也不要求随仓库分发。整理内容仅保留标准数学定义、公式、原创解题规程和原创回归题，不复制教材大段原文。

详细对应关系见 `references/coverage_map.md`。
