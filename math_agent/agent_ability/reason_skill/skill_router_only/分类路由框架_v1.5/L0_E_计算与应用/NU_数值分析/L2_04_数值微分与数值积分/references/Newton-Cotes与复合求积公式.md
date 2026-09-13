# Newton-Cotes与复合求积公式

## 板块 1：核心定理与公式闭式
1. **梯形公式**：$\int_a^b f(x)dx \approx \frac{b-a}{2}[f(a)+f(b)]$，误差
   $$E_T = -\frac{(b-a)^3}{12}f''(\xi)$$
2. **Simpson 公式**：$\int_a^b f(x)dx \approx \frac{b-a}{6}\left[f(a)+4f\left(\frac{a+b}{2}\right)+f(b)\right]$，误差
   $$E_S = -\frac{(b-a)^5}{2880}f^{(4)}(\xi)$$
3. **Newton-Cotes 代数精度**：$n$ 阶（$n$ 个等距子区间、$n+1$ 个节点）公式在 $n$ 为偶数时代数精度 $n+1$，$n$ 为奇数时为 $n$。
4. **复合梯形/Simpson**（$h=(b-a)/n$）：
   $$T_n = \frac{h}{2}\left[f(a)+2\sum_{i=1}^{n-1}f(x_i)+f(b)\right],\quad E \approx -\frac{b-a}{12}h^2 f''(\xi)$$
   $$S_n = \frac{h}{3}\left[f(a)+4\sum_{\text{奇}}f+2\sum_{\text{偶}}f+f(b)\right],\quad E \approx -\frac{b-a}{180}h^4 f^{(4)}(\xi)\ (\text{$n$ 为偶数})$$

## 板块 2：判定条件与触发特征
- 题面要求推导梯形/Simpson 公式及其误差项；
- 给定误差容限求复合求积所需子区间数 $n$；
- 判断求积公式的代数精度（对 $x^k$ 精确验证到 $k=m$）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **梯形误差**：用一次插值余项 $\int_a^b \frac{f''(\xi_x)}{2}(x-a)(x-b)dx$，因 $(x-a)(x-b)\le 0$ 不变号，由积分中值定理得 $-\frac{(b-a)^3}{12}f''(\xi)$；
2. **Simpson 误差**：三次 Hermite 插值余项积分，结合对称性消去三次项（故代数精度达 3）；
3. **代数精度**：依次检验 $f=1,x,x^2,\dots$，找第一个不精确的幂次；
4. **复合公式误差**：各小区间误差求和，用积分中值定理合并。

## 板块 4：反例与边界陷阱
- **高次 Newton-Cotes 不稳定性**：$n\ge 8$ 时系数出现负值、舍入误差放大且出现 Runge 现象，故实际用复合低次而非高次 NC；
- **Simpson 要求 $n$ 为偶数**：复合 Simpson 每两小区间一组，$n$ 必须为偶数；
- **代数精度 ≠ 收敛阶**：代数精度刻画对多项式精确的次数，收敛阶刻画 $h\to0$ 时误差衰减速度，不可混用。

## 板块 5：经典竞赛范例
**题目**：用复合梯形公式计算 $\int_0^1 e^{-x^2}dx$，要求误差 $<10^{-4}$，求所需 $n$。
**解析**：
1. $f(x)=e^{-x^2}$，$f''(x)=(4x^2-2)e^{-x^2}$，在 $[0,1]$ 上 $|f''|\le 2$，取 $M_2=2$；
2. 误差界 $\frac{b-a}{12}h^2 M_2 = \frac{1}{12}\cdot\frac{1}{n^2}\cdot 2 = \frac{1}{6n^2} < 10^{-4}$；
3. $n^2 > \frac{1}{6\times10^{-4}} \approx 1666.7 \implies n > 40.8$，取 $n=41$；
4. 真值 $\int_0^1 e^{-x^2}dx \approx 0.746824$。

## 板块 6：numpy 验证断言代码
```python
import numpy as np
f = lambda x: np.exp(-x**2)
n = 41
x = np.linspace(0, 1, n+1)
h = 1.0/n
T = h*(0.5*f(x[0]) + np.sum(f(x[1:-1])) + 0.5*f(x[-1]))
exact = 0.746824132812427  # 高精度参考值
assert abs(T - exact) < 1e-4
print("✅ 复合梯形公式断言成立: T_41 = %.8f, 误差=%.2e" % (T, abs(T-exact)))
```
