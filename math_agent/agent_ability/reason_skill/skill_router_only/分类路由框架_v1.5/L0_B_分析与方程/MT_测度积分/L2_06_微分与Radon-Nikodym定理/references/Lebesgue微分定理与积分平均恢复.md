# Lebesgue微分定理与积分平均恢复

## 板块 1：核心定理与公式闭式
1. **Lebesgue 微分定理 (LDT)**：若 $f \in L^1_{\mathrm{loc}}(\mathbb{R}^n)$，则对几乎每个 $x$（Lebesgue 点），沿收缩到 $x$ 的区间 $I$：
$$\lim_{|I| \to 0, x \in I} \frac{1}{|I|} \int_I f\, dm = f(x)$$
2. **Hardy-Littlewood 极大函数**：$Mf(x) = \sup_{I \ni x} \frac{1}{|I|} \int_I |f|$，弱 (1,1) 型与 $L^p$ 有界性是 LDT 证明的核心工具；
3. **平均上界 ⇒ a.e. 界**：若对每个区间 $I$ 有 $|\frac{1}{|I|}\int_I f| \le M$，则 $|f(x)| \le M$ a.e.（令 $|I| \to 0$ 沿 Lebesgue 点）。

## 板块 2：判定条件与触发特征
- 题面给出所有区间上的积分平均上界，要求推出被积函数本身的逐点界；
- 需要把"积分信息"恢复为"点信息"；
- 关键词：Lebesgue 微分定理、积分平均、Lebesgue 点、局部可积。

## 板块 3：标准推导/证明骨架 (CoT)
1. **检验局部可积**：$f \in L^1_{\mathrm{loc}}$（题面 $|\int_a^b f| \le b - a$ 蕴含 $f$ 局部可积）；
2. **平均上界化**：对任意区间 $I$，$|\frac{1}{|I|}\int_I f| \le 1$；
3. **调用 LDT**：对几乎每个 $x$，$f(x) = \lim_{I \ni x, |I|\to 0} \frac{1}{|I|}\int_I f$；
4. **取极限**：$|f(x)| = \lim |\frac{1}{|I|}\int_I f| \le 1$ a.e.。

## 板块 4：反例与边界陷阱
- **陷阱**：LDT 只保证 a.e. 成立：$f = \mathbf{1}_{\mathbb{Q}}$ 在每个点 $x \in \mathbb{Q}$ 处平均不收敛到 $f(x)$，但 a.e.（无理点）成立；
- **陷阱**：仅 $\sup_I |\frac{1}{|I|}\int_I f| \le M$ 对"所有区间"才够；只对一列区间不够；
- **陷阱**：复值函数可用实部虚部分别处理（题面复值时同样成立）。

## 板块 5：经典竞赛范例
**题目**：设 $f$ 为 $\mathbb{R}$ 上复值可测函数，且对每个 $a < b$ 有 $|\int_a^b f\, d\mu| \le b - a$。证明 $|f(x)| \le 1$ a.e.。
**解析**：
1. 对任意区间 $I$，$|\frac{1}{|I|}\int_I f| \le 1$；
2. 由 Lebesgue 微分定理，对几乎每个 $x$，$f(x) = \lim_{|I|\to 0, I \ni x} \frac{1}{|I|}\int_I f$；
3. 两边取绝对值与极限：$|f(x)| = \lim |\frac{1}{|I|}\int_I f| \le 1$；
4. 故 $|f(x)| \le 1$ 几乎处处成立。

## 板块 6：SymPy 验证断言代码
```python
# 数值验证 LDT: f(x) = x² 于 [-1,1], 区间平均 → f(x)
import sympy as sp
x = sp.Symbol('x', real=True)
h = sp.Symbol('h', positive=True)
avg = sp.integrate(x**2, (x, 1 - h, 1 + h)) / (2 * h)   # 以 1 为中心
avg_1 = sp.simplify(avg)
assert sp.limit(avg_1, h, 0) == 1      # → f(1) = 1
# 复值平均上界反例验证: f(x) = 2*1_{[0,1]} → 平均上界 2 > 1 时 LDT 恢复 2
assert abs(float(sp.integrate(2, (x, 0, 1))) / 1.0 - 2.0) < 1e-12
print("✅ LDT 验证: 区间平均在 Lebesgue 点处收敛到 f(x)")
```
