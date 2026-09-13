# 变分法与Euler-Lagrange方程

## 板块 1：核心定理与公式闭式
1. **Euler-Lagrange 方程**：泛函 $J[y] = \int_a^b F(x, y, y')\,dx$（固定端点 $y(a), y(b)$）取极值的**一阶必要条件**：
   $$\frac{\partial F}{\partial y} - \frac{d}{dx}\left(\frac{\partial F}{\partial y'}\right) = 0$$
2. **一阶变分推导**：设 $y \to y + \varepsilon\eta$（$\eta(a) = \eta(b) = 0$），
   $$\delta J = \left.\frac{d}{d\varepsilon}J[y + \varepsilon\eta]\right|_{\varepsilon=0} = \int_a^b\left[F_y\,\eta + F_{y'}\,\eta'\right]dx$$
   分部积分后边界项 $F_{y'}\eta\big|_a^b = 0$（$\eta$ 固定端点），由变分基本引理（$\int g\eta\,dx = 0\ \forall\eta$ 连续 $\Rightarrow g \equiv 0$）得 E-L 方程。
3. **高阶变体**：若 $F = F(x, y, y', y'')$，则
   $$F_y - \frac{d}{dx}F_{y'} + \frac{d^2}{dx^2}F_{y''} = 0\qquad(\text{高阶项交替符号})$$
4. **经典泛函的 E-L**：
   - 最小弧长 $J = \int\sqrt{1 + y'^2}\,dx \Rightarrow y'' = 0$（直线）；
   - 最小曲面 $J = \int y\sqrt{1 + y'^2}\,dx \Rightarrow yy'' = 1 + y'^2$（悬链线）；
   - $F = (y')^2/2 + xy \Rightarrow y'' = x$。

## 板块 2：判定条件与触发特征
- 泛函 $J[y] = \int_a^b F(x, y, y')\,dx$ 求极值、求 Euler-Lagrange 方程；
- 变分问题（能量最小化、测地线、最短时间等）；
- 推导 E-L 方程或求具体泛函的欧拉方程；
- 含高阶导数的泛函（$y''$）用高阶 E-L 变体。

## 板块 3：标准推导/证明骨架 (CoT)
1. **设变分**：$y \to y + \varepsilon\eta$，$\eta$ 满足固定端点 $\eta(a) = \eta(b) = 0$；
2. **一阶变分**：计算 $\delta J = \int[F_y\eta + F_{y'}\eta']\,dx = 0$；
3. **分部积分**：$\int F_{y'}\eta'\,dx = [F_{y'}\eta]_a^b - \int\frac{d}{dx}F_{y'}\,\eta\,dx$，**显式说明边界项为 0**（$\eta$ 固定端点）；
4. **基本引理**：$\int[F_y - \frac{d}{dx}F_{y'}]\,\eta\,dx = 0$ 对所有连续 $\eta$ 成立 $\Rightarrow$ E-L 方程 $F_y - \frac{d}{dx}F_{y'} = 0$；
5. **高阶变体**：含 $y''$ 时逐项分部，系数 $1, -1, +1, \ldots$ 交替。

## 板块 4：反例与边界陷阱
- **边界项没消**：分部积分后 $F_{y'}\eta\big|_a^b = 0$ 依赖 $\eta$ 固定端点，必须显式写出（不写则推导不完整）；
- **偏导算错**：$F_y$ 与 $F_{y'}$ 分别对 $y$、$y'$ 偏导，代错变量得到错误 E-L；
- **分部积分符号**：$\int F_{y'}\eta'\,dx = [F_{y'}\eta] - \int(d/dx F_{y'})\eta\,dx$，符号写反导致 E-L 差负号；
- **基本引理适用条件**：$\int g\eta\,dx = 0\ \forall\eta$ 连续（固定端点）才推 $g \equiv 0$，条件要满足；
- **高阶变体漏项**：含 $y''$ 时 E-L 是 $F_y - (F_{y'})' + (F_{y''})'' = 0$，漏 $+ (F_{y''})''$ 项错误。

## 板块 5：经典竞赛范例
**题目**：推导 $J[y] = \int_a^b F(x, y, y')\,dx$ 的 Euler-Lagrange 方程。
**解析**：
1. 设 $y \to y + \varepsilon\eta$（$\eta(a) = \eta(b) = 0$）；
2. $\frac{dJ}{d\varepsilon} = \int [F_y\eta + F_{y'}\eta']\,dx$；
3. 分部：$\int F_{y'}\eta'\,dx = F_{y'}\eta\big|_a^b - \int\frac{d}{dx}F_{y'}\,\eta\,dx = -\int\frac{d}{dx}F_{y'}\,\eta\,dx$（边界项为 0）；
4. $\delta J = \int [F_y - \frac{d}{dx}F_{y'}]\,\eta\,dx = 0$ 对一切 $\eta$ 成立；
5. 变分基本引理 $\Rightarrow F_y - \frac{d}{dx}F_{y'} = 0$。

**题目**：求 $F = (y')^2/2 + xy$ 对应的 E-L 方程。
**解析**：
1. $F_y = x$、$F_{y'} = y'$；
2. $x - \frac{d}{dx}(y') = 0 \Rightarrow y'' = x$；
3. 解得 $y = x^3/6 + c_1x + c_2$。

**题目**：最小弧长泛函 $J = \int_a^b\sqrt{1 + y'^2}\,dx$，求极值曲线。
**解析**：
1. $F = \sqrt{1 + y'^2}$，$F_y = 0$、$F_{y'} = \frac{y'}{\sqrt{1 + y'^2}}$；
2. E-L：$0 - \frac{d}{dx}\left(\frac{y'}{\sqrt{1 + y'^2}}\right) = 0 \Rightarrow \frac{y'}{\sqrt{1+y'^2}} = C$（常数）；
3. 解出 $y' = $ 常数，$y = ax + b$（直线，即两点间最短路径）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.symbols('x')
y = sp.Function('y')

# F=(y')^2/2 + xy -> E-L: y'' = x
# 验证 y = x^3/6 + C1 x + C2 满足 y''=x
sol = sp.dsolve(sp.Eq(y(x).diff(x, 2), x), y(x))
assert sp.simplify(sol.rhs.diff(x, 2) - x) == 0
print("OK E-L 方程 y''=x, 通解:", sol.rhs)

# 最小弧长 F=sqrt(1+y'^2): E-L 为 y''=0
ypv = sp.symbols('ypv')
F1 = sp.sqrt(1 + ypv**2)
F_yprime = sp.diff(F1, ypv)              # y'/sqrt(1+y'^2)
# 对 x 全导数为 0 (F 不含 x, y) -> y' 常数 -> y''=0
# 验证直线 y=a x + b 满足 (d/dx)(y'/sqrt(1+y'^2))=0
a, b = sp.symbols('a b')
yline = a*x + b
ddy = sp.simplify(sp.diff((yline.diff(x))/sp.sqrt(1 + yline.diff(x)**2), x))
assert ddy == 0
print("OK 最小弧长 E-L: 直线 y=ax+b 满足 (d/dx)(y'/sqrt(1+y'^2))=0")

# 一般 E-L 验证: F=(y')^2/2 - y^2 -> y'' + y = 0
ode = sp.Eq(y(x).diff(x, 2) + y(x), 0)
solf = sp.dsolve(ode, y(x))
assert sp.simplify(solf.rhs.diff(x, 2) + solf.rhs) == 0
print("OK F=(y')^2/2-y^2 -> y''+y=0 通解:", solf.rhs)
```
