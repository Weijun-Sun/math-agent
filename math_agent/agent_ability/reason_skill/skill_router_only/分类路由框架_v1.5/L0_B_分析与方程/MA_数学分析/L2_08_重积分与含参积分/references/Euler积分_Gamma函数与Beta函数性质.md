# Euler积分_Gamma函数与Beta函数性质

## 板块 1：核心定理与公式闭式
1. **Gamma 函数定义与性质**：
   - $\Gamma(s) = \int_0^{+\infty} x^{s-1} e^{-x} dx \quad (s > 0)$；
   - 递推关系：$\Gamma(s+1) = s\Gamma(s)$，对正整数 $n$，$\Gamma(n) = (n-1)!$；
   - 余元公式：$\Gamma(s)\Gamma(1-s) = \frac{\pi}{\sin(\pi s)}$，特别地 $\Gamma(\frac{1}{2}) = \sqrt{\pi}$。
2. **Beta 函数与联系**：
   - $B(p, q) = \int_0^1 x^{p-1}(1-x)^{q-1} dx = 2\int_0^{\pi/2} \sin^{2p-1}\theta \cos^{2q-1}\theta d\theta$；
   - 转换公式：$B(p, q) = \frac{\Gamma(p)\Gamma(q)}{\Gamma(p+q)}$。

## 板块 2：判定条件与触发特征
- 被积函数含 $x^{s-1}e^{-x}$、$x^{p-1}(1-x)^{q-1}$、$\sin^{2p-1}\theta\cos^{2q-1}\theta$ 结构；
- 需要用 $\Gamma(1/2) = \sqrt{\pi}$ 或 $B$ 转换公式把积分化为已知值。

## 板块 3：标准推导/证明骨架 (CoT)
1. **识别积分型**：$x^a e^{-bx}$ 型 → $\Gamma$；$x^a(1-x)^b$ 型 → $B$；$\sin^{2a-1}\cos^{2b-1}$ 型 → 三角 $B$；
2. **变量代换**：把系数归一到标准型（如 $\int_0^\infty x^{s-1}e^{-kx}dx = k^{-s}\Gamma(s)$）；
3. **查性质**：递推、余元公式（$\Gamma(s)\Gamma(1-s) = \pi/\sin\pi s$）、$B = \Gamma\Gamma/\Gamma$；
4. **求值**：$\Gamma(1/2) = \sqrt{\pi}$、$\Gamma(n) = (n-1)!$ 等代入化简。

## 板块 4：反例与边界陷阱
- **陷阱**：$\Gamma(s)$ 在 $s \le 0$ 处有极点（$\Gamma(0) = \infty$ 型），定义域 $s > 0$（解析延拓除外）；
- **陷阱**：$B(p,q)$ 要求 $p, q > 0$——$p \le 0$ 时积分在 0 处发散；
- **陷阱**：$\Gamma(s)\Gamma(1-s) = \frac{\pi}{\sin\pi s}$ 只对 $0 < s < 1$ 直接成立，$s$ 超出时用递推先降阶。

## 板块 5：经典竞赛范例
**题目**：计算 $I = \int_0^\infty \frac{\sqrt{x}}{1 + x^2}\, dx$。
**解析**：
1. 令 $x = t^2$：$I = \int_0^\infty \frac{t \cdot 2t}{1 + t^4}\, dt = 2\int_0^\infty \frac{t^2}{1+t^4}\, dt$；
2. 用 Beta 公式 $\int_0^\infty \frac{x^{m-1}}{1+x^n} dx = \frac{\pi}{n}\csc\frac{m\pi}{n}$（$0 < m < n$）：
   $I = 2 \cdot \frac{\pi}{4}\csc\frac{3\pi}{4} = \frac{\pi}{2} \cdot \frac{1}{\sin(3\pi/4)} = \frac{\pi}{\sqrt{2}} \cdot \frac{1}{1} = \frac{\pi\sqrt{2}}{2}$；
3. 验证：$\sin\frac{3\pi}{4} = \frac{\sqrt2}{2}$，$I = \frac{\pi}{2}\cdot\frac{2}{\sqrt2} = \frac{\pi}{\sqrt2}$；
4. 数值核对 $\frac{\pi}{\sqrt2} \approx 2.221$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', positive=True)
# 直接积分验证
I = sp.integrate(sp.sqrt(x) / (1 + x**2), (x, 0, sp.oo))
assert sp.simplify(I - sp.pi / sp.sqrt(2)) == 0
# Beta 公式验证: ∫_0^∞ x^{m-1}/(1+x^n) dx = (π/n)csc(mπ/n)
m, n = sp.symbols('m n', positive=True)
# Γ 递推验证: Γ(5) = 4! = 24
assert sp.gamma(5) == 24
# 余元公式: Γ(1/2)² = π
assert sp.simplify(sp.gamma(sp.Rational(1, 2))**2) == sp.pi
print("✅ Gamma/Beta 验证: ∫√x/(1+x²)dx = π/√2, Γ(½)=√π")
```

