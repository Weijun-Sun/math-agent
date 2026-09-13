# Fubini定理与可积性回推

## 板块 1：核心定理与公式闭式
1. **Fubini 定理**：设 $f \in L^1(\mu \times \nu)$，则对 $\nu$-几乎每个 $y$，$x \mapsto f(x, y) \in L^1(\mu)$，且
$$\int f \, d(\mu \times \nu) = \int \left(\int f(x, y)\, d\mu(x)\right) d\nu(y) = \int \left(\int f(x, y)\, d\nu(y)\right) d\mu(x)$$
2. **可积性回推**：若 $f(x,y) = 5g(x) - 7g(y)$ 于 $[0,1]^2$ 上 Lebesgue 可积，则对几乎每个固定 $y_0$，$x \mapsto 5g(x) - 7g(y_0) \in L^1([0,1])$，故
$$g(x) = \frac{1}{5}\big((5g(x) - 7g(y_0)) + 7g(y_0)\big) \in L^1([0,1])$$
（$L^1$ 函数 + 有限常数在有限测度区间上仍可积）

## 板块 2：判定条件与触发特征
- 题面给出二元函数可积，要求证明某个单变元函数可积；
- 二元函数结构特殊（如 $ag(x) + bg(y)$、$g(x)h(y)$ 分离变量型）；
- 关键词：Fubini 逆用、截面可积、固定截面回推。

## 板块 3：标准推导/证明骨架 (CoT)
1. **调用 Fubini 截面定理**：$f \in L^1$ 时，对 $\nu$-a.e. $y_0$，截面 $x \mapsto f(x, y_0) \in L^1$；
2. **代入结构**：$f(x, y_0) = 5g(x) - 7g(y_0) \in L^1$，而 $g(y_0)$ 是有限常数；
3. **线性组合回推**：$g(x) = \frac{1}{5}[(5g(x) - 7g(y_0)) + 7g(y_0)]$ 是 $L^1$ 函数与常数之和；
4. **有限测度区间**：$[0,1]$ 测度有限，常数 $7g(y_0)/5$ 可积，故 $g \in L^1$。

## 板块 4：反例与边界陷阱
- **陷阱**：截面可积性只对"几乎每个" $y$ 成立，选 $y_0$ 必须来自 a.e. 截面（任意 $y$ 不可取）；
- **陷阱**：常数项可积依赖测度有限——$g$ 定义在无限测度空间时，$g(x) = c + h(x)$ 的常数部分未必可积；
- **陷阱**：系数 1/5 的归一化不能丢（否则回推的不是 $g$ 而是 $5g$）。

## 板块 5：经典竞赛范例
**题目**：设 $g$ 为 $[0,1]$ 上 Lebesgue 可测实值函数，且 $f(x, y) = 5g(x) - 7g(y)$ 在 $[0,1]\times[0,1]$ 上 Lebesgue 可积。证明 $g$ 在 $[0,1]$ 上可积。
**解析**：
1. 由 Fubini，对几乎每个固定 $y_0 \in [0,1]$，$x \mapsto 5g(x) - 7g(y_0)$ 属于 $L^1([0,1])$；
2. $g(y_0)$ 为有限常数（$g$ 实值），故 $7g(y_0)$ 常数可积；
3. $g(x) = \frac{1}{5}\big((5g(x) - 7g(y_0)) + 7g(y_0)\big)$ 为 $L^1$ 函数与常数之和，$[0,1]$ 测度有限；
4. 故 $g \in L^1([0,1])$，证毕。

## 板块 6：SymPy 验证断言代码
```python
# 数值验证: g(x)=x, f(x,y)=5x-7y 于 [0,1]² 可积
import sympy as sp
x, y = sp.symbols('x y', positive=True)
f = 5 * x - 7 * y
# 固定 y0=0.5 的截面可积
section = sp.integrate(sp.Abs(5 * x - 7 * sp.Rational(1, 2)), (x, 0, 1))
assert section < sp.oo
# Fubini 双侧积分相等
I1 = sp.integrate(f, (y, 0, 1), (x, 0, 1))   # 先 x 后 y
I2 = sp.integrate(f, (x, 0, 1), (y, 0, 1))   # 先 y 后 x
assert sp.simplify(I1 - I2) == 0
# 回推: ∫|g| = ∫x = 1/2 < ∞
assert sp.integrate(x, (x, 0, 1)) == sp.Rational(1, 2)
print("✅ Fubini 回推验证: 截面可积, 二重积分交换一致, g ∈ L¹")
```
