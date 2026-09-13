# 伊藤引理与几何布朗运动SDE解

## 板块 1：核心定理与公式闭式
1. **伊藤引理**：设 $dX_t=\mu_t dt+\sigma_t dW_t$，$f(t,x)\in C^{1,2}$，则
   $$df(t,X_t)=\Big(f_t+\mu f_x+\tfrac12\sigma^2 f_{xx}\Big)dt+\sigma f_x\,dW_t$$
   其中规则 $(dW)^2=dt$、$dt\,dW=0$、$(dt)^2=0$。
2. **$(dX)^2$ 展开**：$(dX)^2=\sigma^2(dW)^2+2\mu\sigma\,dt\,dW+\mu^2(dt)^2=\sigma^2 dt$。
3. **几何布朗运动**：$dS_t=\mu S_t dt+\sigma S_t dW_t$，取 $f=\ln S$：
   $$d(\ln S_t)=\Big(\mu-\frac{\sigma^2}{2}\Big)dt+\sigma dW_t,\qquad S_t=S_0\exp\Big((\mu-\tfrac{\sigma^2}{2})t+\sigma W_t\Big)$$
4. **鞅验证三件套**（自然滤子）：
   - $E[B_{t+s}\mid\mathcal{F}_t]=B_t$（$B_t$ 鞅）；
   - $E[B_{t+s}^2-t-s\mid\mathcal{F}_t]=B_t^2-t$（$B_t^2-t$ 鞅）；
   - $E[e^{\theta B_{t+s}-\theta^2(t+s)/2}\mid\mathcal{F}_t]=e^{\theta B_t-\theta^2 t/2}$（指数鞅）。
5. **对数正态均值**：$E[S_t]=S_0 e^{\mu t}$（指数期望含 $\sigma^2/2$ 补偿）。

## 板块 2：判定条件与触发特征
- 题面出现"伊藤引理 / 伊藤公式 / 随机微分方程 / SDE"；
- "几何布朗运动 / $dS/S$ / $d(\ln S)$ / 股票价格模型"；
- 求 SDE 的显式解、或对过程应用伊藤公式；
- 验证 $B_t$、$B_t^2-t$、指数鞅为鞅；
- 含 $\frac12\sigma^2 f_{xx}$ 二阶项与 $(dW)^2=dt$ 规则的题目。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写出 SDE 与 $f$**：识别 $\mu_t,\sigma_t$，选合适的 $f(t,x)$；
2. **算偏导**：$f_t,f_x,f_{xx}$；
3. **代入伊藤公式**：$df=(f_t+\mu f_x+\frac12\sigma^2 f_{xx})dt+\sigma f_x dW$；
4. **化简**（几何布朗）：$f=\ln S$ 得 $d(\ln S)=(\mu-\sigma^2/2)dt+\sigma dW$，积分得 $S_t$ 显式解；
5. **鞅验证**：用增量矩计算条件期望，补上补偿项（$B_t^2-t$ 的 $-t$、指数鞅的 $-\theta^2t/2$）。

## 板块 4：反例与边界陷阱
- **反例（丢二阶项）**：把 $df=f_tdt+f_xdX$ 当普通微积分，丢 $\frac12\sigma^2f_{xx}dt$——伊藤引理区别于普通微积分的全部要点；
- **陷阱**：$d(\ln S)\ne dS/S$，漏 $-\sigma^2/2$ 修正（这是通用推理最常错的点）；
- **陷阱**：$(dW)^2=dt$、$dt\,dW=0$、$(dt)^2=0$ 三条规则记错；
- **陷阱**：指数鞅漏补偿项 $-\theta^2t/2$（写 $e^{\theta B_t}$ 不是鞅）。

## 板块 5：经典竞赛范例
**题目**：股票价格 $dS_t=0.05S_t dt+0.3S_t dW_t$，$S_0=100$。求 $d(\ln S_t)$、$S_t$ 的显式解及 $E[S_1]$。
**解析**：
1. $f=\ln S$：$f_t=0,\ f_x=1/S,\ f_{xx}=-1/S^2$；
2. $d(\ln S)=\big(0.05-\frac12\cdot0.3^2\big)dt+0.3dW=(0.05-0.045)dt+0.3dW=0.005dt+0.3dW$；
3. $S_t=100\exp(0.005t+0.3W_t)$；
4. $E[S_1]=100 e^{0.05\cdot1}=100e^{0.05}\approx105.13$。

**题目**：证明 $B_t^2-t$ 是鞅。
**解析**：
1. $E[B_{t+s}^2\mid\mathcal{F}_t]=B_t^2+E[(B_{t+s}-B_t)^2]+2B_tE[\Delta B]=B_t^2+s$（独立增量）；
2. $E[B_{t+s}^2-(t+s)\mid\mathcal{F}_t]=B_t^2-t$，故为鞅。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
S, t, mu, sigma, W = sp.symbols('S t mu sigma W', positive=True)
# 几何布朗运动 dS=μS dt+σS dW: 伊藤引理 f=ln S
f = sp.log(S)
ft = sp.diff(f, t); fx = sp.diff(f, S); fxx = sp.diff(f, S, 2)
assert ft == 0
assert sp.simplify(fx) == 1/S
assert sp.simplify(fxx) == -1/S**2
# d(ln S) = (μ - σ²/2) dt + σ dW 的漂移核对
# df = (μ·S·fx + ½σ²S²·fxx)dt  (μ_t=μS, σ_t=σS)
drift = mu*S*fx + sp.Rational(1,2)*sigma**2*S**2*fxx
assert sp.simplify(drift - (mu - sigma**2/2)) == 0
# 对数正态均值 E[S_t]=S0 e^{μt}
import math
assert abs(100*math.exp(0.05*1) - 105.1271) < 1e-3
print("✅ 伊藤引理与几何布朗 −σ²/2 修正断言成立")
```
