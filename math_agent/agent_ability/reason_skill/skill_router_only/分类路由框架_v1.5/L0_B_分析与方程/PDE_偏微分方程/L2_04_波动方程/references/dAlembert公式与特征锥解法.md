# dAlembert公式与特征锥解法

## 板块 1：核心定理与公式闭式
1. **d'Alembert 公式**：$u_{tt} - c^2 u_{xx} = 0$，$u(x,0) = \varphi(x)$，$u_t(x,0) = \psi(x)$：
$$u(x, t) = \frac{\varphi(x - ct) + \varphi(x + ct)}{2} + \frac{1}{2c} \int_{x-ct}^{x+ct} \psi(s)\, ds$$
2. **行波分解**：$u = F(x - ct) + G(x + ct)$（右行波 + 左行波）。
3. **特征锥与依赖区域**：$(x_0, t_0)$ 的值只依赖 $[\varphi, \psi]$ 在区间 $[x_0 - ct_0, x_0 + ct_0]$ 上的数据（依赖区域）；初值 $(x_0, 0)$ 影响区域为锥 $|x - x_0| \le c t$。
4. **非齐次（Duhamel）**：$u_{tt} - c^2 u_{xx} = f$，$u(x,0) = u_t(x,0) = 0$：
$$u(x,t) = \frac{1}{2c} \int_0^t \int_{x - c(t-s)}^{x + c(t-s)} f(y, s)\, dy\, ds$$

## 板块 2：判定条件与触发特征
- 无界区间上的 Cauchy 问题（$\mathbb{R}$ 上初值）；
- 关键词：d'Alembert、行波、特征锥、依赖区域、影响区域。

## 板块 3：标准推导/证明骨架 (CoT)
1. **特征坐标**：$\xi = x - ct$，$\eta = x + ct$，方程化为 $u_{\xi\eta} = 0$；
2. **通解**：$u = F(\xi) + G(\eta) = F(x - ct) + G(x + ct)$；
3. **代入初值**：$t = 0$：$F(x) + G(x) = \varphi(x)$；$-cF'(x) + cG'(x) = \psi(x)$；
4. **积分**：$G(x) - F(x) = \frac{1}{c}\int_0^x \psi$；联立解出 $F, G$，代回得公式。

## 板块 4：反例与边界陷阱
- **陷阱**：d'Alembert 公式只适用于无界 Cauchy 问题；有界区间需反射/分离变量（否则边界条件不满足）；
- **陷阱**：$\psi$ 的积分上下限为 $x \pm ct$，系数 $1/(2c)$ 勿丢；
- **陷阱**：非齐次项用 Duhamel 叠加，积分区域为时空调价的特征锥，不是矩形。

## 板块 5：经典竞赛范例
**题目**：求解 $u_{tt} - c^2 u_{xx} = 0$，$u(x,0) = \varphi(x)$，$u_t(x,0) = 0$。
**解析**：
1. 特征坐标化：$u = F(x - ct) + G(x + ct)$；
2. 初值：$F(x) + G(x) = \varphi(x)$，$-cF'(x) + cG'(x) = 0 \Rightarrow F' = G' \Rightarrow F(x) = G(x) + C$；
3. 联立：$F(x) = \frac{\varphi(x) - C}{2}$，$G(x) = \frac{\varphi(x) + C}{2}$；
4. $u(x,t) = \frac{\varphi(x - ct) + \varphi(x + ct)}{2}$：初值分裂为左右两个同形行波，各以速度 $c$ 传播。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, t, c = sp.symbols('x t c', positive=True)
u = (sp.Function('phi')(x - c*t) + sp.Function('phi')(x + c*t)) / 2
lhs = sp.simplify(sp.diff(u, t, 2) - c**2 * sp.diff(u, x, 2))
assert lhs == 0
# 初值检验
assert sp.simplify(u.subs(t, 0) - sp.Function('phi')(x)) == 0
assert sp.simplify(sp.diff(u, t).subs(t, 0)) == 0
print("✅ d'Alembert 公式验证: u = (φ(x-ct)+φ(x+ct))/2 满足方程与零初速")
```
