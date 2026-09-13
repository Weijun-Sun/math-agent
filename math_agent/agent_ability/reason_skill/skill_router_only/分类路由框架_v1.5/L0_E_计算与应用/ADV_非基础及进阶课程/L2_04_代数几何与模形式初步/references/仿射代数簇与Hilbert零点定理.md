# 仿射代数簇与Hilbert零点定理

## 板块 1：核心定理与公式闭式
1. **仿射代数簇**（$k$ 代数闭）：
   $$V(S)=\{x\in k^n \mid f(x)=0,\ \forall f\in S\},\qquad I(X)=\{f\in k[x_1,\dots,x_n]\mid f|_X=0\}$$
2. **弱零点定理**：$V(I)=\emptyset \iff I=(1)$（即 $1\in I$）。
3. **强零点定理（Hilbert Nullstellensatz）**：
   $$I(V(I))=\sqrt I=\{f\mid \exists m\ge1,\ f^m\in I\}$$
4. **Rabinowitsch 技巧**：$f\in\sqrt I \iff 1\in I+(fy-1)$（$y$ 为新变元）。
5. **Zariski 拓扑**：闭集为代数簇；$V$ 不可约 $\iff I(V)$ 是素理想。

## 板块 2：判定条件与触发特征
- 求理想零点集 $V(I)$、判断 $1\in I$；
- 根理想成员判定、理想-簇对应；
- 不可约性（素理想）、Gröbner 基约化。

## 板块 3：标准推导/证明骨架 (CoT)
1. 判断 $1\in I$：用 Gröbner 基约化，理想含 1 ⟺ 约化 Gröbner 基为 $\{1\}$。
2. 根理想成员：Rabinowitsch 技巧 $f\in\sqrt I\iff1\in I+(fy-1)$。
3. 求 $V(I)$：解多项式方程组；求 $I(V(I))$：取根理想。
4. 不可约性：检验 $k[x]/I$ 是否整环（$I$ 是否素理想）。

## 板块 4：反例与边界陷阱
- 零点定理要求**代数闭域**：实数域上 $V(x^2+1)=\emptyset$ 但 $I=(x^2+1)\neq(1)$。
- 强形式必须取**根理想**：$I=(x^2)$ 时 $V(I)=\{0\}$，但 $I(V(I))=(x)\supsetneq(x^2)$。
- $V(I)\ne\emptyset$ 不蕴涵 $I=(1)$ 的逆命题在非代数闭域失效。

## 板块 5：经典竞赛范例
**题目**：在 $\mathbb C[x,y]$ 中，求 $V(x^2,xy)$，并证明 $x\in\sqrt{(x^2,xy)}$。
**解析**：
1. $x^2=0\Rightarrow x=0$；此时 $xy=0$ 自动成立，故 $V(x^2,xy)=\{(0,y)\mid y\in\mathbb C\}=V(x)$。
2. 因 $x^2\in(x^2,xy)$，按根理想定义 $x\in\sqrt{(x^2,xy)}$。
3. 等价地，Rabinowitsch：$1\in(x^2,xy,1-xt)$（Gröbner 基为 $\{1\}$）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y, t = sp.symbols('x y t')
# V(x², xy) 的零点均满足 x=0
sol = sp.solve([x**2, x*y], [x, y], dict=True)
assert sol and all(sp.simplify(s[x]) == 0 for s in sol)
# Rabinowitsch：x ∈ √(x²,xy) ⟺ 1 ∈ (x², xy, 1 - x t)
G = sp.groebner([x**2, x*y, 1 - x*t], x, y, t)
assert G.exprs == [sp.S.One]
print("✅ V(x²,xy)=V(x)，且 x∈√(x²,xy)（Groebner 基含 1）")
```
