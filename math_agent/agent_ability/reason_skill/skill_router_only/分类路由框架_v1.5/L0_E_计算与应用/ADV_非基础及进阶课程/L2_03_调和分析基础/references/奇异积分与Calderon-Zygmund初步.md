# 奇异积分与Calderon-Zygmund初步

## 板块 1：核心定理与公式闭式
1. **Hilbert 变换**：
   $$Hf(x)=\frac1\pi\operatorname{p.v.}\int_{-\infty}^{\infty}\frac{f(y)}{x-y}\,dy=\lim_{\varepsilon\to0}\frac1\pi\int_{|x-y|>\varepsilon}\frac{f(y)}{x-y}\,dy$$
2. **Fourier 乘子刻画**：
   $$\widehat{Hf}(\xi)=-i\,\mathrm{sgn}(\xi)\,\hat f(\xi)$$
3. **Riesz 变换**（$\mathbb R^n$）：
   $$\widehat{R_j f}(\xi)=-i\frac{\xi_j}{|\xi|}\hat f(\xi),\quad j=1,\dots,n$$
4. **$L^2$ 有界性（等距）**：$\|Hf\|_{L^2}=\|f\|_{L^2}$。
5. **Calderón–Zygmund 定理**：标准核 $K$（$|K(x)|\le A|x|^{-n}$、光滑、零平均）对应的算子 $Tf=f*K$ 在 $L^p(\mathbb R^n)$ 上有界（$1<p<\infty$），且弱 $(1,1)$ 有界。

## 板块 2：判定条件与触发特征
- Hilbert/Riesz 变换、Cauchy 主值积分；
- 奇异积分算子的 Fourier 乘子、$L^p$ 有界性；
- Calderón–Zygmund 分解。

## 板块 3：标准推导/证明骨架 (CoT)
1. 用 Fourier 变换：$\widehat{\operatorname{p.v.}\frac1x}(\xi)=-i\pi\,\mathrm{sgn}(\xi)$。
2. 由 Plancherel 得 $L^2$ 等距：$\|Hf\|_2=\|\widehat{Hf}\|_2=\|\hat f\|_2=\|f\|_2$。
3. Calderón–Zygmund 分解把 $f$ 分成"好部分"$g$ 与"坏部分"$b$，估计弱 $(1,1)$。
4. Marcinkiewicz 插值定理由弱 $(1,1)$ 与 $(2,2)$ 得到 $1<p\le2$，对偶得 $p\ge2$。

## 板块 4：反例与边界陷阱
- Hilbert 变换在 $L^1$ 与 $L^\infty$ 上**无界**（端点失效），仅在 $1<p<\infty$ 有界。
- 核 $\frac1x\notin L^1$，卷积须在主值意义下理解，奇点对称消去。
- 主值积分与普通积分不同：$f$ 在奇点附近不充分正则时主值可能不存在。

## 板块 5：经典竞赛范例
**题目**：证明 $H\!\left(\dfrac1{1+x^2}\right)(x)=\dfrac{x}{1+x^2}$。
**解析**：
1. Fourier 变换对：$\mathcal F\!\left[\dfrac1{1+x^2}\right](\xi)=\pi e^{-2\pi|\xi|}$。
2. 乘上 Hilbert 乘子：$\mathcal F[Hf](\xi)=-i\,\mathrm{sgn}(\xi)\cdot\pi e^{-2\pi|\xi|}=-i\pi\,\mathrm{sgn}(\xi)e^{-2\pi|\xi|}$。
3. 另一方面，由导数公式 $\mathcal F[xg]=\dfrac{i}{2\pi}\dfrac{d}{d\xi}\mathcal F[g]$，取 $g=\dfrac1{1+x^2}$：
   $$\mathcal F\!\left[\frac{x}{1+x^2}\right](\xi)=\frac{i}{2\pi}\frac{d}{d\xi}\left(\pi e^{-2\pi|\xi|}\right)=-i\pi\,\mathrm{sgn}(\xi)e^{-2\pi|\xi|}$$
4. 两式相等，由 Fourier 变换唯一性得 $H\!\left(\dfrac1{1+x^2}\right)=\dfrac{x}{1+x^2}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, k = sp.symbols('x k', real=True)
F1 = sp.fourier_transform(1/(1+x**2), x, k)
assert sp.simplify(F1 - sp.pi*sp.exp(-2*sp.pi*sp.Abs(k))) == 0
# Hilbert 乘子 -i sgn(k)：F[Hf] = -i sgn(k) F[f]
F2 = sp.fourier_transform(x/(1+x**2), x, k)
assert sp.simplify(F2 - (-sp.I*sp.sign(k))*F1) == 0
print("✅ H[1/(1+x²)] = x/(1+x²)（Fourier 乘子 -i sgn(k) 验证）")
```
