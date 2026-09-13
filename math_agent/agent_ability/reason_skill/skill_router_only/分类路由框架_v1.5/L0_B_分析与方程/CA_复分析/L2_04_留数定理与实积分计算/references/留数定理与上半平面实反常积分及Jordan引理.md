# 留数定理与上半平面实反常积分及Jordan引理

## 板块 1：核心定理与公式闭式
1. **留数定理 (Residue Theorem)**：
   设 $f(z)$ 在正向闭曲线 $\gamma$ 所围区域内除有限个孤立奇点 $z_1, \dots, z_k$ 外全纯，则：
   $$\oint_\gamma f(z) dz = 2\pi i \sum_{j=1}^k \text{Res}(f, z_j)$$
2. **极点留数计算公式**：
   - **一阶简单极点**：$\text{Res}(f, z_0) = \lim_{z \to z_0} (z - z_0) f(z) = \frac{P(z_0)}{Q'(z_0)}$（若 $f(z) = \frac{P(z)}{Q(z)}$ 且 $Q(z_0)=0, Q'(z_0) \ne 0$）；
   - **$m$ 阶极点**：$\text{Res}(f, z_0) = \frac{1}{(m-1)!} \lim_{z \to z_0} \frac{d^{m-1}}{dz^{m-1}} \left( (z - z_0)^m f(z) \right)$。
3. **Jordan 引理 (Jordan's Lemma)**：
   设在半圆弧 $\Gamma_R = \{z \in \mathbb{C} \mid |z|=R, \text{Im}(z) \ge 0\}$ 上 $\lim_{R \to \infty} \max_{z \in \Gamma_R} |f(z)| = 0$。则对任意 $a > 0$：
   $$\lim_{R \to \infty} \int_{\Gamma_R} f(z) e^{i a z} dz = 0$$
4. **实轴反常积分公式**：
   $$\int_{-\infty}^\infty \frac{P(x)}{Q(x)} e^{i a x} dx = 2\pi i \sum_{\text{Im}(z_j) > 0} \text{Res}\left( \frac{P(z)}{Q(z)} e^{i a z}, z_j \right)$$

## 板块 2：判定条件与触发特征
- 题面要求计算无初等原函数的实反常积分 $\int_{-\infty}^\infty \frac{\cos x}{x^2 + 1} dx$ 或 $\int_{-\infty}^\infty \frac{1}{x^4 + 1} dx$；
- 计算 Fresnel 积分或三角函数有理积分 $\int_0^{2\pi} \frac{1}{a + \cos \theta} d\theta$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造闭合围道**：取实轴截段 $[-R, R]$ 与上半圆大圆弧 $\Gamma_R$ 构成闭合半圆围道 $\Gamma$；
2. **求出上半平面的所有极点**：解 $Q(z) = 0$ 且 $\text{Im}(z) > 0$；
3. **计算上半平面各极点留数之和**；
4. **证明大圆弧积分为零**：由 Jordan 引理或大弧估计定理说明 $\lim_{R \to \infty} \int_{\Gamma_R} = 0$；
5. **两端取极限并提取实部/虚部得出结论**。

## 板块 4：反例与边界陷阱
- **实轴上有奇点陷阱**：若奇点落在实轴上（如 $\frac{\sin x}{x}$ 在 $x=0$ 处），必须在实轴奇点处挖出小半圆凹道 (Indented Contour)，并引入主值积分 Cauchy Principal Value与半留数 $\pi i \text{Res}$。

## 板块 5：经典竞赛范例
**题目**：计算实反常积分 $I = \int_{-\infty}^\infty \frac{\cos(x)}{x^2 + 1} dx$。
**解析**：
1. 考虑复辅助函数 $f(z) = \frac{e^{i z}}{z^2 + 1}$ 在上半平面的积分；
2. 极点 $z = i$ 落在上半平面，为一阶极点；
3. 计算留数：$\text{Res}(f, i) = \lim_{z \to i} (z - i) \frac{e^{i z}}{(z - i)(z + i)} = \frac{e^{i(i)}}{2i} = \frac{e^{-1}}{2i}$；
4. 由 Jordan 引理，$a = 1 > 0$ 且 $\frac{1}{z^2+1} \to 0$，大半圆弧积分趋于 0；
5. $\int_{-\infty}^\infty \frac{e^{i x}}{x^2 + 1} dx = 2\pi i \cdot \frac{e^{-1}}{2i} = \pi e^{-1}$；
6. 取实部得：$\int_{-\infty}^\infty \frac{\cos x}{x^2 + 1} dx = \frac{\pi}{e}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', real=True)
ans = sp.integrate(sp.cos(x)/(x**2 + 1), (x, -sp.oo, sp.oo))
assert sp.simplify(ans - sp.pi/sp.E) == 0
print("✅ 留数法实反常积分计算精确吻合: pi/e =", float(ans))
```
