# 热方程基本解Gauss积分公式与极值原理

## 板块 1：核心定理与公式闭式
1. **热核基本解 (Heat Kernel / Fundamental Solution)**：
   一维热传导方程 $u_t = a^2 u_{xx}$（$x \in \mathbb{R}, t > 0$）的基本解为：
   $$\Phi(x, t) = \frac{1}{\sqrt{4\pi a^2 t}} \exp\left( -\frac{x^2}{4a^2 t} \right)$$
   初值问题 $u(x, 0) = \phi(x)$ 的 Poisson 积分公式解为：
   $$u(x, t) = (\Phi(\cdot, t) * \phi)(x) = \frac{1}{\sqrt{4\pi a^2 t}} \int_{-\infty}^\infty \phi(y) \exp\left( -\frac{(x - y)^2}{4a^2 t} \right) dy$$
2. **极值原理 (Maximum Principle for Heat Equation)**：
   设 $u \in C^{2, 1}(U_T) \cap C(\overline{U}_T)$ 满足 $u_t - a^2 \Delta u \le 0$。
   则 $u$ 在时空柱体 $\overline{U}_T$ 上的最大值必在**抛物边界（初始时刻 $t=0$ 或侧边界）上达到**：
   $$\max_{\overline{U}_T} u(x, t) = \max_{\Gamma_T} u(x, t)$$
3. **能量法与解的唯一性**：
   定义能量 $E(t) = \frac{1}{2} \int_\Omega u(x, t)^2 dx$。则 $\frac{dE}{dt} = -a^2 \int_\Omega |\nabla u|^2 dx \le 0$（能量单调衰减）。

## 板块 2：判定条件与触发特征
- 题面要求求解全空间或半空间热传导方程初值问题；
- 证明齐次初边值问题解的唯一性或在 $L^2$ 范数下的渐近衰减率。

## 板块 3：标准推导/证明骨架 (CoT)
1. **作 Fourier 变换**：将 $u_t = a^2 u_{xx}$ 转为 $\hat{u}_t(\xi, t) = -a^2 \xi^2 \hat{u}(\xi, t)$；
2. **求解 ODE**：$\hat{u}(\xi, t) = \hat{\phi}(\xi) e^{-a^2 \xi^2 t}$；
3. **Fourier 逆变换卷积化**：利用 $e^{-a^2 \xi^2 t}$ 的原函数即为 Gauss 热核 $\Phi(x, t)$；
4. **能量泛函对时间求导**：证明 $E'(t) \le -C E(t) \implies \|u(t)\|_{L^2} \le e^{-C t} \|u_0\|_{L^2}$。

## 板块 4：反例与边界陷阱
- **Tychonoff 非唯一性反例**：全空间热传导方程若不加增长速度限制（如 $|u(x, t)| \le M e^{a x^2}$），初值 $u(x, 0) = 0$ 存在**非零无穷光滑解**（Tychonoff 反例）。

## 板块 5：经典竞赛范例
**题目**：设 $u_t = u_{xx}$ 在 $(0, \pi) \times (0, \infty)$ 上，$u(0, t) = u(\pi, t) = 0, u(x, 0) = \sin x$。求 $u(x, t)$ 及 $\lim_{t \to \infty} e^t \|u(\cdot, t)\|_{L^2}$。
**解析**：
1. 分离变量得 $u(x, t) = e^{-t} \sin x$；
2. 计算 $L^2$ 范数：$\|u(\cdot, t)\|_{L^2}^2 = \int_0^\pi e^{-2t} \sin^2 x dx = e^{-2t} \frac{\pi}{2} \implies \|u(\cdot, t)\|_{L^2} = e^{-t} \sqrt{\pi/2}$；
3. 极限值为 $\lim_{t \to \infty} e^t (e^{-t} \sqrt{\pi/2}) = \sqrt{\frac{\pi}{2}}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, t = sp.symbols('x t', positive=True)
u = sp.exp(-t) * sp.sin(x)
assert sp.simplify(u.diff(t) - u.diff(x, 2)) == 0
norm_val = sp.sqrt(sp.integrate(u**2, (x, 0, sp.pi)))
assert norm_val == sp.exp(-t) * sp.sqrt(sp.pi/2)
print("✅ 热传导方程能量衰减与 L2 范数断言严格成立")
```
