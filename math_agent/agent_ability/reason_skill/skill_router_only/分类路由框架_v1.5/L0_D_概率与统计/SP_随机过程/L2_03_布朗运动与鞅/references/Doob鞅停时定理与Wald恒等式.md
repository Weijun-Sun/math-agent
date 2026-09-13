# 黄金实战技能卡：Doob鞅停时定理与Wald恒等式

## 板块 1：核心公理与参数化闭式公式
设 $(\Omega, \mathcal{F}, (\mathcal{F}_t), \mathbb{P})$ 为滤波概率空间，$M = (M_t)_{t \ge 0}$ 为鞅，$\tau$ 为停时。
1. **Doob 停时定理 (Optional Stopping Theorem)**：
   若满足以下任一条件：
   - $\tau$ 几乎必然有界（$\exists K < \infty, \tau \le K$）；
   - $M$ 一致可积（如 $M$ 为闭鞅 $M_t = \mathbb{E}[X|\mathcal{F}_t]$）；
   - $\mathbb{E}[\tau] < \infty$ 且增量有界 $\mathbb{E}[|M_{t+1}-M_t| | \mathcal{F}_t] \le c$。
   则：
   $$\mathbb{E}[M_\tau] = \mathbb{E}[M_0]$$

2. **常用构造性鞅族**：
   - 线性鞅：$M_t = W_t$（证明 $\mathbb{E}[W_\tau] = 0$）
   - 二次鞅：$M_t = W_t^2 - t$（证明 $\mathbb{E}[\tau] = \mathbb{E}[W_\tau^2]$）
   - 指数鞅：$M_t = \exp(\theta W_t - \frac{1}{2}\theta^2 t)$（求解出界时间 Laplace 变换 $\mathbb{E}[e^{-\lambda \tau}]$）

---

## 板块 2：特征触发信号与模式识别
- **触发词**：停时、破产问题 (Gambler's Ruin)、双边击中时 $\tau = \inf\{t: W_t \in \{-a, b\}\}$、平均出界时间 $\mathbb{E}[\tau]$。

---

## 板块 3：标准化推导思维链（CoT 骨架）
1. **步骤 1：定义停时**：$\tau = \inf\{t \ge 0 : W_t = -a \text{ 或 } W_t = b\}$，确定击中边界；
2. **步骤 2：对线性鞅应用停时定理**：
   $$\mathbb{E}[W_\tau] = (-a)P(W_\tau = -a) + b P(W_\tau = b) = 0 \implies P(W_\tau = b) = \frac{a}{a+b}$$
3. **步骤 3：对二次鞅应用停时定理**：
   $$\mathbb{E}[W_\tau^2 - \tau] = 0 \implies \mathbb{E}[\tau] = \mathbb{E}[W_\tau^2] = (-a)^2 \frac{b}{a+b} + b^2 \frac{a}{a+b} = ab$$

---

## 板块 4：典型陷阱与反例避坑指南
- ❌ **陷阱 1：无界停时在未满足一致可积时导致等式失效**
  考虑单边退出时 $\tau = \inf\{t: W_t = 1\}$。虽然 $\tau < \infty$ a.s.，但 $\mathbb{E}[W_\tau] = 1 \ne W_0 = 0$！
  原因在于 $\mathbb{E}[\tau] = \infty$，$W_t$ 在 $[0, \tau]$ 上不一致可积。必须通过截断停时 $\tau \wedge n$ 取极限验证。

---

## 板块 5：经典竞赛/资格考真题推演
- **【真题】** 设带漂移 Brown 运动 $X_t = \mu t + \sigma W_t$（$\mu > 0$），$\tau = \inf\{t \ge 0: X_t = a \text{ 或 } X_t = -b\}$（$a, b > 0$）。求击中上界 $a$ 的概率 $P(X_\tau = a)$。
- **【解答】**：
  构造指数鞅 $M_t = \exp(-\theta X_t)$，由 Itô 引理，当 $-\theta \mu + \frac{1}{2}\theta^2 \sigma^2 = 0 \implies \theta = \frac{2\mu}{\sigma^2}$ 时，$M_t$ 为鞅。
  应用 Doob 停时定理：$\mathbb{E}[M_\tau] = M_0 = 1$。
  $$p \cdot e^{-\theta a} + (1-p) \cdot e^{\theta b} = 1 \implies p = \frac{1 - e^{\theta b}}{e^{-\theta a} - e^{\theta b}} = \frac{e^{\frac{2\mu b}{\sigma^2}} - 1}{e^{\frac{2\mu(a+b)}{\sigma^2}} - 1}$$