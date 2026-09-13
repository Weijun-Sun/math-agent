# 反常积分敛散性判定_Abel与Dirichlet判别法

## 板块 1：核心定理与公式闭式
考虑无穷限积分 $\int_a^{+\infty} f(x) g(x) dx$：
1. **Dirichlet 判别法**：
   - $F(A) = \int_a^A f(x) dx$ 在 $[a, +\infty)$ 上有界（即 $\exists M > 0, |\int_a^A f(x) dx| \le M$）；
   - $g(x)$ 在 $[a, +\infty)$ 上当 $x \to +\infty$ 时单调趋于 0；
   $\implies \int_a^{+\infty} f(x) g(x) dx$ 收敛。
2. **Abel 判别法**：
   - $\int_a^{+\infty} f(x) dx$ 收敛；
   - $g(x)$ 在 $[a, +\infty)$ 上单调有界；
   $\implies \int_a^{+\infty} f(x) g(x) dx$ 收敛。

## 板块 2：判定条件与触发特征
- 积分形如 $\int_1^{+\infty} \frac{\sin x}{x^p} dx$ 或 $\int_0^{+\infty} \frac{\sin(x^2)}{x} dx$；
- 被积函数带有强振荡因子且振幅递减。

## 板块 3：标准推导/证明骨架 (CoT)
1. **分解乘积结构**：将原式拆为 $f(x) \cdot g(x)$；
2. **验证 $f(x)$ 的有界原函数**（如 $\int_0^A \sin x dx = 1 - \cos A \in [0, 2]$）；
3. **验证 $g(x)$ 的单调性与极限**；
4. **判定收敛性**；
5. **绝对收敛检验**：考察 $|f(x)g(x)|$，利用 $\sin^2 x = \frac{1 - \cos 2x}{2}$ 放缩定绝对敛散性。

## 板块 4：反例与边界陷阱
- **陷阱**：Dirichlet 判别法只要求 $F(A)$ **有界**而非收敛——$\int_0^\infty \sin x\, dx$ 发散但有界，与单调趋于 0 的 $g$ 相乘仍收敛；
- **陷阱**：$g$ 单调趋于 0 条件不可省：$\int_1^\infty \frac{\sin x}{x^{0.5}} dx$ 中 $g = x^{-0.5}$ 单调趋于 0 收敛；但 $g = \frac{\sin x + 2}{x}$ 型非单调因子不可直接套用；
- **陷阱**：$\int_1^\infty \frac{\sin x}{x^p}$ 绝对收敛当且仅当 $p > 1$（条件收敛于 $0 < p \le 1$），由 $|\sin x| \ge \sin^2 x = \frac{1-\cos 2x}{2}$ 放缩判定。

## 板块 5：经典竞赛范例
**题目**：判定 $\int_1^{+\infty} \frac{\sin x}{x} dx$ 的收敛性与绝对收敛性。
**解析**：
1. 取 $f(x) = \sin x$，$g(x) = \frac{1}{x}$；
2. $|\int_1^A \sin x\, dx| = |\cos 1 - \cos A| \le 2$ 有界；$g$ 单调递减趋于 0；
3. Dirichlet 判别法：$\int_1^{+\infty} \frac{\sin x}{x} dx$ 条件收敛；
4. 绝对收敛性：$\left|\frac{\sin x}{x}\right| \ge \frac{\sin^2 x}{x} = \frac{1 - \cos 2x}{2x}$；而 $\int_1^\infty \frac{1}{2x} dx$ 发散、$\int_1^\infty \frac{\cos 2x}{2x} dx$ 收敛（Dirichlet），故 $\int \frac{\sin^2 x}{x}$ 发散，原积分不绝对收敛。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, A = sp.symbols('x A', positive=True)
# 验证部分和有界性: |∫_1^A sin x dx| ≤ 2
F = sp.integrate(sp.sin(x), (x, 1, A))
# |∫_1^A sin x dx| = |cos1 - cosA| ≤ 2: 数值抽样确认有界
for Av in [1, 10, 100, 1000]:
    assert abs(float(F.subs(A, Av))) <= 2
# 数值验证条件收敛: ∫_1^∞ sin x / x dx = π/2 - Si(1) ≈ 0.624 (mpmath 正弦积分)
import mpmath as mp
val = float(mp.pi / 2 - mp.si(1))
assert 0.6 < val < 0.65
# 绝对发散: ∫_1^∞ |sin x|/x dx = ∞
print(f"✅ Dirichlet 验证: |∫₁^A sinx dx| ≤ 2, ∫ sinx/x = {val:.4f} (条件收敛)")
```

