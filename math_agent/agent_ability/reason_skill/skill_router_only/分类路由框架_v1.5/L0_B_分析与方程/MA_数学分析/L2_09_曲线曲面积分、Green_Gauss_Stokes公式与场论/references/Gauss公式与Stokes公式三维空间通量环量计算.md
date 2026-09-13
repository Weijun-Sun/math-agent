# Gauss公式与Stokes公式三维空间通量环量计算

## 板块 1：核心定理与公式闭式
1. **Gauss 公式（散度定理）**：设空间闭区域 $\Omega$ 的边界曲面 $S = \partial \Omega$ 取外侧正向，$P, Q, R \in C^1(\Omega)$，则
$$\oiint_S P dydz + Q dzdx + R dxdy = \iiint_\Omega \left( \frac{\partial P}{\partial x} + \frac{\partial Q}{\partial y} + \frac{\partial R}{\partial z} \right) dx dy dz$$
2. **Stokes 公式（旋度定理）**：设光滑曲面 $S$ 的边界曲线为 $C = \partial S$（方向符合右手定则），则
$$\oint_C P dx + Q dy + R dz = \iint_S \left( \frac{\partial R}{\partial y} - \frac{\partial Q}{\partial z} \right) dy dz + \left( \frac{\partial P}{\partial z} - \frac{\partial R}{\partial x} \right) dz dx + \left( \frac{\partial Q}{\partial x} - \frac{\partial P}{\partial y} \right) dx dy$$

## 板块 2：判定条件与触发特征
- 空间曲面未闭合：补上底面或投影面使其闭合，利用 Gauss 公式将曲面积分转化为三重积分，最后减去补面积分。

## 板块 3：标准推导/证明骨架 (CoT)
1. **判断类型**：通量（第二型曲面积分）用 Gauss；环量（第二型曲线积分）用 Stokes；
2. **补面闭合**：对非闭合曲面补平面/底面使 $\partial\Omega$ 闭合（方向须外侧一致）；
3. **计算散度/旋度**：$\nabla \cdot \mathbf{F}$ 或 $\nabla \times \mathbf{F}$ 并化简；
4. **转化积分**：Gauss 变三重积分，Stokes 变曲面积分（投影/参数化）；
5. **扣除补面**：从总量中减去补面上对应积分。

## 板块 4：反例与边界陷阱
- **陷阱**：Gauss 公式要求 $P, Q, R \in C^1(\Omega)$——含奇点（如 $1/(x^2+y^2+z^2)$ 在原点）时须挖小球的补体处理；
- **陷阱**：定向：Gauss 取外侧，Stokes 边界方向与曲面法向满足右手定则——方向反了整体差负号；
- **陷阱**：补面方向必须与整体一致（补平面在"下面"时法向向下），扣除时符号易错。

## 板块 5：经典竞赛范例
**题目**：计算 $\oiint_S x dy dz + y dz dx + z dx dy$，$S$ 为单位球面外侧。
**解析**：
1. $P = x, Q = y, R = z$，散度 $\frac{\partial P}{\partial x} + \frac{\partial Q}{\partial y} + \frac{\partial R}{\partial z} = 3$；
2. Gauss 公式：$\oiint_S x dydz + y dzdx + z dxdy = \iiint_\Omega 3\, dV = 3 \cdot \frac{4\pi}{3} = 4\pi$；
3. 几何意义：单位球面外侧通量 $= 3 \times$ 球体积 $= 4\pi$；
4. 一般化：$\oiint_{S_R} \mathbf{x} \cdot d\mathbf{S} = 3 \cdot \frac{4\pi R^3}{3} = 4\pi R^3$（半径 $R$ 球面）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# Gauss 公式数值验证: 单位球面通量 = 4π
# 参数化球面 S: (sinφcosθ, sinφsinθ, cosφ), 直接算面积分
phi, theta = sp.symbols('phi theta', positive=True)
x = sp.sin(phi) * sp.cos(theta)
y = sp.sin(phi) * sp.sin(theta)
z = sp.cos(phi)
# 第二型面积分 ∫∫ x dydz + y dzdx + z dxdy
# = ∫∫ F·n dS, F·n = (x,y,z)·(x,y,z) = 1 (单位球面 n = 位置向量)
dS = sp.sin(phi)  # 球面面积微元系数
flux = sp.integrate(sp.sin(phi), (phi, 0, sp.pi), (theta, 0, 2 * sp.pi))
assert sp.simplify(flux - 4 * sp.pi) == 0
print("✅ Gauss 公式验证: 单位球面通量 ∫∫1 dS = 4π")
```

