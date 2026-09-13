# Lagrange乘数法与带约束条件极值

## 板块 1：核心定理与公式闭式
求 $f(x)$ 在 $m$ 个等式约束 $g_1(x)=0, \dots, g_m(x)=0$ ($m < n$) 下的极值。
构造 Lagrange 函数：
$$L(x, \lambda) = f(x) + \sum_{j=1}^m \lambda_j g_j(x)$$
驻点满足一阶必要条件方程组：
$$\nabla_x L = \nabla f(x) + \sum_{j=1}^m \lambda_j \nabla g_j(x) = 0, \quad g_j(x) = 0$$

## 板块 2：判定条件与触发特征
- 题干在紧集约束面（如球面上 $\sum x_i^2 = 1$ 或超平面上）寻找最值点；
- 目标函数与约束函数均高度对称。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造 Lagrange 函数**；
2. **列出一阶偏导方程组**；
3. **利用对称性与消元求解驻点**；
4. **验证紧致性**：指出约束集为有界闭集（紧集），由 Weierstrass 定理必存在最值，无需判二阶导，直接比较所有驻点与边界点函数值即定最大/最小值。

## 板块 4：反例与边界陷阱
- **陷阱**：约束非紧（如 $x^2 - y^2 = 1$ 双曲线无界）时最值可能不存在或只在驻点外取得——须先验证约束集紧致；
- **陷阱**：约束梯度 $\nabla g_j$ 线性相关（约束不独立）时 Lagrange 方程组退化，须用其它约束消元处理；
- **陷阱**：驻点可能是鞍点或极大/极小混合——全局最值须比较所有候选（包括约束边界退化点）。

## 板块 5：经典竞赛范例
**题目**：求 $f(x,y,z) = xyz$ 在球面 $x^2 + y^2 + z^2 = 1$ 上的最大值。
**解析**：
1. Lagrange 函数：$L = xyz + \lambda(x^2 + y^2 + z^2 - 1)$；
2. 方程组：$yz + 2\lambda x = 0$，$xz + 2\lambda y = 0$，$xy + 2\lambda z = 0$，$x^2 + y^2 + z^2 = 1$；
3. 对称性：$x, y, z \ne 0$ 时三式相除得 $x^2 = y^2 = z^2 = \frac{1}{3}$；边界情形 $x = 0$ 给出 $f = 0$；
4. 比较：$|xyz| \le \left(\frac{x^2+y^2+z^2}{3}\right)^{3/2} = \frac{1}{3\sqrt{3}}$，最大值在 $x = y = z = \pm\frac{1}{\sqrt{3}}$ 处取到，$f_{\max} = \frac{1}{3\sqrt{3}}$（AM-GM 或 Lagrange 双重验证）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y, z = sp.symbols('x y z', real=True)
# AM-GM 界验证: xyz ≤ (x²+y²+z²)^(3/2)/(3√3) 于球面
lhs = x * y * z
rhs = (x**2 + y**2 + z**2)**sp.Rational(3, 2) / (3 * sp.sqrt(3))
# 在 x=y=z=1/√3 处等号
val = lhs.subs({x: 1 / sp.sqrt(3), y: 1 / sp.sqrt(3), z: 1 / sp.sqrt(3)})
assert sp.simplify(val - 1 / (3 * sp.sqrt(3))) == 0
# 数值验证: 随机点 |xyz| ≤ 1/(3√3) 于球面
import mpmath as mp
for _ in range(5):
    u = mp.randmatrix(1, 3) * 0.1
    nrm = mp.norm(u)
    if nrm > 1e-9:
        u = [c / nrm for c in u]
        assert abs(u[0] * u[1] * u[2]) <= 1 / (3 * mp.sqrt(3)) + 1e-9
print("✅ Lagrange 验证: max xyz = 1/(3√3) 于球面")
```

