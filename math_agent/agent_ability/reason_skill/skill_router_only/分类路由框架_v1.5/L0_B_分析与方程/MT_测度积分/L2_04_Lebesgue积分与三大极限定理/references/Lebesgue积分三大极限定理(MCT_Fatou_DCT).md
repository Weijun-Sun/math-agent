# Lebesgue积分三大极限定理(MCT_Fatou_DCT)

## 板块 1：核心定理与公式闭式
1. **Levi 单调收敛定理 (Monotone Convergence Theorem, MCT)**：
   设非负可测函数列 $0 \le f_1 \le f_2 \le \dots \le f_n \le \dots$ a.e. 逐点单调递增趋于 $f$。则：
   $$\lim_{n \to \infty} \int_E f_n d\mu = \int_E \lim_{n \to \infty} f_n d\mu = \int_E f d\mu$$
2. **Fatou 引理 (Fatou's Lemma)**：
   设非负可测函数列 $f_n \ge 0$ a.e.，则：
   $$\int_E \liminf_{n \to \infty} f_n d\mu \le \liminf_{n \to \infty} \int_E f_n d\mu$$
3. **Lebesgue 控制收敛定理 (Dominated Convergence Theorem, DCT)**：
   设可测函数列 $f_n \to f$ a.e.，且存在**非负可积控制函数** $g \in L^1(E)$ 满足 $|f_n(x)| \le g(x)$ a.e.，则 $f \in L^1(E)$ 且：
   $$\lim_{n \to \infty} \int_E f_n d\mu = \int_E f d\mu, \quad \lim_{n \to \infty} \int_E |f_n - f| d\mu = 0$$

## 板块 2：判定条件与触发特征
- 计算含参数积分极限 $\lim_{n \to \infty} \int_0^1 \frac{n x \sin(x/n)}{1 + n^2 x^2} dx$；
- 证明反常积分极限交换次序的合法性。

## 板块 3：标准推导/证明骨架 (CoT)
1. **求逐点极限函数**：计算 $f(x) = \lim_{n \to \infty} f_n(x)$ a.e.；
2. **构造全局可积控制函数 $g(x)$**：利用代数不等式（如 $\frac{x}{1+x^2} \le \frac{1}{2}$）证明 $|f_n(x)| \le g(x)$ 且 $\int g < \infty$；
3. **应用 DCT 定理直接交换极限与积分**；
4. **计算最终极限常数值**。

## 板块 4：反例与边界陷阱
- **无控制函数时质量逃逸反例**：$f_n(x) = n \mathbb{I}_{(0, 1/n)}(x)$。逐点极限 $f(x) \equiv 0$，但 $\int_0^1 f_n dx = 1 \ne \int 0 = 0$（因为控制函数为 $1/x \notin L^1$）。

## 板块 5：经典竞赛范例
**题目**：计算极限 $\lim_{n \to \infty} \int_0^\infty \frac{n \sin(x/n)}{x(1 + x^2)} dx$。
**解析**：
1. 逐点极限：因为 $\lim_{n \to \infty} \frac{\sin(x/n)}{x/n} = 1$，故被积函数逐点趋于 $f(x) = \frac{1}{1 + x^2}$；
2. 控制函数：利用不等式 $|\sin t| \le |t|$，有 $|\frac{n \sin(x/n)}{x(1+x^2)}| \le \frac{n (x/n)}{x(1+x^2)} = \frac{1}{1+x^2} = g(x)$；
3. 且 $\int_0^\infty \frac{1}{1+x^2} dx = \frac{\pi}{2} < \infty$，控制函数 $g \in L^1(0, \infty)$；
4. 由 Lebesgue 控制收敛定理：原极限 $= \int_0^\infty \frac{1}{1+x^2} dx = \frac{\pi}{2}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, n = sp.symbols('x n', positive=True)
fn = n * sp.sin(x/n) / (x * (1 + x**2))
lim_fn = sp.limit(fn, n, sp.oo)
assert lim_fn == 1 / (1 + x**2)
ans = sp.integrate(lim_fn, (x, 0, sp.oo))
assert ans == sp.pi / 2
print("✅ DCT 控制收敛定理积分极限验证成功: pi/2")
```
