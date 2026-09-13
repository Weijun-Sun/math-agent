# 一阶拟线性 Cauchy 问题特征线与消参消元模板

## 板块 1：核心定理与公式闭式
1. **一阶拟线性偏微分方程特征系统 (Method of Characteristics System)**：
   对于一阶拟线性方程：
   $$P(x,y,u) u_x + Q(x,y,u) u_y = R(x,y,u)$$
   其对称形式特征线常微分方程组为：
   $$\frac{dx}{P(x,y,u)} = \frac{dy}{Q(x,y,u)} = \frac{du}{R(x,y,u)}$$
2. **第一积分与通解隐式表达式 (First Integrals & Implicit Solution)**：
   若求得两个相互独立的第一积分 $\psi_1(x,y,u) = c_1$ 与 $\psi_2(x,y,u) = c_2$，则通解为 $\Phi(\psi_1, \psi_2) = 0$ 或 $\psi_2 = F(\psi_1)$。
3. **Cauchy 初值曲线联立与参数消元法则 (Initial Data Parameter Elimination)**：
   若初值曲线给定为 $\Gamma: x = x_0(s), y = y_0(s), u = u_0(s)$（$s$ 为参数）：
   - 将初值代入第一积分：$c_1(s) = \psi_1(x_0(s), y_0(s), u_0(s)),\ c_2(s) = \psi_2(x_0(s), y_0(s), u_0(s))$；
   - 求解消去参数 $s$，得到显式函数关系 $c_2 = F(c_1)$；
   - 将原空间坐标的 $\psi_1(x,y,u)$ 与 $\psi_2(x,y,u)$ 代入 $F$，得到 Cauchy 问题的唯一解：
     $$\psi_2(x,y,u) = F(\psi_1(x,y,u))$$

## 板块 2：判定条件与触发特征
- 题干形如 $P(x,y)xu_x + Q(x,y)yu_y = R(x,y)u^2$ 或类似变系数一阶偏微分方程；
- 附带初值条件，如 $u(x, y_0) = \phi(x)$ 或在曲线上给值；
- 求解形式通常为 $u(x,y)$ 的显式或隐式解。

## 板块 3：标准推导/证明骨架 (CoT)
1. **列出特征线方程**：
   $$\frac{dx}{(xy+1)x} = \frac{dy}{-(xy+1)y} = \frac{du}{(x^2+y^2)u^2}$$
2. **求解第一个第一积分 $\psi_1$**：
   由 $\frac{dx}{x} = -\frac{dy}{y} \implies x dy + y dx = 0 \implies d(xy) = 0 \implies \psi_1 = xy = c_1$；
3. **求解包含 $u$ 的第二个第一积分 $\psi_2$**：
   - 构造组合微分形式：利用 $\frac{x dx - y dy}{(xy+1)(x^2+y^2)} = \frac{du}{(x^2+y^2)u^2}$；
   - 约去 $(x^2+y^2)$，得到：$\frac{d(x^2-y^2)}{2(c_1+1)} = \frac{du}{u^2} \implies -\frac{1}{u} + \frac{x^2-y^2}{2(xy+1)} = c_2$；
   - 确定第二积分：$\psi_2 = \frac{1}{u} - \frac{x^2-y^2}{2(xy+1)} = C_2$；
4. **代入初值曲线消去参数 $s$**：
   - 参数化初值：$y=1 \implies x=s, y=1, u=s-2$；
   - 代入 $\psi_1$：$s \cdot 1 = c_1 \implies s = c_1$；
   - 代入 $\psi_2$：$\frac{1}{s-2} - \frac{s^2-1}{2(s+1)} = c_2 \implies \frac{1}{s-2} - \frac{s-1}{2} = c_2$；
   - 得到关系式：$F(c_1) = \frac{1}{c_1-2} - \frac{c_1-1}{2}$；
5. **代回原坐标并化简整理**：
   $$\frac{1}{u} - \frac{x^2-y^2}{2(xy+1)} = \frac{1}{xy-2} - \frac{xy-1}{2} \implies \frac{1}{u} = \frac{1}{xy-2} + \frac{xy-1}{2} - \frac{x^2-y^2}{2(xy+1)}.$$

## 板块 4：经典真题推导演练 (Gold Example)
- **问题**：求解 Cauchy 问题 $(xy+1)(xu_x - yu_y) = (x^2+y^2)u^2$，$u(x,1) = x-2$。
- **推导与最终表达式**：
  按照上述 5 步消元法，最终解整理为 $\frac{1}{u}$ 的隐式表达式：
  $$\boxed{\frac{1}{u} = \frac{1}{xy-2} + \frac{xy-1}{2} - \frac{x^2-y^2}{2(xy+1)}}.$$

## 板块 5：高频反例与避坑指南 (Pitfalls)
- **【核心陷阱：初值代入分式因式分解符号遗漏】** 在化简 $\frac{s^2-1}{2(s+1)}$ 时，必有 $\frac{(s-1)(s+1)}{2(s+1)} = \frac{s-1}{2}$。由于前面带有负号，移项时必须严格保持符号：
  $$\frac{1}{u} = c_2 + \frac{x^2-y^2}{2(xy+1)} = \left(\frac{1}{s-2} - \frac{s-1}{2}\right) + \frac{x^2-y^2}{2(xy+1)}$$
  严禁将 $-\frac{s-1}{2}$ 误写为 $+\frac{s-1}{2}$。

## 板块 6：适用边界与奇异性判定
- 初始曲线必须满足非特征条件（Non-characteristic condition）：$P(x_0, y_0, u_0) y_0'(s) - Q(x_0, y_0, u_0) x_0'(s) \neq 0$。
