# Markov与Chebyshev不等式尾界

## 板块 1：核心定理与公式闭式
1. **Markov 不等式**：设 $X$ 为**非负**随机变量，$a > 0$，则
   $$P(X \ge a) \le \frac{E[X]}{a}$$
   （更一般地，对非负增函数 $g$：$P(X \ge a) \le \frac{E[g(X)]}{g(a)}$。）
2. **Chebyshev 不等式**：设 $E[X]=\mu$、$\text{Var}(X)=\sigma^2<\infty$，则对任意 $\varepsilon>0$
   $$P\big(|X-\mu| \ge \varepsilon\big) \le \frac{\sigma^2}{\varepsilon^2}$$
   等价地，$P\big(|X-\mu| \ge k\sigma\big) \le \frac{1}{k^2}$（$k\sigma$ 准则）。
3. **Cantelli 单侧 Chebyshev 不等式**：设 $E[X]=\mu$、$\text{Var}(X)=\sigma^2$，则对 $a>0$
   $$P(X - \mu \ge a) \le \frac{\sigma^2}{\sigma^2 + a^2}, \qquad P(X - \mu \le -a) \le \frac{\sigma^2}{\sigma^2 + a^2}$$
   单侧界约为双侧 Chebyshev 界的半，适用于非对称大偏差。
4. **矩生成放缩原理**：对非负增函数 $g$ 取期望后放缩：
   $$P(X\ge a) \le \inf_{t>0} \frac{E[e^{tX}]}{e^{ta}} \;\text{（联系板块2的 Chernoff 界）}$$

## 板块 2：判定条件与触发特征
- 题面只给**期望/方差**，要求"估计 $P(X\ge a)$ 或 $P(|X-\mu|\ge\varepsilon)$ 的**上界**"；
- 出现"切比雪夫不等式 / Markov 不等式 / $k\sigma$ 准则 / 方差已知求概率界"等关键词；
- 求非对称单侧尾概率（如 $P(X\ge a)$ 远大于 $P(X\le -b)$）时，双侧 Chebyshev 过松，应改用 Cantelli。

## 板块 3：标准推导/证明骨架 (CoT)
1. **确认可套用对象**：$X\ge 0$ 用 Markov；矩存在且方差有限用 Chebyshev；
2. **Markov 证明**：$E[X] = E[X\,\mathbf 1_{X\ge a}] + E[X\,\mathbf 1_{X<a}] \ge a\,P(X\ge a)$（因 $X\ge 0$），整理即得；
3. **Chebyshev 证明**：对非负变量 $(X-\mu)^2$ 用 Markov：$P((X-\mu)^2\ge \varepsilon^2) \le \frac{E[(X-\mu)^2]}{\varepsilon^2} = \frac{\sigma^2}{\varepsilon^2}$；
4. **Cantelli 证明**：对 $a>0$ 构造 $(X-\mu+a)^2 \ge a^2 \,\mathbf 1_{\{X-\mu\ge a\}}$，对两边取期望得 $\sigma^2 + a^2 \ge a^2 P(X-\mu\ge a)$，整理出单侧界；
5. **回代化简**：给出数值界，必要时说明"仅用矩信息可得的最紧一致界"。

## 板块 4：反例与边界陷阱
- **反例**：$X\sim U(0,1)$（$\mu=0.5,\ \sigma^2=1/12$），$P(X\ge 0.9)=0.1$。Markov 给出 $0.5/0.9\approx0.556$，Chebyshev 双侧给出 $0.0833/\varepsilon^2$；当 $\varepsilon=0.9$ 时界约 $0.103$——**这些界都只是上界而非精确值**，不能因"界过大"而误判不等式失效；
- **陷阱**：Markov 要求 $X\ge 0$；对标准正态 $Z$ 直接写 $P(Z\ge a)\le E[Z]/a=0$ 是无意义错误；
- **陷阱**：双侧 Chebyshev 用于单侧事件（$P(X\ge a)$）会浪费一半信息，应改用 Cantelli 单侧界；
- **陷阱**：等号几乎不取，Chebyshev 界在二点分布 $\pm$ 对称时取等，其余情形过松，题目若问"界是多少"应给出 $\sigma^2/\varepsilon^2$ 而非真实概率。

## 板块 5：经典竞赛范例
**题目**：设 $X$ 非负且 $E[X]=5$。证明 $P(X\ge 20)\le 1/4$；又设 $X$ 有方差 $9$、均值 $10$，求 $P(|X-10|\ge 6)$ 的 Chebyshev 上界。
**破局证明**：
1. Markov：$P(X\ge 20) \le \frac{E[X]}{20} = \frac{5}{20} = \frac{1}{4}$；
2. Chebyshev：$P(|X-10|\ge 6) \le \frac{9}{6^2} = \frac{9}{36} = \frac{1}{4}$；
3. $k\sigma$ 视角：$k = 6/3 = 2$，故 $P(|X-10|\ge 6)\le 1/4 = 1/k^2$。

**题目**：$X$ 均值 $0$、方差 $1$。求 $P(X \ge 4)$ 的 Cantelli 单侧上界。
**破局证明**：
1. Cantelli：$P(X\ge 4) = P(X-\mu \ge 4) \le \frac{\sigma^2}{\sigma^2 + 4^2} = \frac{1}{17} \approx 0.0588$；
2. 对比双侧 Chebyshev 上界 $1/16 = 0.0625$，单侧界更紧。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# X ~ U(0,1): mu=1/2, var=1/12, P(X>=9/10)=1/10
mu = sp.Rational(1, 2); var = sp.Rational(1, 12)
a = sp.Rational(9, 10)
true_p = sp.Rational(1, 10)
# Markov 上界
markov = mu / a
assert markov >= true_p, "Markov 上界应不小于真实概率"
# Chebyshev 双侧上界, eps=9/10
eps = sp.Rational(9, 10)
cheb = var / eps**2
assert cheb >= true_p, "Chebyshev 上界应不小于真实概率"
# Cantelli 单侧上界
cant = var / (var + a**2)
assert cant >= true_p, "Cantelli 上界应不小于真实概率"
assert cant < cheb, "Cantelli 单侧界应比双侧 Chebyshev 更紧"
# 比较紧度: Markov 0.556 > Cantelli 0.343 > Chebyshev 0.103 > true 0.1
print("Markov:", float(markov), " Cantelli:", float(cant), " Chebyshev:", float(cheb), " true:", float(true_p))
print("✅ Markov/Chebyshev/Cantelli 上界均不小于真实概率，且 Cantelli 严格更紧")
```
