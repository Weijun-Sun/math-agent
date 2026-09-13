# Green公式与平面曲线积分路径无关判定

## 板块 1：核心定理与公式闭式
1. **Green 公式**：设封闭区域 $D$ 由分段光滑曲线 $L = \partial D$（取正向，即区域在左侧）围成，$P, Q \in C^1(D)$，则
$$\oint_L P dx + Q dy = \iint_D \left( \frac{\partial Q}{\partial x} - \frac{\partial P}{\partial y} \right) dx dy$$
2. **路径无关四等价定理**（单连通区域 $D$ 上）：
   - $\oint_C P dx + Q dy = 0$ 对任意闭曲线 $C$ 成立 $\iff \int_A^B P dx + Q dy$ 与路径无关；
   - $P dx + Q dy$ 是某全微分 $dU = \frac{\partial U}{\partial x} dx + \frac{\partial U}{\partial y} dy$；
   - 在 $D$ 内恒有 $\frac{\partial Q}{\partial x} = \frac{\partial P}{\partial y}$。

## 板块 2：判定条件与触发特征
- 曲线非封闭时：补一条直线段使其封闭，再用 Green 公式转为二重积分计算；
- 含有奇点（如 $(0,0)$ 处不连续）：以原点为中心挖去一个微小圆周 $C_\epsilon$，在环形无奇点区域使用 Green 公式。

## 板块 3：标准推导/证明骨架 (CoT)
1. **闭曲线直接 Green**：$P, Q \in C^1(D)$ 且 $D$ 单连通，$\oint_L = \iint_D (Q_x - P_y)$；
2. **非闭曲线补线**：补直线段 $L'$ 使闭合，$\oint_{L \cup L'} = \iint_D(\cdots)$，再减 $\int_{L'}$；
3. **路径无关判定**：验证 $Q_x = P_y$ 于单连通区域——成立则积分只依赖端点（求原函数 $U$ 或换路径）；
4. **奇点处理**：曲线包围奇点时分段（沿奇点周围小圆替换路径）或挖洞（见复连通卡）。

## 板块 4：反例与边界陷阱
- **陷阱**：$Q_x = P_y$ 只保证局部路径无关——区域不单连通（含洞）时闭曲线可能给出非零周期（见复连通卡 $\frac{xdy - ydx}{x^2+y^2}$）；
- **陷阱**：Green 公式要求 $D$ 边界分段光滑且 $P, Q \in C^1(\overline{D})$——边界有尖点或函数有奇点时直接套用出错；
- **陷阱**：区域在曲线"左侧"的正向约定（逆时针）——反向积分差符号。

## 板块 5：经典竞赛范例
**题目**：计算 $\oint_L x^2 dy - y^2 dx$，$L$ 为圆 $x^2 + y^2 = 1$ 逆时针一周。
**解析**：
1. $P = -y^2, Q = x^2$，$Q_x = 2x$，$P_y = -2y$；
2. Green 公式：$\oint_L x^2 dy - y^2 dx = \iint_D (2x + 2y)\, dx dy$；
3. 对称性：$D$ 为单位圆关于原点对称，$\iint_D 2x\, dxdy = \iint_D 2y\, dxdy = 0$；
4. 积分值为 0。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', real=True)
# Green 公式数值验证
P, Q = -y**2, x**2
integrand = sp.simplify(sp.diff(Q, x) - sp.diff(P, y))
assert integrand == 2 * x + 2 * y
# 参数化圆: x=cosθ, y=sinθ 直接算
th = sp.Symbol('theta', real=True)
dx, dy = -sp.sin(th), sp.cos(th)
curl_int = sp.integrate(P.subs({x: sp.cos(th), y: sp.sin(th)}) * dx
                       + Q.subs({x: sp.cos(th), y: sp.sin(th)}) * dy,
                       (th, 0, 2 * sp.pi))
assert sp.simplify(curl_int) == 0
# 对称性: ∫∫2x = 0
print("✅ Green 公式验证: ∮x²dy - y²dx = 0 (对称性消去)")
```

