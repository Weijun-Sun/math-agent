# Gauss-Bonnet全局定理与测地三角形内角和

## 板块 1：核心定理与公式闭式
1. **Gauss-Bonnet 局部定理 (带边单连通区域)**：
   设 $D \subset M$ 为由分段光滑曲线 $\partial D$ 所围的单连通曲面区域，各顶点外角为 $\theta_i$。则：
   $$\iint_D K dA + \oint_{\partial D} \kappa_g ds + \sum_{i=1}^k \theta_i = 2\pi$$
   其中 $K$ 为 Gauss 曲率，$\kappa_g$ 为边界曲线的测地曲率。
2. **测地三角形内角和公式**：
   若 $\Delta$ 为由测地线（$\kappa_g = 0$）围成的测地三角形，内角为 $\alpha, \beta, \gamma$，外角 $\theta_1 = \pi - \alpha$ 等，则：
   $$\iint_\Delta K dA = (\alpha + \beta + \gamma) - \pi$$
   - 若 $K = c > 0$（球面），内角和 $\alpha + \beta + \gamma = \pi + c \cdot \text{Area}(\Delta) > \pi$；
   - 若 $K = -c < 0$（双曲面），内角和 $\alpha + \beta + \gamma = \pi - c \cdot \text{Area}(\Delta) < \pi$。
3. **Gauss-Bonnet 全局定理 (无边界紧致定向曲面)**：
   $$\iint_M K dA = 2\pi \chi(M) = 2\pi (2 - 2g)$$
   其中 $\chi(M)$ 为 Euler 示性数，$g$ 为曲面的亏格（环柄数）。

## 板块 2：判定条件与触发特征
- 题面要求计算紧致曲面上 Gauss 曲率的曲面积分；
- 证明负曲率紧致曲面上不存在同伦于零的闭测地线。

## 板块 3：标准推导/证明骨架 (CoT)
1. **确定曲面的拓扑亏格 $g$**：球面 $g=0 \implies \chi=2$；环面 $g=1 \implies \chi=0$；双环面 $g=2 \implies \chi=-2$；
2. **计算 Euler 示性数**：$\chi(M) = 2 - 2g$；
3. **由全局定理直接输出积分值**：$\iint_M K dA = 2\pi \chi(M)$。

## 板块 4：反例与边界陷阱
- **非紧致曲面失效**：开流形（如平面 $\mathbb{R}^2$）不满足全局 Gauss-Bonnet 公式。

## 板块 5：经典竞赛范例
**题目**：设 $M$ 为亏格为 2 的紧致二维无边光滑曲面（双环面）。证明：$M$ 上必存在 Gauss 曲率严格为负的点（即必存在点 $p \in M$ 使得 $K(p) < 0$）。
**解析**：
1. 双环面亏格 $g = 2$，其 Euler 示性数为 $\chi(M) = 2 - 2(2) = -2$；
2. 由 Gauss-Bonnet 全局定理：$\iint_M K dA = 2\pi \chi(M) = 2\pi(-2) = -4\pi < 0$；
3. 若对所有点 $p \in M$ 均有 $K(p) \ge 0$，则面积分 $\iint_M K dA \ge 0$，与 $-4\pi < 0$ 矛盾！
4. 故 $M$ 上必存在点 $p$ 使得 $K(p) < 0$。

## 板块 6：SymPy 验证断言代码
```python
# 验证亏格为 2 的双环面 Gauss 积分
g = 2
chi = 2 - 2*g # -2
gauss_integral = 2 * 3.1415926535 * chi
assert chi == -2 and gauss_integral < 0
print(f"✅ Gauss-Bonnet 全局积分断言成功: chi = {chi}, int K dA = -4*pi")
```
