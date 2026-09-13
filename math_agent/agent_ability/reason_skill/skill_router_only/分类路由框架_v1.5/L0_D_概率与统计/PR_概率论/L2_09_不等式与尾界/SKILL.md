# 不等式与尾界调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`PR_概率论`
- **二级子域名称**：`不等式与尾界`
- **教材对应单元**：`不等式与尾界`
- **核心关键词**：Markov不等式, Chebyshev不等式, Cantelli单侧不等式, Chernoff界, Hoeffding不等式, Jensen不等式, Cauchy-Schwarz不等式, Lyapunov不等式, 集中不等式, 大偏差

## 二、基础通法清单 (Base Methods)
- **Markov 不等式（非负随机变量一阶矩尾界）**
- **Chebyshev 不等式与 Cantelli 单侧改进**
- **Chernoff/Hoeffding 指数尾界（矩生成函数法）**
- **Jensen 不等式与凸性放缩**
- **Cauchy-Schwarz、Hölder 与 Lyapunov 矩不等式**

## 三、常见解题误区与避坑指南 (Pitfalls)
- Markov 不等式要求随机变量非负，直接套用在可正可负的随机变量上会得到错误或无效的界；
- Chebyshev 双侧界 $P(|X-\mu|\ge\varepsilon)\le \sigma^2/\varepsilon^2$ 是粗糙上界，单侧大偏差应改用 Cantelli 单侧不等式，否则界过松；
- Chernoff 界要求矩生成函数 $M(t)=E[e^{tX}]$ 在某个 $t>0$ 存在，Cauchy 等重尾分布无矩生成函数，指数尾界失效；
- Jensen 不等式方向依赖凸/凹，$\phi$ 为凹函数时不等号反号，极易写反；
- 用 Hölder / Cauchy-Schwarz 时须确认相关矩存在，且等号仅在变量几乎必然线性相关时取到；
- 求尾界时混淆"期望上界"与"概率上界"，忘记先把 $P(X\ge a)$ 转化为对非负函数（如 $X$、$(X-\mu)^2$、$e^{tX}$）取期望再放缩。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Markov与Chebyshev不等式尾界.md`](references/Markov与Chebyshev不等式尾界.md) | Markov/Chebyshev/Cantelli 矩条件尾界放缩 | 求 P(X≥a) 或 P(\|X-μ\|≥ε) 的矩上界、kσ 准则、单侧 Chebyshev、方差已知求概率界 |
| [`Chernoff与Hoeffding指数尾界.md`](references/Chernoff与Hoeffding指数尾界.md) | 矩生成函数指数尾界与集中不等式 | 独立有界变量和、大偏差指数界 exp(-cn)、Chernoff 界、Hoeffding 不等式、尾部概率指数衰减 |
| [`Jensen与Cauchy-Schwarz不等式及概率不等式综合.md`](references/Jensen与Cauchy-Schwarz不等式及概率不等式综合.md) | 凸性/内积型概率不等式与矩比较 | 证明 E[φ(X)] 与 φ(E[X]) 大小、\|Cov(X,Y)\|≤σ_x σ_y、E[X²]≥(E[X])²、Lyapunov 矩单调性 |


## 三、实战技能卡列表 (References)
- [Chernoff与Hoeffding指数尾界](references/Chernoff与Hoeffding指数尾界.md)
- [Jensen与Cauchy-Schwarz不等式及概率不等式综合](references/Jensen与Cauchy-Schwarz不等式及概率不等式综合.md)
- [Markov与Chebyshev不等式尾界](references/Markov与Chebyshev不等式尾界.md)
- [不等式与尾界核心定理与标准化推导](references/不等式与尾界核心定理与标准化推导.md)
