# 流形上的Stokes定理

## 板块 1：核心定理与公式闭式
1. **Stokes 定理（一般形式）**：设 $M$ 是带边定向 $n$ 维流形，$\omega$ 是其上 $(n-1)$-形式，则
   $$\int_M d\omega=\int_{\partial M}\omega$$
   其中 $\partial M$ 取诱导定向。
2. **推论（无边界流形）**：若 $\partial M=\emptyset$，则 $\int_M d\omega=0$。
3. **经典特例**：
   - **Green 公式**（平面）：$\oint_C P\,dx+Q\,dy=\iint_D\left(\frac{\partial Q}{\partial x}-\frac{\partial P}{\partial y}\right)dA$；
   - **经典 Stokes**（$\mathbb{R}^3$ 曲面）：$\oint_C \mathbf{F}\cdot d\mathbf{r}=\iint_S(\nabla\times\mathbf{F})\cdot d\mathbf{S}$；
   - **散度定理**：$\iint_{\partial V}\mathbf{F}\cdot d\mathbf{S}=\iiint_V\nabla\cdot\mathbf{F}\,dV$。

## 板块 2：判定条件与触发特征
- 题面要求用 Stokes 定理计算曲线/曲面/体积分，或验证 Green/散度/Stokes 公式；
- 出现"Stokes 定理、格林公式、散度定理、边界积分、诱导定向"等关键词；
- 涉及边界 $\partial M$ 与诱导定向的确定。

## 板块 3：标准推导/证明骨架 (CoT)
1. **识别形式**：把被积表达式写成微分形式 $\omega$，被积函数对应 $d\omega$；
2. **确定区域与边界**：找出 $M$ 与 $\partial M$，规定诱导定向；
3. **应用 Stokes**：$\int_M d\omega=\int_{\partial M}\omega$，选易算的一边；
4. **计算**：化为二重/三重积分或参数曲线积分求解。

## 板块 4：反例与边界陷阱
- **边界定向**：诱导定向必须与 $M$ 的定向相容，方向取反会差一个负号；
- **$\partial\partial M=0$**：再次取边为空，这是 Stokes 定理与 $d^2=0$ 的对偶；
- **无边界流形**：$\partial M=\emptyset$ 时 $\int_M d\omega=0$，常用来证"闭形式积分配对"。

## 板块 5：经典竞赛范例
**题目**：用 Green 公式计算 $\oint_C (-y\,dx+x\,dy)$，其中 $C$ 为逆时针单位圆。
**解析**：
1. 取 $\omega=-y\,dx+x\,dy$，则 $d\omega=\left(\frac{\partial x}{\partial x}-\frac{\partial(-y)}{\partial y}\right)dx\wedge dy=2\,dx\wedge dy$；
2. 单位圆盘 $D$ 面积 $\pi$，由 Stokes/Green 公式
   $$\oint_C(-y\,dx+x\,dy)=\iint_D 2\,dA=2\pi$$
3. 该积分恰为 $2\times$ 圆盘面积。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y')
P, Q = -y, x
# Green 公式: ∮ P dx + Q dy = ∬(∂Q/∂x - ∂P/∂y) dA
curl = sp.simplify(sp.diff(Q, x) - sp.diff(P, y))
assert curl == 2
# 单位圆盘面积 π, 积分为 2π
assert sp.simplify(curl * sp.pi - 2*sp.pi) == 0
print("✅ 单位圆盘上 Stokes/Green 定理: ∮(-y dx + x dy) = ∬2 dA = 2π 断言成立")
```
