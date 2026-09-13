# 黄金实战技能卡：Lax-Milgram定理与椭圆PDE弱解能量估计

## 板块 1：核心公理与参数化闭式公式
设 $H$ 为实 Hilbert 空间，内积为 $\langle \cdot, \cdot \rangle$，范数为 $\|\cdot\|$。
设 $a: H \times H \to \mathbb{R}$ 为双线性型，满足：
1. **有界性 (Continuity)**：$\exists M > 0$，使得 $\forall u, v \in H, \quad |a(u, v)| \le M \|u\| \|v\|$。
2. **强制性 (Coercivity / V-Ellipticity)**：$\exists \alpha > 0$，使得 $\forall u \in H, \quad a(u, u) \ge \alpha \|u\|^2$。

设 $L \in H^*$ 为有界线性泛函（即 $\|L\|_{H^*} < \infty$）。
则变分问题：寻找 $u \in H$ 使得 $\forall v \in H, \quad a(u, v) = L(v)$ 存在唯一的弱解 $u \in H$。
且满足先验能量估计：
$$\|u\|_H \le \frac{1}{\alpha} \|L\|_{H^*}$$

---

## 板块 2：特征触发信号与模式识别
- **触发词**：椭圆型方程弱解、变分形式 $a(u,v)=\int fv$、$H_0^1(\Omega)$ 能量极小化、Poincaré 不等式、双线性型强制性。
- **典型适用方程**：
  $$-\sum_{i,j=1}^n \partial_j (a_{ij}(x) \partial_i u) + c(x)u = f(x), \quad u|_{\partial\Omega} = 0$$
  其中一致椭圆性条件 $\sum a_{ij}(x)\xi_i \xi_j \ge \theta |\xi|^2$（$\theta > 0$）且 $c(x) \ge 0$。

---

## 板块 3：标准化推导思维链（CoT 骨架）
1. **步骤 1：弱形式推导**
   两边同乘测试函数 $v \in H_0^1(\Omega)$，利用 Green 分部积分公式将二阶导转移到测试函数上：
   $$a(u,v) = \int_\Omega \left( \sum_{i,j=1}^n a_{ij} \partial_i u \partial_j v + cuv \right) dx, \quad L(v) = \int_\Omega f v dx$$
2. **步骤 2：验证有界性**
   利用 Cauchy-Schwarz 不等式与系数有界性：$|a(u,v)| \le (\|A\|_{L^\infty} + \|c\|_{L^\infty}) \|u\|_{H^1} \|v\|_{H^1}$。
3. **步骤 3：验证强制性（Poincaré 不等式是核心）**
   利用椭圆性与 $c \ge 0$：
   $$a(u,u) \ge \theta \int_\Omega |\nabla u|^2 dx$$
   由 Poincaré 不等式 $\|u\|_{L^2} \le C_P \|\nabla u\|_{L^2}$，得到半范数与全范数等价：
   $$a(u,u) \ge \frac{\theta}{1 + C_P^2} \|u\|_{H_0^1}^2 \implies \alpha = \frac{\theta}{1 + C_P^2} > 0$$
4. **步骤 4：直接套用 Lax-Milgram 定理得出存在唯一性与能量控制界**。

---

## 板块 4：典型陷阱与反例避坑指南
- ❌ **陷阱 1：无界区域上 Poincaré 不等式失效导致强制性破缺**
  在全空间 $\mathbb{R}^n$ 上，$H^1(\mathbb{R}^n)$ 中 $\int |\nabla u|^2$ 不能控制 $\|u\|_{L^2}^2$（如常数或波包），若没有零阶项 $c(x) \ge c_0 > 0$，强制性不成立！
- ❌ **陷阱 2：Neumann 边界条件的核空间退化**
  纯 Neumann 问题 $-\Delta u = f, \left.\frac{\partial u}{\partial n}\right|_{\partial\Omega}=0$ 在常数函数上 $a(1,1)=0$，必须在商空间 $H^1/\mathbb{R}$（即 $\int u = 0$）上方可应用 Lax-Milgram。

---

## 板块 5：经典竞赛/资格考真题推演
- **【真题】** 设 $\Omega \subset \mathbb{R}^n$ 为有界光滑区域，考虑 $-\Delta u + u = f$ 在 $u|_{\partial\Omega}=0$ 下的弱解。证明对任意 $f \in L^2(\Omega)$ 存在唯一弱解 $u \in H_0^1(\Omega)$ 且 $\|u\|_{H^1} \le \|f\|_{L^2}$。
- **【解答】**：
  定义 $a(u,v) = \int_\Omega (\nabla u \cdot \nabla v + uv) dx$，这正是 $H_0^1(\Omega)$ 的标准内积，故 $M=1, \alpha=1$。
  $|L(v)| = \left|\int fv\right| \le \|f\|_{L^2} \|v\|_{L^2} \le \|f\|_{L^2} \|v\|_{H^1}$，即 $\|L\|_{H^{-1}} \le \|f\|_{L^2}$。
  由 Lax-Milgram（此处亦即 Riesz 表示定理），存在唯一 $u \in H_0^1(\Omega)$，且 $\|u\|_{H^1} \le \frac{1}{1} \|L\|_{H^*} \le \|f\|_{L^2}$。

---

## 板块 6：SymPy 符号验算脚本
```python
import sympy as sp
# 验证一维 Poisson 变分能量泛函的 Euler-Lagrange 方程
x = sp.Symbol('x')
u = sp.Function('u')(x)
f = sp.Function('f')(x)
L_dens = 0.5 * sp.diff(u, x)**2 + 0.5 * u**2 - f * u
EL = sp.diff(sp.diff(L_dens, sp.diff(u, x)), x) - sp.diff(L_dens, u)
print("Euler-Lagrange Equation:", sp.simplify(EL)) # 输出 -f + u - u'' = 0
```