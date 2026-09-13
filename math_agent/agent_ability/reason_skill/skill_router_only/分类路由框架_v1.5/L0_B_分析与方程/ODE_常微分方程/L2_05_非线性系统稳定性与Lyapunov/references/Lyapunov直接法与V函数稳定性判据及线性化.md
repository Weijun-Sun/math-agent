# Lyapunov直接法与V函数稳定性判据及线性化

## 板块 1：核心定理与公式闭式
1. **自治系统与平衡点**：
   考虑非线性自治系统 $\dot{x} = f(x)$（$x \in \mathbb{R}^n, f(0) = 0$，$x=0$ 为平衡态）。
2. **Lyapunov 直接法定理 (Lyapunov's Direct Method)**：
   设存在原点邻域 $D$ 上的连续可微函数 $V: D \to \mathbb{R}$ 满足 $V(0) = 0$ 且 $V(x) > 0 \; (\forall x \ne 0)$（正定函数）：
   - **Lyapunov 稳定**：若沿系统轨线的全导数 $\dot{V}(x) = \nabla V(x) \cdot f(x) \le 0$（半负定）；
   - **渐近稳定 (Asymptotically Stable)**：若 $\dot{V}(x) < 0 \; (\forall x \ne 0)$（严格负定）；
   - **全局渐近稳定**：若 $V(x)$ 满足径向无界条件 $\lim_{\|x\| \to \infty} V(x) = \infty$ 且在全空间严格负定。
3. **Lyapunov 间接法 (第一近似线性化定理)**：
   记 Jacobian 矩阵 $A = Df(0)$。
   - 若 $A$ 的**所有特征值实部严格为负**（$\text{Re}(\lambda_i) < 0$），则原非线性系统的零解必为**局部渐近稳定**；
   - 若 $A$ 存在至少一个特征值满足 $\text{Re}(\lambda_i) > 0$，则零解必为**不稳定**；
   - 若所有实部 $\le 0$ 且有实部为 0 的临界特征值，线性化失效，必须用直接法。

## 板块 2：判定条件与触发特征
- 题面给出多维非线性力学系统（如单摆、阻尼振子、捕食者模型），判断平衡点的稳定性。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造物理能量型候选 V 函数**：$V(x, y) = \frac{1}{2} x^2 + \frac{1}{2} y^2$ 或动能+势能 $V = \frac{1}{2}y^2 + \int_0^x g(s) ds$；
2. **计算时间全导数**：$\dot{V} = \frac{\partial V}{\partial x} \dot{x} + \frac{\partial V}{\partial y} \dot{y}$；
3. **代入系统方程化简**：验证 $\dot{V} \le -c \|x\|^2$；
4. **得出渐近稳定结论**。

## 板块 4：反例与边界陷阱
- **非严格负定陷阱**：若 $\dot{V} \le 0$ 仅半负定，不能直接断言渐近稳定，必须结合 **LaSalle 不变集原理** 验证使 $\dot{V}=0$ 的最大不变集仅包含原点。

## 板块 5：经典竞赛范例
**题目**：分析非线性阻尼系统 $\ddot{x} + x^3 + \dot{x} = 0$ 原点平衡态 $(x, \dot{x}) = (0, 0)$ 的稳定性。
**解析**：
1. 化为一阶系统：$\dot{x} = y, \; \dot{y} = -x^3 - y$；
2. 构造能量 $V(x, y) = \frac{1}{4} x^4 + \frac{1}{2} y^2$（显然在原点局部正定）；
3. 计算全导数：$\dot{V} = x^3 \dot{x} + y \dot{y} = x^3 y + y(-x^3 - y) = -y^2 \le 0$；
4. 令 $\dot{V} = 0 \implies y = 0$。代入方程组得 $\dot{x} = 0, \dot{y} = -x^3 = 0 \implies x = 0$。使 $\dot{V}=0$ 的最大不变子集只有孤立点 $(0, 0)$；
5. 由 LaSalle 不变集原理，原点 $(0, 0)$ 为全局渐近稳定的平衡点。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y')
f = y
g = -x**3 - y
V = x**4 / 4 + y**2 / 2
V_dot = V.diff(x) * f + V.diff(y) * g
assert sp.simplify(V_dot) == -y**2
print("✅ Lyapunov 全导数验证严格半负定: V_dot =", V_dot)
```
