# Fourier变换与卷积

## 板块 1：核心定理与公式闭式
1. **Fourier 变换**（$\mathbb R^n$）：
   $$\hat f(\xi)=\int_{\mathbb R^n} f(x)e^{-2\pi i x\cdot\xi}\,dx,\qquad f(x)=\int_{\mathbb R^n}\hat f(\xi)e^{2\pi i x\cdot\xi}\,d\xi$$
2. **Plancherel 定理**：$f\in L^1\cap L^2$ 时 $\|\hat f\|_{L^2}=\|f\|_{L^2}$，且 Fourier 变换可等距延拓到 $L^2$。
3. **卷积**：$(f*g)(x)=\int f(x-y)g(y)\,dy$，**卷积定理**：$\widehat{f*g}(\xi)=\hat f(\xi)\hat g(\xi)$。
4. **常用变换对**：
   $$\mathcal F[e^{-\pi x^2}](\xi)=e^{-\pi\xi^2}\ (\text{Gauss 自对偶}),\qquad \mathcal F[\chi_{[-1/2,1/2]}](\xi)=\frac{\sin(\pi\xi)}{\pi\xi}$$

## 板块 2：判定条件与触发特征
- 求具体函数的 Fourier 变换或两函数卷积；
- 用 Plancherel/Parseval 把时域积分化为频域积分；
- 热方程/扩散方程用 Fourier 变换解 PDE。

## 板块 3：标准推导/证明骨架 (CoT)
1. 直接积分求基本变换（Gauss 用配方法 + 复积分，方波用指数积分）。
2. 卷积定理：交换积分次序并作变量替换 $z=x-y$。
3. Parseval 恒等式：$\int f\bar g=\int\hat f\overline{\hat g}$（取 $f=g$ 得 Plancherel）。
4. 解 PDE：对空间变量 Fourier 变换 → 常微分方程 → 解出 $\hat u$ → 逆变换。

## 板块 4：反例与边界陷阱
- Fourier 变换要求 $f\in L^1$ 或 $L^2$（或缓增分布）；非绝对可积函数需分布意义。
- 卷积存在需可积性匹配（如一 $L^1$ 一 $L^\infty$），两个 $L^2$ 函数的卷积未必存在。
- 逐点逆变换公式要求额外正则（如 $f,\hat f\in L^1$），否则只在 $L^2$/几乎处处意义下成立。

## 板块 5：经典竞赛范例
**题目**：用 Plancherel 定理计算 $\displaystyle\int_{-\infty}^{\infty}\left(\frac{\sin(\pi x)}{\pi x}\right)^2 dx$。
**解析**：
1. 取 $f=\chi_{[-1/2,1/2]}$，其 Fourier 变换 $\hat f(\xi)=\frac{\sin(\pi\xi)}{\pi\xi}$。
2. 由 Plancherel：$\int |f|^2=\int|\hat f|^2$。
3. 左边 $\int |f|^2=\int_{-1/2}^{1/2}1\,dx=1$，右边 $\int\left(\frac{\sin(\pi\xi)}{\pi\xi}\right)^2 d\xi$。
4. 故 $\int_{-\infty}^{\infty}\left(\frac{\sin(\pi x)}{\pi x}\right)^2 dx=1$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, k = sp.symbols('x k', real=True)
f = sp.exp(-sp.pi*x**2)
F = sp.fourier_transform(f, x, k)
assert sp.simplify(F - sp.exp(-sp.pi*k**2)) == 0
# Plancherel 等距：||f||² = ||f̂||²
nf = sp.integrate(f**2, (x, -sp.oo, sp.oo))
nF = sp.integrate(sp.exp(-sp.pi*k**2)**2, (k, -sp.oo, sp.oo))
assert sp.simplify(nf - nF) == 0
print("✅ 高斯自对偶 F[e^{-πx²}]=e^{-πk²}，Plancherel 等距成立")
```
