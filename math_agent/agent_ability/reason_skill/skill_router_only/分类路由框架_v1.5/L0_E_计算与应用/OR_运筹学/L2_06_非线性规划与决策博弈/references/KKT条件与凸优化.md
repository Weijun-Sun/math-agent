# KKT条件与凸优化

## 板块 1：核心定理与公式闭式
1. **标准约束优化问题**：
   $$\min f(x) \quad \text{s.t. } g_i(x) \le 0 \; (i=1,\dots,m), \quad h_j(x) = 0 \; (j=1,\dots,p)$$
2. **KKT 条件 (Karush-Kuhn-Tucker Conditions)**（在约束规范下，$x^*$ 局部最优的必要条件）：
   - **稳定性 (Stationarity)**：$\nabla f(x^*) + \sum_{i} \lambda_i \nabla g_i(x^*) + \sum_{j} \mu_j \nabla h_j(x^*) = 0$；
   - **原始可行性**：$g_i(x^*) \le 0, \; h_j(x^*) = 0$；
   - **对偶可行性**：$\lambda_i \ge 0$；
   - **互补松弛**：$\lambda_i\, g_i(x^*) = 0$。
3. **凸规划下的充分性**：若 $f$ 为凸函数、$g_i$ 为凸函数、$h_j$ 为仿射函数，则 KKT 点即**全局最优解**。
4. **约束规范 (CQ)**：如 **Slater 条件**（存在严格可行点 $g_i(x) < 0$）或 LICQ，保证 KKT 必要。

## 板块 2：判定条件与触发特征
- 题面含非线性目标或非线性约束，要求求极值/最优解；
- 出现"KKT 条件 / 拉格朗日乘子 / 凸优化 / 对偶可行性 / 互补松弛"等关键词；
- 需要判断问题是否凸（凸性决定 KKT 是否充分）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造拉格朗日函数** $L(x, \lambda, \mu) = f(x) + \sum \lambda_i g_i(x) + \sum \mu_j h_j(x)$；
2. **写稳定性** $\nabla_x L = 0$；
3. **结合互补松弛** $\lambda_i g_i = 0$ 分情况讨论哪些约束起作用（$g_i = 0$）；
4. **解各情况**，回代可行性，并要求 $\lambda_i \ge 0$ 筛除非法候选；
5. **验证凸性/约束规范**，若凸则所得 KKT 点即全局最优。

## 板块 4：反例与边界陷阱
- **非凸问题 KKT 仅必要**：非凸时满足 KKT 的点可能只是局部最优或鞍点，还需比较各候选点；
- **对偶可行性符号**：对 $g_i \le 0$ 形式的约束 $\lambda_i \ge 0$；若写成 $g_i \ge 0$ 则 $\lambda_i \le 0$，符号必须与形式一致；
- **缺少约束规范**：无 CQ 时最优解可能不满足 KKT（如退化约束），需先验证 Slater/LICQ；
- **互补松弛要逐项**：只有起作用约束（$g_i = 0$）才有 $\lambda_i$ 待定，不起作用约束对应 $\lambda_i = 0$。

## 板块 5：经典竞赛范例
**题目**：求 $\min f(x) = x_1^2 + x_2^2$ 满足 $x_1 + x_2 \ge 1$ 的最优解与最优值。
**解析**：
1. 化为标准形式 $g(x) = 1 - x_1 - x_2 \le 0$，拉格朗日 $L = x_1^2 + x_2^2 + \lambda(1 - x_1 - x_2)$；
2. 稳定性：$\frac{\partial L}{\partial x_1} = 2x_1 - \lambda = 0$，$\frac{\partial L}{\partial x_2} = 2x_2 - \lambda = 0$，故 $x_1 = x_2 = \lambda/2$；
3. 互补松弛 $\lambda(1 - x_1 - x_2) = 0$：若 $\lambda = 0$ 则 $x_1 = x_2 = 0$ 不满足 $1 \le 0$；故 $1 - x_1 - x_2 = 0$；
4. 联立 $x_1 + x_2 = 1$ 得 $x_1 = x_2 = 1/2$，$\lambda = 1 \ge 0$ 满足对偶可行性；
5. $f$ 凸、约束线性，故 $(1/2, 1/2)$ 全局最优，$f^* = 1/4 + 1/4 = 1/2$。

## 板块 6：SymPy 验证断言代码
```python
from scipy.optimize import minimize
res = minimize(
    lambda x: x[0]**2 + x[1]**2,
    [0, 0],
    constraints={'type': 'ineq', 'fun': lambda x: x[0] + x[1] - 1}
)
assert res.success
assert abs(res.fun - 0.5) < 1e-6
assert abs(res.x[0] - 0.5) < 1e-6 and abs(res.x[1] - 0.5) < 1e-6
print("✅ KKT 凸优化最优值断言成立: min f = 0.5, x* =", res.x)
```
