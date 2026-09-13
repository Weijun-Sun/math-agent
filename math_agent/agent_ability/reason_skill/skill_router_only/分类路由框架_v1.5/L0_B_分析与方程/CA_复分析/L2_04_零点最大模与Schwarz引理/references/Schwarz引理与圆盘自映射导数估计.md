# Schwarz引理与圆盘自映射导数估计

## 板块 1：核心定理与公式闭式
1. **Schwarz 引理**：设 $f: \mathbb{D} \to \mathbb{D}$ 全纯且 $f(0) = 0$，则
   $$|f(z)| \le |z| \quad (z \in \mathbb{D}), \qquad |f'(0)| \le 1$$
   等号：若在某 $z_0 \ne 0$ 有 $|f(z_0)| = |z_0|$，或 $|f'(0)| = 1$，则 $f$ 为旋转 $f(z) = e^{i\theta} z$。
2. **Schwarz-Pick 引理（内点形式）**：对任意全纯 $f: \mathbb{D} \to \mathbb{D}$，
   $$\left|\frac{f(z_1) - f(z_2)}{1 - \overline{f(z_2)} f(z_1)}\right| \le \left|\frac{z_1 - z_2}{1 - \bar z_2 z_1}\right|, \qquad |f'(z)| \le \frac{1 - |f(z)|^2}{1 - |z|^2}$$
3. **导数界**：$|f'(0)| \le 1 - |f(0)|^2$（Schwarz-Pick 于 $z = 0$），退化为 $|f'(0)| \le 1$ 当 $f(0) = 0$。
4. **核心证明工具**：$g(z) = f(z)/z$（$z \ne 0$），可去奇点补充 $g(0) = f'(0)$，最大模原理给出 $|g| \le 1$。

## 板块 2：判定条件与触发特征
- 圆盘自映射 $f: \mathbb{D} \to \mathbb{D}$ 且 $f(0) = 0$，证 $|f(z)| \le |z|$ 或 $|f'(0)| \le 1$；
- 求使等号成立时 $f$ 的结构（旋转）；
- 无 $f(0) = 0$ 条件的圆盘自映射导数界（Schwarz-Pick）；
- 值域含洞或实部有界的映射经保形压回圆盘后再用 Schwarz（复合链）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **检查条件**：$f: \mathbb{D} \to \mathbb{D}$ 全纯、$|f| \le 1$、$f(0) = 0$；
2. **除 $z$ 定义 $g$**：$g(z) = f(z)/z$（$z\ne 0$），$g(0) := f'(0)$——可去延拓显式写；
3. **最大模**：对 $|z| = r < 1$，$|g(z)| \le \frac{1}{r}$，$r \to 1^-$ 得 $|g| \le 1$；
4. **结论**：$|f(z)| \le |z|$、$|f'(0)| = |g(0)| \le 1$；
5. **等号判定**：某点达等号 $\Rightarrow$ $g$ 达模极大 $\Rightarrow$ $g$ 常数（模 1）$\Rightarrow$ $f(z) = \lambda z$，$|\lambda| = 1$。

## 板块 4：反例与边界陷阱
- **$f(0) \ne 0$ 用 $g = f/z$**：$f(0) \ne 0$ 时 $f(z)/z$ 在 $0$ 留本性奇点，不可去——改用 Schwarz-Pick；
- **等号三段不全**：达等号 → $|g(z_0)| = 1$（盘内模极大）→ 最大模 → 常数，三段缺一推导不成立；
- **旋转参数模为 1**：$f(z) = \lambda z$ 中 $|\lambda| = 1$，不是任意常数；
- **$|f| \le 1$ 的紧性**：最大模需 $|f| \le 1$（值域在闭盘），实部有界不适用最大模（$|f|$ 未必有界），须先保形压回圆盘。

## 板块 5：经典竞赛范例
**题目**：设 $f: \mathbb{D} \to \mathbb{D}$ 全纯且 $f(0) = 0$，$f\left(\frac{1}{2}\right) = \frac{1}{4}$。证明 $|f'(0)| \le 1$ 并给出取等函数。
**解析**：
1. Schwarz 引理：$|f(z)| \le |z|$，检查给定点：$\frac{1}{4} = |f(\frac{1}{2})| \le \frac{1}{2}$，符合不矛盾；
2. 由引理 $|f'(0)| \le 1$ 直接成立；
3. 取等情形：若 $|f'(0)| = 1$，则 $f$ 为旋转 $f(z) = e^{i\theta} z$；但 $f(\frac{1}{2}) = \frac{1}{4}$ 要求 $e^{i\theta}\cdot\frac{1}{2} = \frac{1}{4}$，即 $e^{i\theta} = \frac{1}{2}$ 模非 1，矛盾——故本例等号不可能，$|f'(0)| < 1$（若 $f(z) = z^2$ 则 $f(\frac{1}{2}) = \frac{1}{4}$ 且 $f'(0) = 0$）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
z = sp.Symbol('z')
# 验证 g(z)=f(z)/z 的可去延拓：f(z)=z^2, g(0)=f'(0)=0
f = z**2
g = f/z
assert sp.simplify(sp.limit(g, z, 0) - sp.diff(f, z).subs(z, 0)) == 0
# 数值验证 |f(z)|≤|z|：f(z)=z^2 于单位盘内 |f(z)|=|z|^2≤|z|
import math
r = 0.5
assert r**2 <= r
# Schwarz-Pick 导数界验证：f(z)=z^2 于 z=0, |f'(0)|=0 ≤ 1
assert abs(sp.diff(f, z).subs(z, 0)) <= 1
print("✅ Schwarz 引理可去延拓与导数界断言成立")
```
