# Jordan引理与Fourier型积分

## 板块 1：核心定理与公式闭式
1. **Jordan 引理**：设 $R(z)$ 在 $|z| \ge R_0$、$\mathrm{Im}\,z \ge 0$ 上连续且 $\lim_{R\to\infty}\max_{|z|=R,\ \mathrm{Im}\,z\ge 0}|R(z)| = 0$。则对 $a > 0$，
   $$\lim_{R\to\infty}\int_{\gamma_R} R(z)\, e^{iaz}\, dz = 0,$$
   其中 $\gamma_R$ 是上半平面的大圆弧。$a < 0$ 时用下半平面。
2. **半平面有理函数闭式**：若 $P/Q$ 无实极点、$\deg Q \ge \deg P + 2$，则
   $$\int_{-\infty}^{\infty} \frac{P(x)}{Q(x)}\, dx = 2\pi i \sum_{\mathrm{Im}\,z_k > 0} \mathrm{Res}\!\left(\frac{P}{Q}, z_k\right)$$
3. **Fourier 型积分**：$\int_{-\infty}^{\infty} \frac{P(x)}{Q(x)} e^{iax}\, dx$ 用 $z = x$ 实轴上、上半平面 $e^{iaz}$ 有界（$a>0$），大弧经 Jordan 引理消失。
4. **实轴极点（半留数）**：实轴上简单极点 $x_0$ 用小半圆绕行，贡献 $\pi i\,\mathrm{Res}$（顺时针为负）。

## 板块 2：判定条件与触发特征
- 被积函数为有理函数乘 $e^{iax}$、$\cos(ax)$、$\sin(ax)$，积分限 $(-\infty, \infty)$；
- 实积分 $\int \frac{P(x)}{Q(x)} \cos(ax) dx$ 或 $\int \frac{P(x)}{Q(x)} \sin(ax) dx$（取 $e^{iax}$ 的实部/虚部）；
- 分母无实根或实根为简单极点（需主值/绕行）；
- $\deg Q$ 比 $\deg P$ 只高 1（此时仅 $e^{iaz}$ 型可积，纯有理型不可直接套 $\deg$ 差 $\ge 2$）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选围道**：上半圆 $\gamma_R$（$a > 0$）或下半圆（$a < 0$），$R \to \infty$；
2. **取复化函数**：$e^{iax}$ 形式（$\cos$ 取实部、$\sin$ 取虚部）；
3. **列上半平面极点**：$\mathrm{Im}\,z_k > 0$ 的极点逐条算留数；
4. **实轴极点单独处理**：简单极点用小半圆绕行，贡献 $\pi i\,\mathrm{Res}$（含方向符号）；
5. **组装**：$\int_{-\infty}^{\infty} = 2\pi i\sum_{上} \mathrm{Res} + \pi i\sum_{\text{实轴}}\mathrm{Res}$（实轴极点时），再取 Re/Im 得 $\cos$/$\sin$ 积分，校验实值。

## 板块 4：反例与边界陷阱
- **$a$ 的符号与半平面匹配**：$a > 0$ 取上半平面（$e^{iaz} = e^{-ay + iax}$ 在上半平面有界），$a < 0$ 取下半平面，方向颠倒大弧不消失；
- **$\sin$ 型取虚部**：$\int R(x)\sin(ax) dx = \mathrm{Im}\int R(x)e^{iax}dx$，取实部会差相位；
- **纯有理（无指数）需 $\deg$ 差 $\ge 2$**：$\deg Q = \deg P + 1$ 时无指数的大弧不消失（ML 估计 $M\sim 1/R$ 乘长度 $\sim R$ 不趋于 0），必须靠 Jordan 引理；
- **实轴极点漏绕行**：把实轴极点当"内部"极点算 $2\pi i$，或少 $\pi i$ 半留数因子；
- **题目自带系数**：如前缀 $\frac{1}{2\pi}$，最后乘回，系数层叠勿乱。

## 板块 5：经典竞赛范例
**题目**：求 $\int_{-\infty}^{\infty} \frac{\cos(ax)}{1 + x^2}\, dx$，$a > 0$。
**解析**：
1. 取 $f(z) = \frac{e^{iaz}}{1 + z^2}$，上半圆围道；$z = i$ 是内部唯一极点（简单）；
2. $\mathrm{Res}(f, i) = \frac{e^{ia\cdot i}}{2i} = \frac{e^{-a}}{2i}$；
3. 实轴无极点，$\int_{-\infty}^{\infty} f(x) dx = 2\pi i \cdot \frac{e^{-a}}{2i} = \pi e^{-a}$；
4. 取实部：$\int_{-\infty}^{\infty} \frac{\cos(ax)}{1+x^2} dx = \pi e^{-a}$（$a>0$）；由偶性 $\int_0^\infty \frac{\cos(ax)}{1+x^2} dx = \frac{\pi}{2} e^{-a}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', real=True)
z = sp.Symbol('z')
# 闭式验证 ∫_{-∞}^{∞} cos(x)/(1+x²) dx = π e^{-1}：取 a=1
I = sp.integrate(sp.cos(x)/(1 + x**2), (x, -sp.oo, sp.oo))
# SymPy 返回 pi*(cosh(1)-sinh(1))；验证两步恒等式
assert sp.simplify(I - sp.pi*(sp.cosh(1) - sp.sinh(1))) == 0      # 积分形式
assert sp.simplify((sp.cosh(1) - sp.sinh(1)) - sp.exp(-1)) == 0    # cosh-sinh = e^{-1}
# 数值核对 π/e
assert abs(complex(I.evalf() - sp.pi/sp.E)) < 1e-12
# 半平面有理闭式：∫ dx/(1+x^2) = π
assert sp.integrate(1/(1 + x**2), (x, -sp.oo, sp.oo)) == sp.pi
# 留数核对：Res(e^{iz}/(1+z²), i) = e^{-1}/(2i)（取 a=1）
assert sp.simplify(sp.residue(sp.exp(sp.I*z)/(1 + z**2), z, sp.I) - 1/(2*sp.I*sp.E)) == 0
print("Jordan 型积分闭式 ∫ cos(x)/(1+x²) = π/e 验证成立")
```
