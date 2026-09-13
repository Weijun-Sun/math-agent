# 切层公式与Lp范数估计

## 板块 1：核心定理与公式闭式
1. **切层公式 (Layer Cake Formula)**：对非负可测 $u$ 与 $p > 0$：
$$\int_X u^p \, d\mu = p \int_0^\infty t^{p-1} \mu(\{u \ge t\})\, dt$$
2. **加权切层（对测度 $u\, d\mu$）**：
$$\int_X u^p \, d\mu = (p-1) \int_0^\infty t^{p-2} \left(\int_{\{u \ge t\}} u\, d\mu\right) dt, \quad p > 1$$
3. **尾部估计模板**：若 $\int_{\{u \ge t\}} u \le \min\{1, t^{-p}\}$，则
$$\int u^p \le (p-1)\left(\int_0^1 t^{p-2}\, dt + \int_1^\infty t^{p-2} t^{-p}\, dt\right) = (p-1)\left(\frac{1}{p-1} + 1\right) = p$$

## 板块 2：判定条件与触发特征
- 题面给出分布函数/尾部条件（如 $\int_{\{u \ge t\}} u \le \min\{1, t^{-p}\}$），要求估计 $\int u^p$；
- 关键词：layer cake、切层、分布函数、尾部积分、上确界测度。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写出积分表示**：$\int u^p = \int_0^\infty p t^{p-1} \mu\{u \ge t\}\, dt$（或加权版本）；
2. **代入尾部条件**：把 $\mu\{u \ge t\}$ 或 $\int_{\{u \ge t\}} u$ 的上界代入；
3. **分段积分**：按 $t \le 1$ 与 $t > 1$ 分段（$\min\{1, t^{-p}\}$ 的两段行为）；
4. **计算**：$\int_0^1 t^{p-2} dt = \frac{1}{p-1}$，$\int_1^\infty t^{-2}\, dt = 1$，总和 $\le p$。

## 板块 4：反例与边界陷阱
- **陷阱**：切层公式要求 $u$ 非负（否则先取 $|u|$）；
- **陷阱**：$p = 1$ 时加权版本 $(p-1)$ 因子为 0，须退回普通切层公式 $p=1$：$\int u = \int_0^\infty \mu\{u \ge t\}\, dt$；
- **陷阱**：$\mu(\{u \ge t\})$ 与 $\mu(\{u > t\})$ 只差可数个点（无原子时相等），但证明需说明。

## 板块 5：经典竞赛范例
**题目**：设 $p > 1$，$u \in L^p([0,1])$ 非负且对一切 $t > 0$ 有 $\int_{\{u \ge t\}} u\, dx \le \min\{1, t^{-p}\}$。证明 $\int_0^1 u^p \le p$。
**解析**：
1. 对测度 $u(x)\, dx$ 用切层公式：
$$\int_0^1 u^p = (p-1)\int_0^\infty t^{p-2} \left(\int_{\{u \ge t\}} u(x)\, dx\right) dt$$
2. 代入假设：$\int_0^1 u^p \le (p-1)\left(\int_0^1 t^{p-2}\, dt + \int_1^\infty t^{p-2} \cdot t^{-p}\, dt\right)$；
3. $\int_0^1 t^{p-2} dt = \frac{1}{p-1}$，$\int_1^\infty t^{-2} dt = 1$；
4. $\int_0^1 u^p \le (p-1)\left(\frac{1}{p-1} + 1\right) = p$，证毕。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
t, p = sp.symbols('t p', positive=True)
# 尾界积分: ∫_0^1 t^{p-2}dt = 1/(p-1), ∫_1^∞ t^{p-2}t^{-p}dt = ∫_1^∞ t^{-2}dt = 1
I2 = sp.integrate(t**(-2), (t, 1, sp.oo))
assert I2 == 1
# 闭式验证: (p-1)(1/(p-1) + 1) = p (符号精确)
assert sp.simplify((p - 1) * (1 / (p - 1) + 1) - p) == 0
# 数值抽查 (sympy 对 0**(p-1) 符号化简有伪项, 用数值确认)
for pv in [2, 3, 5]:
    I1v = float(sp.integrate(t**(pv - 2), (t, 0, 1)))
    total = (pv - 1) * (I1v + float(I2))
    assert abs(total - pv) < 1e-9
print("✅ 切层公式验证: (p-1)(1/(p-1) + 1) = p, ∫u^p ≤ p")
```
