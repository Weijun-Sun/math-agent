# Abel与Dirichlet函数项级数一致收敛判别法

## 板块 1：核心定理与公式闭式
考虑函数项级数 $\sum_{n=1}^\infty a_n(x) b_n(x)$ 在区间 $I$ 上：
1. **Dirichlet 一致收敛判别法**：
   - 部分和序列 $A_n(x) = \sum_{k=1}^n a_k(x)$ 在 $I$ 上**一致有界**（即 $\exists M > 0, \forall x \in I, \forall n, |A_n(x)| \le M$）；
   - $b_n(x)$ 对每个固定的 $x$ 单调，且当 $n \to \infty$ 时 $b_n(x) \rightrightarrows 0$ 在 $I$ 上**一致趋于 0**；
   $\implies \sum a_n(x) b_n(x)$ 在 $I$ 上一致收敛。
2. **Abel 一致收敛判别法**：
   - $\sum a_n(x)$ 在 $I$ 上一致收敛；
   - $b_n(x)$ 对每个 $x$ 单调，且 $\{b_n(x)\}$ 在 $I$ 上**一致有界**；
   $\implies \sum a_n(x) b_n(x)$ 在 $I$ 上一致收敛。

## 板块 2：判定条件与触发特征
- 级数项为数项级数与函数项乘积，或含 $\sin nx, \cos nx$ 振荡因子且振幅递减；
- Weierstrass M-判别法无法直接找到与 $x$ 无关的可收敛正项上界。

## 板块 3：标准推导/证明骨架 (CoT)
1. **分解乘积结构**：$\sum a_n(x) b_n(x)$，$a_n$ 取振荡/部分和有界因子，$b_n$ 取单调因子；
2. **Abel 变换（一致版本）**：对每个固定 $x$ 用 Abel 求和公式，得到含 $A_n(x)$ 与 $\Delta b_k(x)$ 的重排；
3. **验证一致条件**：$\sup_x |A_n(x)| \le M$（Dirichlet）或 $\sum a_n$ 一致收敛（Abel）；$b_n$ 单调且一致趋于 0 / 一致有界；
4. **一致控制尾部**：变换后尾部 $\sup_x |\sum_{k=n}^\infty \cdot| \le M \cdot \sup_x |b_{n+1}(x)| \to 0$，得一致收敛。

## 板块 4：反例与边界陷阱
- **陷阱**：单调性必须"对每个固定的 $x$"逐点成立且一致收敛到 0（Dirichlet）——只逐点单调、收敛不一致时结论失败（如 $b_n(x) = x/n$ 于无界区间）；
- **陷阱**：Abel 判别法要求 $\sum a_n(x)$ **一致收敛**（不只是一致有界部分和）——条件比 Dirichlet 强；
- **陷阱**：$x$ 接近 $\sin nx$ 的零点时部分和界 $1/|\sin(x/2)|$ 发散——需在紧区间或避开奇点处使用。

## 板块 5：经典竞赛范例
**题目**：证明 $\sum_{n=1}^{\infty} \frac{\sin(nx)}{n}$ 在 $[\delta, 2\pi - \delta]$（$\delta > 0$）上一致收敛。
**解析**：
1. $a_n(x) = \sin(nx)$，$b_n(x) = \frac{1}{n}$；
2. 部分和：$\left|\sum_{k=1}^n \sin(kx)\right| = \left|\frac{\cos\frac{x}{2} - \cos(n+\frac12)x}{2\sin\frac{x}{2}}\right| \le \frac{1}{|\sin(x/2)|} \le \frac{1}{\sin(\delta/2)}$ 于 $[\delta, 2\pi-\delta]$ 上一致有界；
3. $b_n = 1/n$ 对每个 $x$ 单调递减且一致趋于 0；
4. Dirichlet 一致收敛判别法：级数在 $[\delta, 2\pi-\delta]$ 上一致收敛。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
n = sp.Symbol('n', integer=True, positive=True)
x = sp.Symbol('x', real=True)
# 部分和公式: Σ_{k=1}^n sin(kx) = sin(nx/2)sin((n+1)x/2)/sin(x/2)
k = sp.Symbol('k', integer=True, positive=True)
S_part = sp.Sum(sp.sin(k * x), (k, 1, n))
expected = sp.sin(n * x / 2) * sp.sin((n + 1) * x / 2) / sp.sin(x / 2)
for xv, nv in [(0.5, 10), (1.0, 20), (0.3, 5)]:
    assert abs(float(S_part.subs({x: xv, n: nv}).evalf(25)) -
               float(expected.subs({x: xv, n: nv}))) < 1e-9
# 一致有界性数值验证: δ = 0.1
import mpmath as mp
delta = 0.1
mx = max(abs(sum(mp.sin(k * xv) for k in range(1, 100))) for xv in
         [delta, mp.pi / 2, mp.pi, 2 * mp.pi - delta])
assert mx <= 1 / mp.sin(delta / 2) + 1e-6
print(f"✅ Dirichlet 一致收敛验证: |Σ sin(kx)| ≤ 1/sin(δ/2) ≈ {float(1/mp.sin(delta/2)):.2f}")
```

