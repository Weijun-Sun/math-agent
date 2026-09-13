# Gauss-Bonnet定理与Euler示性数

## 板块 1：核心定理与公式闭式
1. **Gauss–Bonnet 定理（闭曲面）**：设 $M$ 为紧致无边定向二维黎曼流形，Gauss 曲率 $K$，则
   $$\int_M K\,dA=2\pi\,\chi(M)$$
   其中 $\chi(M)$ 为 Euler 示性数。
2. **Euler 示性数与亏格**：对亏格 $g$ 的闭曲面 $\chi(M)=2-2g$。
3. **带边 Gauss–Bonnet 定理**：对带边曲面 $M$，
   $$\int_M K\,dA+\int_{\partial M}k_g\,ds+\sum_i(\pi-\alpha_i)=2\pi\,\chi(M)$$
   其中 $k_g$ 为边界测地线曲率，$\alpha_i$ 为边界角点内角。
4. **测地三角形内角和**：设 $T$ 为测地三角形，则内角和
   $$\alpha+\beta+\gamma=\pi+\int_T K\,dA$$

## 板块 2：判定条件与触发特征
- 题面要求计算总曲率 $\int K\,dA$、Euler 示性数、亏格，或验证 Gauss-Bonnet 定理；
- 出现"Gauss-Bonnet、Euler 示性数、总曲率、亏格、测地三角形内角和"等关键词；
- 需要由曲率积分反推拓扑量（$\chi$、$g$）或反之。

## 板块 3：标准推导/证明骨架 (CoT)
1. **识别曲面类型**：确定 $M$ 的亏格/示性数 $\chi(M)$；
2. **计算曲率积分**：$\int_M K\,dA$（常曲率情形直接 $K\cdot\operatorname{Area}$）；
3. **应用定理**：闭曲面 $\int K\,dA=2\pi\chi$；带边曲面加边界项与外角；
4. **内角和**：测地三角形内角和 $=\pi+\int_T K\,dA$。

## 板块 4：反例与边界陷阱
- **带边情形**：闭曲面公式 $\int K\,dA=2\pi\chi$ 不能直接套用到带边曲面，需加边界测地线曲率与外角项；
- **定向要求**：Gauss-Bonnet 定理要求定向曲面；
- **内角和符号**：$K>0$ 时内角和 $>\pi$，$K<0$ 时 $<\pi$，仅 $K\equiv0$ 时为 $\pi$。

## 板块 5：经典竞赛范例
**题目**：验证半径 $R$ 的球面 $S^2$ 满足 Gauss-Bonnet 定理。
**解析**：
1. 球面 Gauss 曲率 $K=1/R^2$，面积 $A=4\pi R^2$；
2. $\int_{S^2}K\,dA=\frac{1}{R^2}\cdot 4\pi R^2=4\pi$；
3. 球面 Euler 示性数 $\chi(S^2)=2$；
4. 故 $\int K\,dA=4\pi=2\pi\cdot 2=2\pi\,\chi(S^2)$，Gauss-Bonnet 定理成立。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
R = sp.symbols('R', positive=True)
K = 1/R**2
A = 4*sp.pi*R**2
integral = sp.simplify(K*A)
chi = 2  # 球面 Euler 示性数 χ(S^2)=2
assert sp.simplify(integral - 2*sp.pi*chi) == 0
print("✅ 球面 ∫K dA = 4π = 2π·χ(S^2)，Gauss-Bonnet 定理断言成立")
```
