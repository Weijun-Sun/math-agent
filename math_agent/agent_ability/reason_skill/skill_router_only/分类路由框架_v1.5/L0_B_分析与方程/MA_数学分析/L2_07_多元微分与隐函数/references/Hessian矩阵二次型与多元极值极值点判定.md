# Hessian矩阵二次型与多元极值极值点判定

## 板块 1：核心定理与公式闭式
设 $f \in C^2(U)$，点 $x_0$ 为驻点（即 $\nabla f(x_0) = 0$）。定义 Hessian 矩阵：
$$H(x_0) = \left( \frac{\partial^2 f}{\partial x_i \partial x_j}(x_0) \right)_{n \times n}$$
1. **极小值充分条件**：$H(x_0)$ 正定（所有顺序主子式 $\Delta_k > 0$）$\implies x_0$ 为严格局部极小值点；
2. **极大值充分条件**：$H(x_0)$ 负定（奇数阶顺序主子式 $<0$，偶数阶 $>0$）$\implies x_0$ 为严格局部极大值点；
3. **鞍点充分条件**：$H(x_0)$ 不定（既有正特征值也有负特征值）$\implies x_0$ 不是极值点（为鞍点）；
4. **失效情形**：$H(x_0)$ 半正定或半负定且有零特征值 $\implies$ 判别法失效，需进一步展开或沿特定曲线考察。

## 板块 2：判定条件与触发特征
- 二元或三元函数求内部局域驻点的性质；
- 二元判别式：令 $A = f_{xx}, B = f_{xy}, C = f_{yy}, \Delta = AC - B^2$：
  - $\Delta > 0$ 且 $A > 0 \implies$ 极小；$\Delta > 0$ 且 $A < 0 \implies$ 极大；$\Delta < 0 \implies$ 鞍点；$\Delta = 0 \implies$ 待定。

## 板块 3：标准推导/证明骨架 (CoT)
1. **求驻点**：解 $\nabla f = 0$ 得所有候选点；
2. **计算 Hessian**：求全部二阶偏导，在候选点处代入；
3. **定号判定**：顺序主子式法（$n \le 3$ 直接）或特征值符号法（$n$ 任意）判断正定/负定/不定；
4. **边界与失效处理**：$H$ 半定（含零特征值）时沿特征方向展开到高阶项（如 $f(x,y) = x^4 + y^4$ 型），或考察沿曲线 $y = kx$ 的符号。

## 板块 4：反例与边界陷阱
- **陷阱**：驻点 + $H$ 正定只是充分条件——$f(x,y) = x^4 + y^4$ 在原点 $H = 0$ 但为严格极小（须高阶判定）；$f = x^3$ 的一维类比 $f'' = 0$ 非极值；
- **陷阱**：$\Delta = 0$ 时不能断言鞍点：$f = x^4 + y^4$（极小）与 $f = x^3 + y^2$（非极值）的 $\Delta$ 都可能是 0；
- **陷阱**：有界闭区域上的最值还需检查边界（Lagrange 乘数或参数化），内部判定不能覆盖全局最值。

## 板块 5：经典竞赛范例
**题目**：求 $f(x,y) = x^3 - 3xy^2$ 的极值点并判定类型。
**解析**：
1. 驻点：$f_x = 3x^2 - 3y^2 = 0$，$f_y = -6xy = 0$ ⟹ $(0,0)$；
2. Hessian：$f_{xx} = 6x$，$f_{xy} = -6y$，$f_{yy} = -6x$；$H(0,0) = \begin{pmatrix} 0 & 0 \\ 0 & 0 \end{pmatrix}$，$\Delta = 0$；
3. 沿 $y = kx$：$f(x, kx) = x^3(1 - 3k^2)$——符号随 $k$ 变化且可正可负；
4. 沿 $y = 0$：$f = x^3$ 变号；沿 $x = 0$：$f = -3xy^2$ 变号——$(0,0)$ 为鞍点（$f$ 是调和函数实部 $x^3 - 3xy^2$ 的鞍点）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', real=True)
f = x**3 - 3 * x * y**2
# 驻点
fp = [sp.diff(f, x), sp.diff(f, y)]
crit = sp.solve(fp, [x, y])
assert (0, 0) in crit
# Hessian 判定: 驻点处 Δ = 0 失效
H = sp.hessian(f, (x, y))
Delta0 = sp.simplify(H.det().subs({x: 0, y: 0}))
assert Delta0 == 0
# 沿 y = kx 变号
k = sp.Symbol('k', real=True)
along = sp.simplify(f.subs(y, k * x))
assert sp.simplify(along - x**3 * (1 - 3 * k**2)) == 0
print("✅ Hessian 失效验证: Δ=0, 沿 y=kx 变号 ⟹ 鞍点")
```

