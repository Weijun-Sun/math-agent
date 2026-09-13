# Mobius变换与三点确定

## 板块 1：核心定理与公式闭式
1. **Möbius 变换**：$w = \frac{az + b}{cz + d}$，$ad - bc \ne 0$；由 3 个点的像唯一确定（$c \ne 0$ 时把 $\infty$ 映到 $-d/c$）。
2. **交比（Cross-Ratio）**：Möbius 不变量
   $$(z, z_1, z_2, z_3) := \frac{(z - z_1)(z_2 - z_3)}{(z - z_3)(z_2 - z_1)}$$
   若 $z_k \to w_k$（$k = 1, 2, 3$），则
   $$\frac{(w - w_1)(w_2 - w_3)}{(w - w_3)(w_2 - w_1)} = \frac{(z - z_1)(z_2 - z_3)}{(z - z_3)(z_2 - z_1)}$$
   由此解出 $w$。
3. **标准形**：
   - 上半平面 → 单位盘（Cayley）：$w = \frac{z - i}{z + i}$；
   - 圆盘自同构（Blaschke）：$w = e^{i\theta}\frac{z - a}{1 - \bar a z}$（$|a| < 1$）；
   - 保圆/直线：Möbius 把广义圆（圆或直线）映为广义圆。

## 板块 2：判定条件与触发特征
- 给定三个原像点与其三个像点，求唯一的 Möbius 变换；
- 把圆/直线映射到圆/直线，指定某点映到某点（含 $\infty$）；
- 求上半平面/圆盘/半平面之间的 Möbius 映射；
- 已知部分像（如某点映到 $\infty$、某直线映到圆），用待定系数或交比求解。

## 板块 3：标准推导/证明骨架 (CoT)
1. **列三点对应**：$z_1 \to w_1$，$z_2 \to w_2$，$z_3 \to w_3$，顺序严格；
2. **选方法**：三点全给且无 $\infty$ → 交比公式解 $w$；含 $\infty$ → 待定系数 $w = \frac{az+b}{cz+d}$ 逐点约束；
3. **处理 $\infty$**：某像为 $\infty$ 时交比中该项取极限（如 $w_2 = \infty$ 则 $\frac{w_2 - w_3}{w_2 - w_1} \to 1$）；原像含 $\infty$ 时先转 $z = \frac{dw - b}{-cw + a}$ 或直接在待定系数中令 $a/c$ 对应 $\infty$ 的像；
4. **解出显式 $w$**：化简为 $\frac{az+b}{cz+d}$ 标准形；
5. **三点回代验证**：逐一验证 $w(z_k) = w_k$。

## 板块 4：反例与边界陷阱
- **三点对应顺序错**：$z_1\to w_1$ 与 $z_1\to w_2$ 调换会得到完全不同的变换，交比公式中下标必须一一对应；
- **$\infty$ 当普通数代入**：$\infty$ 参与交比须取极限；待定系数法中用 $z=\infty$ 约束 $a/c$；
- **解出 $w$ 未化简为标准形**：交比解出的 $w$ 需整理成 $(az+b)/(cz+d)$；
- **不验证**：写完映射必须代回三个像点逐点核对，任一项不符即重解。

## 板块 5：经典竞赛范例
**题目**：求 Möbius 变换 $w(z)$，使 $0 \mapsto -1$，$\infty \mapsto 1$，$i \mapsto i$。
**解析**：
1. 设 $w = \frac{az+b}{cz+d}$。$z = \infty \mapsto 1$ 给出 $\frac{a}{c} = 1$，取 $c = 1, a = 1$；
2. $z = 0 \mapsto -1$ 给出 $\frac{b}{d} = -1$，取 $d = 1, b = -1$；
3. $w = \frac{z - 1}{z + 1}$；验证 $z = i$：$\frac{i-1}{i+1} = \frac{(i-1)^2}{i^2-1} = \frac{-2i}{-2} = i$ ✓；
4. 三点全过，答案为 $w(z) = \frac{z-1}{z+1}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
z = sp.Symbol('z')
# Möbius 变换 w=(z-1)/(z+1)
w = (z - 1)/(z + 1)
# 三点验证：0->-1, i->i, ∞->1
assert sp.simplify(w.subs(z, 0) + 1) == 0
assert sp.simplify(w.subs(z, sp.I) - sp.I) == 0
# ∞ 的像：z→∞ 时 w→1
assert sp.limit(w, z, sp.oo) == 1
# 非退化条件 ad-bc≠0：a=1,b=-1,c=1,d=1 -> ad-bc=1*1-(-1)*1=2≠0
assert 1*1 - (-1)*1 != 0
print("✅ Möbius 三点确定 w=(z-1)/(z+1) 验证成立")
```
