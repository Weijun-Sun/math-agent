# Poincare回归定理与Birkhoff遍历定理

## 板块 1：核心定理与公式闭式
1. **Poincaré 回归定理 (Poincaré Recurrence Theorem)**：
   设 $(X, \mathcal{B}, \mu)$ 为有限测度保测动力系统（$\mu(X) < \infty$ 且 $\mu(T^{-1} A) = \mu(A)$）。
   对任意正测度集 $A \in \mathcal{B}$（$\mu(A) > 0$），$A$ 中几乎所有点 $x \in A$ 都会在 $T$ 的迭代下**无限次返回 $A$ 中**：
   $$\mu\left( \{x \in A \mid \exists n \ge 1, T^n x \in A\} \right) = \mu(A)$$
2. **Birkhoff 个体遍历定理 (Birkhoff's Pointwise Ergodic Theorem)**：
   若 $T$ 为概率保测变换，对任意可积函数 $f \in L^1(X, \mu)$，时间平均极限几乎处处存在：
   $$f^*(x) = \lim_{n \to \infty} \frac{1}{n} \sum_{k=0}^{n-1} f(T^k x) \quad \text{a.e. 存在且 } f^* \in L^1$$
   - 若 $T$ 是**遍历的 (Ergodic)**（即不变集只有零测或全测度集），则**时间平均等于空间平均**：
     $$\lim_{n \to \infty} \frac{1}{n} \sum_{k=0}^{n-1} f(T^k x) = \int_X f d\mu \quad \text{a.e.}$$
3. **圆周旋转变换遍历性**：
   $T_\alpha(x) = x + \alpha \pmod 1$ 是遍历的 $\iff \alpha$ 为**无理数**。

## 板块 2：判定条件与触发特征
- 题面给出多维环面平移、连分数 Gauss 变换或 Bernoulli 移位映射；
- 计算动力系统长时间统计频率。

## 板块 3：标准推导/证明骨架 (CoT)
1. **验证保测性**：证明 $\mu(T^{-1} E) = \mu(E)$；
2. **Fourier 分析验证遍历性**：将不变函数 $f(T x) = f(x)$ 展开为 Fourier 级数 $\sum c_n e^{2\pi i n (x+\alpha)} = \sum c_n e^{2\pi i n x}$，由 $\alpha$ 无理性知当 $n \ne 0$ 时 $e^{2\pi i n \alpha} \ne 1 \implies c_n = 0$，故 $f$ 必为常数；
3. **由 Birkhoff 定理直接得出时间平均极限等于空间积分**。

## 板块 4：反例与边界陷阱
- **无限测度空间 Poincaré 回归失效**：在实直线上的平移变换 $T(x) = x + 1$（Lebesgue 测度无限），点不断向右逃逸，**永远不会返回原区间**。

## 板块 5：经典竞赛范例
**题目**：设 $\alpha$ 为无理数。计算极限 $\lim_{n \to \infty} \frac{1}{n} \sum_{k=1}^n \sin^2(2\pi k \alpha)$。
**解析**：
1. 考虑圆周 $[0, 1)$ 上的无理旋转动力系统 $T(x) = x + \alpha \pmod 1$ 与标准 Lebesgue 测度 $\mu$；
2. 因为 $\alpha$ 为无理数，变换 $T$ 是遍历的；
3. 取函数 $f(x) = \sin^2(2\pi x) \in L^1[0, 1)$；
4. 由 Birkhoff 遍历定理，对起点 $x_0 = 0$，时间平均等于空间积分：
   $$\lim_{n \to \infty} \frac{1}{n} \sum_{k=1}^n \sin^2(2\pi k \alpha) = \int_0^1 \sin^2(2\pi x) dx = \int_0^1 \frac{1 - \cos(4\pi x)}{2} dx = \frac{1}{2}$$

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
f = sp.sin(2*sp.pi*x)**2
space_mean = sp.integrate(f, (x, 0, 1))
assert space_mean == 1/2
print("✅ Birkhoff 遍历定理空间平均积分断言成立: 1/2")
```
