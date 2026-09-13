# 最佳一致逼近与Chebyshev多项式

## 板块 1：核心定理与公式闭式
1. **Chebyshev 多项式（第一类）**：$T_n(x) = \cos(n\arccos x)$，$x\in[-1,1]$，三项递推
   $$T_0=1,\quad T_1=x,\quad T_{n+1}(x) = 2xT_n(x) - T_{n-1}(x)$$
   首项系数为 $2^{n-1}$（$n\ge1$）。
2. **极小性质**：在所有首一 $n$ 次多项式中，$2^{1-n}T_n(x)$ 在 $[-1,1]$ 上具有最小 ∞-范数：
   $$\min_{\deg P=n,\ \text{首一}}\max_{[-1,1]}|P(x)| = 2^{1-n}$$
   极值点在 $x_k = \cos\frac{k\pi}{n}$（$k=0,\dots,n$）交替取 $\pm 2^{1-n}$。
3. **Chebyshev 定理（交错点组）**：$p^*$ 是 $f\in C[a,b]$ 的最佳一致逼近多项式 $\iff$ 存在 $n+2$ 个点 $a\le x_0<\cdots<x_{n+1}\le b$，使误差 $f-p^*$ 交替取 $\pm E_n(f)$（$E_n(f)=\|f-p^*\|_\infty$）。
4. **Chebyshev 插值（最优节点）**：在 $[-1,1]$ 上取节点 $x_i = \cos\frac{(2i+1)\pi}{2(n+1)}$（Chebyshev 零点），使 $\prod|x-x_i|$ 最小，从而最小化 $\max|R_n|$，避免 Runge 现象。

## 板块 2：判定条件与触发特征
- 题面要求写出 $T_n(x)$ 表达式或证明其正交/极小性质；
- 求某函数在区间上的最佳一致逼近多项式（低阶）；
- 用 Chebyshev 节点改进插值精度、避免 Runge 现象。

## 板块 3：标准推导/证明骨架 (CoT)
1. **递推**：由 $\cos(n+1)\theta + \cos(n-1)\theta = 2\cos\theta\cos n\theta$ 代入 $x=\cos\theta$ 得递推式；
2. **极小性质**：反设存在首一 $P_n$ 使 $\|P_n\|_\infty < 2^{1-n}$，令 $Q = 2^{1-n}T_n - P_n$，在 $n+1$ 个交错点处 $Q$ 与 $2^{1-n}T_n$ 同号且交替变号，由中间值定理 $Q$ 至少 $n$ 个零点，但 $\deg Q\le n-1$，矛盾；
3. **Chebyshev 定理**：必要性由交错点组构造，充分性用反证结合线性方程组性质。

## 板块 4：反例与边界陷阱
- **等距节点不是最优**：等距节点在 $[-1,1]$ 上 $\prod|x-x_i|$ 远大于 Chebyshev 节点，导致 Runge 现象；
- **Chebyshev 多项式定义域**：$T_n$ 只在 $[-1,1]$ 上与 $\cos$ 对应，做 $[a,b]$ 问题需先线性变换 $x = \frac{a+b}{2}+\frac{b-a}{2}t$；
- **最佳一致逼近 ≠ 最小二乘**：一致逼近极小化 ∞-范数，最小二乘极小化 2-范数，二者结果不同。

## 板块 5：经典竞赛范例
**题目**：写出 $T_3(x)$，并说明 $2^{1-3}T_3(x)$ 是 $[-1,1]$ 上 ∞-范数最小的首一三次多项式。
**解析**：
1. $T_0=1, T_1=x, T_2=2x^2-1, T_3=4x^3-3x$；
2. 首一化为 $2^{1-3}T_3(x) = \frac{1}{4}(4x^3-3x) = x^3 - \frac34 x$；
3. 由极小性质，$\max_{[-1,1]}|x^3-\frac34x| = \frac14 = 2^{1-3}$，在 $x = \cos\frac{k\pi}{3}$（$k=0,1,2,3$）处交替取 $\pm\frac14$，故为最小。

## 板块 6：numpy 验证断言代码
```python
import numpy as np
# 验证 Chebyshev 递推 T_3(x) = 4x^3 - 3x
x = 0.5
T0, T1 = 1.0, x
T2 = 2*x*T1 - T0
T3 = 2*x*T2 - T1
assert abs(T3 - (4*x**3 - 3*x)) < 1e-15
assert abs(np.cos(3*np.arccos(x)) - T3) < 1e-15
# 验证极小性质: max |x^3 - 0.75x| = 0.25
xs = np.linspace(-1, 1, 10001)
assert abs(np.max(np.abs(xs**3 - 0.75*xs)) - 0.25) < 1e-12
print("✅ Chebyshev 递推与极小性质断言成立: T3(0.5)=%.6f" % T3)
```
