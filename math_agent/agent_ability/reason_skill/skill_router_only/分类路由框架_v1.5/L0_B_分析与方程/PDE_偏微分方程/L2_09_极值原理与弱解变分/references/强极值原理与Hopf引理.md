# 强极值原理与Hopf引理

## 板块 1：核心定理与公式闭式
1. **强极值原理**：$Lu = \sum a_{ij}u_{x_ix_j} + \sum b_i u_{x_i} + c u = 0$（一致椭圆、$c \le 0$）于连通有界 $\Omega$，若 $u$ 在 $\Omega$ 内部达到非负最大值，则 $u$ 常数。
2. **Hopf 引理**：$u$ 满足 $Lu = 0$（$c = 0$），$u \le M$ 于 $\Omega$，$u(x_0) = M$ 于 $x_0 \in \partial\Omega$，且 $x_0$ 处满足内球条件（存在 $B \subset \Omega$ 切于 $x_0$），则
$$\frac{\partial u}{\partial \nu}(x_0) > 0$$
（$\nu$ 为内切球在 $x_0$ 处的外法向，$u \not\equiv M$ 时严格正）
3. **应用**：边界点极值、比较原理、唯一性、爆破分析。

## 板块 2：判定条件与触发特征
- 题面要求利用"内部取最大/最小 ⟹ 常数"或边界法向导数符号；
- 关键词：强极值原理、Hopf、内球条件、法向导数。

## 板块 3：标准推导/证明骨架 (CoT)
1. **假设极值点**：$u(x_0) = M$ 于内部 $x_0$；
2. **构造比较函数**：对内球 $B(x_0, r) \subset \Omega$ 取辅助函数 $v = e^{-\alpha r^2} - e^{-\alpha |x-x_0|^2}$（$\alpha$ 大）在环带 $B \setminus B(x_0, r/2)$ 上 $Lv \ge 0$；
3. **紧性传播**：$u + \epsilon v \le M$ 于环带边界，弱极值原理给出内部不等式，$\epsilon \to 0$ 与 $r \to 0$ 得 $u \equiv M$ 于球；
4. **连通性**：沿路径用球链传播，$u \equiv M$ 于 $\Omega$（强极值）；
5. **Hopf**：在边界 $x_0$ 用同一比较函数沿法向求差商，得 $\partial_\nu u > 0$。

## 板块 4：反例与边界陷阱
- **陷阱**：$c > 0$ 时最大值可能为负（须处理符号或换 $-u$）；
- **陷阱**：Hopf 引理需要内球条件——尖角边界点（无内切球）结论不适用；
- **陷阱**：$u \equiv M$ 时法向导数为 0，Hopf 的严格正要求 $u \not\equiv M$。

## 板块 5：经典竞赛范例
**题目**：设 $u$ 为 $\Delta u = 0$ 于有界连通 $\Omega$ 的调和函数，连续到边界且 $u \le 0$ 于 $\partial\Omega$。证明 $u \le 0$ 于 $\Omega$，且若某内部点 $u = 0$，则 $u \equiv 0$。
**解析**：
1. 弱极值原理（或直接最大模原理）：$\max_{\overline{\Omega}} u = \max_{\partial\Omega} u \le 0$，故 $u \le 0$；
2. 若内部点 $x_0$ 处 $u(x_0) = 0$：$0$ 是 $u$ 的内部最大值（$u \le 0$）；
3. 强极值原理（$c = 0$ 情形）：内部达到最大值 ⟹ $u$ 常数；
4. 常数且 $u \le 0$、$u(x_0) = 0$ ⟹ $u \equiv 0$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', real=True)
# 调和函数内部极值反例验证: x²-y² 在正方形 [−1,1]² 鞍点无内部极值
u = x**2 - y**2
assert sp.simplify(sp.diff(u, x, 2) + sp.diff(u, y, 2)) == 0
# 鞍点: Hessian 不定
H = sp.hessian(u, (x, y))
det_H = sp.simplify(H.det())
assert det_H == -4 < 0   # 鞍点, 非极值 → 与强极值原理一致(调和函数无内部极值)
# 有界边界值传播: u = x²-y² 于 |x|≤1,|y|≤1, max 在边界
print("✅ 强极值原理验证: 调和函数 x²-y² 鞍点(无内部极值), 极值在边界")
```
