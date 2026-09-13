# 指数族分布与GLM三要素及连接函数

## 板块 1：核心定理与公式闭式
1. **指数族分布**：$Y$ 的概率（密度）函数可写成
   $$f(y;\theta,\phi) = \exp\left\{\frac{y\theta - b(\theta)}{a(\phi)} + c(y,\phi)\right\}$$
   - $\theta$ 为自然参数 (natural parameter)，$\phi$ 为离差参数 (dispersion parameter)；
   - 关键恒等式：$E[Y] = b'(\theta)$，$\mathrm{Var}(Y) = b''(\theta)a(\phi)$；
   - 正态族：$b(\theta) = \theta^2/2$，$a(\phi) = \phi = \sigma^2$；二项族：$b(\theta) = \log(1+e^\theta)$，$a(\phi) = 1$；Poisson 族：$b(\theta) = e^\theta$，$a(\phi) = 1$。
2. **GLM 三要素**：
   - **随机成分**：$Y_i \sim$ 指数族，$E[Y_i] = \mu_i$；
   - **系统成分**：线性预测子 $\eta_i = x_i^T\beta$；
   - **连接函数**：单调可微函数 $g$，$\eta_i = g(\mu_i)$，$\mu_i = g^{-1}(\eta_i)$。
3. **规范连接 (Canonical Link)**：使 $\theta = \eta$ 的连接称为规范连接：
   | 分布 | $b(\theta)$ | $E[Y]=\mu=b'(\theta)$ | 规范连接 $\eta = g(\mu)$ |
   |---|---|---|---|
   | 正态 | $\theta^2/2$ | $\mu = \theta$ | 恒等 $\eta = \mu$ |
   | 二项 | $\log(1+e^\theta)$ | $\mu = \frac{e^\theta}{1+e^\theta}$ | Logit $\eta = \log\frac{\mu}{1-\mu}$ |
   | Poisson | $e^\theta$ | $\mu = e^\theta$ | Log $\eta = \log \mu$ |
4. **方差函数**：$\mathrm{Var}(Y_i) = \phi \cdot V(\mu_i)/w_i$，其中 $V(\mu) = b''(\theta(\mu))$。正态 $V(\mu) \equiv 1$，二项 $V(\mu) = \mu(1-\mu)$，Poisson $V(\mu) = \mu$。
5. **充分统计量**：指数族中 $\sum_i y_i x_i$ 是 $\beta$ 的充分统计量（自然指数族的标准结论）。

## 板块 2：判定条件与触发特征
- 题面给出 $f(y;\theta,\phi)$ 的指数族形式，要求读出 $b(\theta)$、自然参数或推导 $E[Y]$、$\mathrm{Var}(Y)$；
- 问 GLM 的三个成分、连接函数是否为规范连接；
- 识别某分布（二项/Poisson/正态）对应的连接函数与方差函数。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写成指数族形式**：把给定密度整理为 $\exp\{(y\theta - b(\theta))/a(\phi) + c(y,\phi)\}$，读出 $\theta$、$b$、$a$、$c$；
2. **求矩**：对 $\theta$ 求导 $K'(\theta) = E[Y]$，$K''(\theta) = \mathrm{Var}(Y)/a(\phi)$（用累积量生成函数 $K(\theta) = b(\theta)/a(\phi)$ 的性质）；
3. **定连接**：由 $\mu = b'(\theta)$ 反解 $\theta = (b')^{-1}(\mu)$，规范连接即 $\eta = \theta$；
4. **写方差函数**：$V(\mu) = b''(\theta(\mu))$，方差 $\mathrm{Var}(Y) = \phi V(\mu)$；
5. **应用**：对给定分布代回各要素，给出 GLM 完整设定。

## 板块 4：反例与边界陷阱
- **反例（非规范连接）**：Poisson 回归若用恒等连接 $\eta = \mu$（非规范），则 $\mu = x^T\beta$ 可能为负，违反 $\mu > 0$；规范连接 $\eta = \log\mu$ 保证 $\mu = e^{x^T\beta} > 0$。非规范连接拟合仍有效但无"充分统计量降维"的便利；
- **陷阱**：$E[Y] = b'(\theta)$、$\mathrm{Var}(Y) = b''(\theta)a(\phi)$——$b$ 对 $\theta$ 求导，$a(\phi)$ 作为乘子，不要把 $a(\phi)$ 也放进求导里；
- **陷阱**：二项族的规范连接是 Logit，不是 Probit；Probit 是非规范连接（$\eta = \Phi^{-1}(\mu)$），两者参数值不可直接比较；
- **陷阱**：方差函数 $V(\mu)$ 与离差参数 $\phi$ 的区别——$V(\mu)$ 只依赖均值，$\phi$ 是独立的尺度参数（正态中 $\phi = \sigma^2$）。

## 板块 5：经典竞赛范例
**题目**：二项分布 $Y \sim \mathrm{Bin}(m, \pi)$（固定 $m$），写出其指数族形式并求规范连接。
**破局证明**：
1. 密度：$f(y) = \binom{m}{y}\pi^y(1-\pi)^{m-y} = \exp\left\{y\log\frac{\pi}{1-\pi} + m\log(1-\pi) + \log\binom{m}{y}\right\}$；
2. 对照指数族：$\theta = \log\frac{\pi}{1-\pi}$，$b(\theta) = m\log(1+e^\theta)$，$a(\phi) = 1$，$c(y) = \log\binom{m}{y}$；
3. $E[Y] = b'(\theta) = m\frac{e^\theta}{1+e^\theta} = m\pi$，$\mathrm{Var}(Y) = b''(\theta) = m\frac{e^\theta}{(1+e^\theta)^2} = m\pi(1-\pi)$；
4. 规范连接：$\eta = \theta = \log\frac{\pi}{1-\pi}$，即 Logit 连接。

**题目（矩恒等式）**：Poisson 族 $b(\theta) = e^\theta$，求 $E[Y]$、$\mathrm{Var}(Y)$ 与规范连接。
**破局证明**：
1. $E[Y] = b'(\theta) = e^\theta = \mu$；$\mathrm{Var}(Y) = b''(\theta) = e^\theta = \mu$（Poisson 均值等于方差）；
2. 反解 $\theta = \log\mu$，规范连接 $\eta = \log\mu$（Log 连接）；
3. 方差函数 $V(\mu) = \mu$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
th = sp.symbols('theta', positive=True)
# 二项族 b(theta) = log(1 + e^theta), 规范化 m=1
b = sp.log(1 + sp.exp(th))
mu = sp.simplify(sp.diff(b, th))          # E[Y] = b'(theta) = sigmoid(theta)
assert sp.simplify(mu - sp.exp(th) / (1 + sp.exp(th))) == 0
v = sp.simplify(sp.diff(b, th, 2))        # Var(Y) = b''(theta)
assert sp.simplify(v - mu * (1 - mu)) == 0   # = mu(1-mu)
# Poisson 族 b(theta) = e^theta
b2 = sp.exp(th)
mu2 = sp.diff(b2, th)
assert sp.simplify(mu2 - sp.exp(th)) == 0
assert sp.simplify(sp.diff(b2, th, 2) - sp.exp(th)) == 0   # 均值=方差
# 规范连接: theta 用 mu 反解
mu_s = sp.symbols('mu', positive=True)
theta_of_mu = sp.solve(sp.Eq(mu_s, sp.exp(th) / (1 + sp.exp(th))), th)[0]
assert sp.simplify(theta_of_mu - sp.log(mu_s / (1 - mu_s))) == 0   # logit
print("✅ 指数族矩恒等式与规范连接(logit/log)断言成立")
```
