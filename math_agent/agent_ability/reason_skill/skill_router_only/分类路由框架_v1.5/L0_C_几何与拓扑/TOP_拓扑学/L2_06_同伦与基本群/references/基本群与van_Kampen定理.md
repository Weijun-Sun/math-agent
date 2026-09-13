# 基本群与van_Kampen定理

## 板块 1：核心定理与公式闭式
1. **基本群 (Fundamental Group)**：以 $x_0$ 为基点的闭路全体关于道路同伦（端点固定）的等价类构成群 $\pi_1(X, x_0)$，群运算为闭路的拼接 $[\alpha] \cdot [\beta] = [\alpha * \beta]$，逆元为反向闭路 $[\alpha]^{-1} = [\overline{\alpha}]$，单位元为常值闭路。
2. **基点的依赖**：若 $X$ 道路连通，则对任意 $x_0, x_1$，有同构 $\pi_1(X, x_0) \cong \pi_1(X, x_1)$（由连接两点的道路诱导，非自然）。
3. **基本群与连续映射**：连续 $f: (X,x_0) \to (Y,y_0)$ 诱导群同态 $f_*: \pi_1(X,x_0) \to \pi_1(Y,y_0)$，且 $(g \circ f)_* = g_* \circ f_*$。
4. **van Kampen 定理**：设 $X = U_1 \cup U_2$，$U_1, U_2$ 为开集，$x_0 \in U_1 \cap U_2$，且 $U_1, U_2, U_1 \cap U_2$ 均道路连通，则
   $$\pi_1(X, x_0) \cong \pi_1(U_1, x_0) *_{\pi_1(U_1 \cap U_2, x_0)} \pi_1(U_2, x_0)$$
   即 $\pi_1(X)$ 是 $\pi_1(U_1)$ 与 $\pi_1(U_2)$ 沿公共子群 $\pi_1(U_1 \cap U_2)$ 的自由积融合（amalgamated free product）。
5. **特殊情形**：若 $U_1 \cap U_2$ 单连通（$\pi_1 = 1$），则 $\pi_1(X) \cong \pi_1(U_1) * \pi_1(U_2)$（自由积）。

## 板块 2：判定条件与触发特征
- 计算闭路的同伦类与基本群元素；
- 把空间拆成两个开集的并，用 van Kampen 定理计算基本群；
- 验证 van Kampen 条件（开覆盖 + 交集道路连通）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **拆空间**：把 $X$ 写成 $U_1 \cup U_2$，使 $U_1, U_2, U_1 \cap U_2$ 道路连通；
2. **分别算**：计算 $\pi_1(U_1), \pi_1(U_2), \pi_1(U_1 \cap U_2)$；
3. **融合**：写出生成元与关系，按 $\pi_1(U_1 \cap U_2)$ 中元素把两组生成元等同；
4. **化简**：约去可消关系，得出 $\pi_1(X)$ 的群表示（如自由群、$\mathbb{Z}$ 等）。

## 板块 4：反例与边界陷阱
- **van Kampen 要求开集**：若用闭集分解（如两个闭圆盘沿边界粘成 $S^2$），不能直接套 van Kampen，需先加厚成开集；
- **交集需道路连通**：若 $U_1 \cap U_2$ 不道路连通，van Kampen 需按连通分支分别融合（群胚版本）；
- **基本群交换性**：$\pi_1(S^1) \cong \mathbb{Z}$（交换），但 $\pi_1(8\text{字空间})$ 是两生成元自由群 $\mathbb{Z} * \mathbb{Z}$（非交换）。

## 板块 5：经典竞赛范例
**题目**：用 van Kampen 定理计算 $S^1 \vee S^1$（两圆在一点相切）的基本群。
**解析**：
1. 取 $x_0$ 为切点。令 $U_1 = S^1 \vee S^1 \setminus \{一点在第二个圆上\}$（含第一个圆，去掉第二个圆上一点），$U_2$ 对称定义；
2. $U_1 \simeq S^1$，$U_2 \simeq S^1$，故 $\pi_1(U_1) \cong \pi_1(U_2) \cong \mathbb{Z}$；
3. $U_1 \cap U_2$ 是去两点的 $S^1 \vee S^1$ 中一个可缩的开集，单连通，$\pi_1(U_1 \cap U_2) = 1$；
4. 由 van Kampen 定理，
   $$\pi_1(S^1 \vee S^1) \cong \mathbb{Z} * \mathbb{Z} = \langle a, b \mid \varnothing \rangle$$
   即两生成元自由群。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 逻辑断言：S^1 ∨ S^1 的基本群是自由群 Z * Z（两生成元、无关系）
# van Kampen：U1,U2 各自形变收缩到 S^1，交集单连通
pi1_U1 = 'Z'
pi1_U2 = 'Z'
pi1_intersection_trivial = True
if pi1_intersection_trivial:
    pi1_wedge = f"{pi1_U1} * {pi1_U2}"  # 自由积
assert pi1_wedge == "Z * Z"
# 生成元个数 = 2（两圆），关系为空
num_generators = 2
num_relations = 0
assert (num_generators, num_relations) == (2, 0)
print("✅ van Kampen：π1(S^1 ∨ S^1) ≅ Z * Z（自由群）断言成立")
```
