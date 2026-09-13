# 黄金实战技能卡：Ito引理与随机微分方程SDE显式解

## 板块 1：核心公理与参数化闭式公式
设 $W_t$ 为标准一维 Brown 运动，其二次变差满足微分乘法表：
$$(dW_t)^2 = dt, \quad dW_t \cdot dt = 0, \quad (dt)^2 = 0$$

1. **一维 Itô 公式**：
   设 $X_t$ 为 Itô 过程 $dX_t = \mu(t, X_t) dt + \sigma(t, X_t) dW_t$，$f(t, x) \in C^{1,2}$，则：
   $$df(t, X_t) = \left( \frac{\partial f}{\partial t} + \mu \frac{\partial f}{\partial x} + \frac{1}{2} \sigma^2 \frac{\partial^2 f}{\partial x^2} \right) dt + \sigma \frac{\partial f}{\partial x} dW_t$$

2. **几何布朗运动 (GBM) 显式闭式**：
   $$dS_t = \mu S_t dt + \sigma S_t dW_t \implies S_t = S_0 \exp\left( \left(\mu - \frac{1}{2}\sigma^2\right)t + \sigma W_t \right)$$

3. **Ornstein-Uhlenbeck (OU) 过程显式闭式**：
   $$dX_t = -\theta(X_t - \mu) dt + \sigma dW_t \implies X_t = \mu + (X_0 - \mu)e^{-\theta t} + \sigma \int_0^t e^{-\theta(t-s)} dW_s$$

---

## 板块 2：特征触发信号与模式识别
- **触发词**：随机微分方程、Brown 运动积分、几何布朗运动、Ornstein-Uhlenbeck 均值回归、Itô 修正项、Feynman-Kac 公式。

---

## 板块 3：标准化推导思维链（CoT 骨架）
1. **步骤 1：选取对偶/变换函数 $f(t, X_t)$**（通常乘法型取对数 $\ln X_t$，线性型取积分因子 $e^{\theta t} X_t$）；
2. **步骤 2：严格计算三项偏导**：$\frac{\partial f}{\partial t}, \frac{\partial f}{\partial x}, \frac{\partial^2 f}{\partial x^2}$；
3. **步骤 3：应用 Itô 乘法表**，务必加上二阶项 $\frac{1}{2}\sigma^2 \frac{\partial^2 f}{\partial x^2} dt$；
4. **步骤 4：两边直接积分**，利用 Brown 运动初值 $W_0=0$ 给出闭式解与期望/方差。

---

## 板块 4：典型陷阱与反例避坑指南
- ❌ **陷阱 1：漏掉二阶修正项 $\frac{1}{2}\sigma^2$**
  若普通微积分认为 $d(\ln S_t) = \frac{dS_t}{S_t} = \mu dt + \sigma dW_t$，将导致漂移率高估 $\frac{1}{2}\sigma^2$！
- ❌ **陷阱 2：Stratonovich 积分与 Itô 积分混淆**
  Stratonovich 积分满足传统链式法则，但不是鞅；Itô 积分中 $\int_0^t W_s dW_s = \frac{1}{2}W_t^2 - \frac{1}{2}t$（多了 $-\frac{1}{2}t$ 鞅修正项）。

---

## 板块 5：经典竞赛/资格考真题推演
- **【真题】** 计算随机积分 $\int_0^t W_s dW_s$ 的显式表达式及期望与方差。
- **【解答】**：
  令 $f(x) = x^2$，则 $f'(x) = 2x, f''(x) = 2$。
  由 Itô 公式：$d(W_t^2) = 0 + 0 + \frac{1}{2}(1)^2(2) dt + 2W_t dW_t = dt + 2W_t dW_t$。
  两边从 $0$ 到 $t$ 积分：$W_t^2 - W_0^2 = t + 2 \int_0^t W_s dW_s$。
  由于 $W_0 = 0$，解得：
  $$\int_0^t W_s dW_s = \frac{1}{2} W_t^2 - \frac{1}{2} t$$
  其期望 $\mathbb{E}\left[ \frac{1}{2}W_t^2 - \frac{1}{2}t \right] = \frac{1}{2}t - \frac{1}{2}t = 0$。