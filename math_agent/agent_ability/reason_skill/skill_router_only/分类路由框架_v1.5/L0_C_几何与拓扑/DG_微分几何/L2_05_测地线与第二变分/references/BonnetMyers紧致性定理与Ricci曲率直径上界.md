# 技能卡：Bonnet-Myers紧致性定理与Ricci曲率直径上界

## 板块 1：核心公理与参数化闭式公式
1. **Bonnet-Myers 紧致性与直径定理**：
   设 $(M^n, g)$ 为完备连通的 $n$ 维 Riemann 流形。若其 Ricci 曲率满足一致正下界：
   $$\operatorname{Ric}(v, v) \ge rac{n-1}{R^2} \|v\|^2 \quad (orall v \in TM, \; R > 0)$$
   则 $M$ 的内蕴直径严格满足：
   $$\operatorname{diam}(M) \le \pi R$$
   由 Hopf-Rinow 定理，$M$ 必为**紧致流形**，且其基本群 $\pi_1(M)$ 为**有限群**。

2. **弧长与能量第二变分公式（证明核心骨架）**：
   设 $\gamma: [0, L] 	o M$ 为单位速极小测地线。取沿着 $\gamma$ 平行的 $n-1$ 个相互正交的法向单位向量场 $E_i(t)$。
   构造变分向量场 $V_i(t) = \sin\left(rac{\pi t}{L}ight) E_i(t)$，满足 $V_i(0)=V_i(L)=0$。
   弧长第二变分公式求和给出：
   $$\sum_{i=1}^{n-1} I(V_i, V_i) = \int_0^L \left[ (n-1)\left(rac{\pi}{L}ight)^2 \cos^2\left(rac{\pi t}{L}ight) - \operatorname{Ric}(\dot{\gamma}, \dot{\gamma})\sin^2\left(rac{\pi t}{L}ight) ight] dt$$
   代入 $\operatorname{Ric} \ge rac{n-1}{R^2}$ 得：
   $$\sum_{i=1}^{n-1} I(V_i, V_i) \le (n-1)rac{L}{2} \left[ \left(rac{\pi}{L}ight)^2 - rac{1}{R^2} ight]$$
   因 $\gamma$ 为极小测地线，必有 $I(V_i, V_i) \ge 0$。故 $\left(rac{\pi}{L}ight)^2 - rac{1}{R^2} \ge 0 \implies L \le \pi R$。

## 板块 2：特征触发信号与模式识别
- 题干出现 "$\operatorname{Ric}(v,v) \ge (n-1)/R^2$" 与 "完备 Riemann 流形直径" $	o$ 100% 触发 Bonnet-Myers 定理与 $L \le \pi R$。
- 题干要求从第二变分证明流形紧致性 $	o$ 100% 采用 $V_i(t)=\sin(\pi t/L)E_i(t)$。

## 板块 3：标准化推导思维链（CoT 骨架）
- **步骤 1【选取极小测地线】**：反设存在测地线长 $L > \pi R$，构造平行正交法向量场 $E_1, \dots, E_{n-1}$。
- **步骤 2【构造正弦变分场】**：选取 $V_i(t) = \sin(rac{\pi t}{L}) E_i(t)$ 并计算变分协变导数 $V_i'(t) = rac{\pi}{L}\cos(rac{\pi t}{L})E_i(t)$。
- **步骤 3【对指标求和并代入 Ricci 曲率】**：计算指数二次型 $\sum I(V_i, V_i) = rac{(n-1)L}{2}(rac{\pi^2}{L^2} - rac{1}{R^2})$。
- **步骤 4【得出极小性矛盾】**：若 $L > \pi R$ 则指标和 $< 0$，与测地线全局极小矛盾，导出 $\operatorname{diam}(M) \le \pi R$。

## 板块 4：典型陷阱与反例避坑指南
- ❌ 陷阱 1：仅断面曲率 $K \ge 0$ 或 $\operatorname{Ric} \ge 0$（非严格正）不能保证流形紧致（反例：欧氏空间 $\mathbb{R}^n$ $\operatorname{Ric}=0$ 非紧）。

## 板块 5：真题推演演练
- **真题**：证明若完备流形 $\operatorname{Ric} \ge (n-1)/R^2$，则 $\operatorname{diam}(M) \le \pi R$。
- **解答**：设 $p,q\in M$ 距离为 $L$。由 Hopf-Rinow 存在长为 $L$ 的极小测地线 $\gamma$。构造 $V_i = \sin(\pi t/L)E_i$。计算第二变分 $\sum I(V_i,V_i) = rac{(n-1)L}{2}(\pi^2/L^2 - 1/R^2)$。极小性要求非负，故 $L \le \pi R$。

## 板块 6：SymPy 符号验算脚本
```python
import sympy as sp
t, L, R = sp.symbols('t L R', positive=True)
integrand = (sp.pi/L)**2 * sp.cos(sp.pi*t/L)**2 - (1/R**2) * sp.sin(sp.pi*t/L)**2
val = sp.integrate(integrand, (t, 0, L))
print("第二变分积分值:", sp.simplify(val)) # L*(pi^2/L^2 - 1/R^2)/2
```
