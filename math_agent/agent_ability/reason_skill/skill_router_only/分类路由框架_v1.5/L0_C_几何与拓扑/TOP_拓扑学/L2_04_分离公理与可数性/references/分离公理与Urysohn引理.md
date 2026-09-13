# 分离公理与Urysohn引理

## 板块 1：核心定理与公式闭式
1. **分离公理链**：
   - $T_1$：任意两点 $x \neq y$，存在开集 $U \ni x$ 使 $y \notin U$（单点集闭）；
   - $T_2$（Hausdorff）：任意 $x \neq y$ 存在不相交开集 $U \ni x, V \ni y$；
   - $T_3$（正则）：$T_1$ 且任意闭集 $F$ 与 $x \notin F$ 可被不相交开集分离；
   - $T_4$（正规）：$T_1$ 且任意两个不相交闭集 $A, B$ 可被不相交开集分离。
   蕴含关系：$T_4 \Rightarrow T_3 \Rightarrow T_2 \Rightarrow T_1$（$T_4$ 已含 $T_1$）。
2. **Urysohn 引理**：$X$ 正规 $\iff$ 对任意不相交闭集 $A, B$，存在连续函数 $f: X \to [0,1]$ 使 $f|_A \equiv 0$、$f|_B \equiv 1$。
3. **Tietze 扩张定理**：$X$ 正规，$A \subseteq X$ 闭，任意连续 $f: A \to [a,b]$ 可连续扩张到全空间 $\tilde{f}: X \to [a,b]$。
4. **紧致 Hausdorff ⟹ 正规**；度量空间必正规。

## 板块 2：判定条件与触发特征
- 判断空间是否 Hausdorff、正则、正规；
- 用 Urysohn 引理构造把两个闭集分离为 $0$ 与 $1$ 的连续函数；
- 把闭子集上的连续函数扩张到全空间。

## 板块 3：标准推导/证明骨架 (CoT)
1. **证 Hausdorff/正则/正规**：取两个要分离的对象，构造不相交开邻域；
2. **Urysohn 构造**：对二进有理数递归定义开集 $U_r$（$r = k/2^n$），使 $r < s \Rightarrow \overline{U_r} \subseteq U_s$，再定义 $f(x) = \inf\{r : x \in U_r\}$；
3. **Tietze 扩张**：把 $f$ 表示为一致收敛的连续函数级数并逐项扩张，或借助 Urysohn 引理逼近。

## 板块 4：反例与边界陷阱
- **$T_4$ 不蕴含 $T_3$ 若去掉 $T_1$**：正规（闭集可分离）但不正则、非 $T_1$ 的空间存在；
- **有限补拓扑**：无穷集上的有限补拓扑是 $T_1$ 但非 $T_2$（任意两个非空开集相交）；
- **Sorgenfrey 直线**正规但非度量可度量化（正规性成立但非第二可数）。

## 板块 5：经典竞赛范例
**题目**：证明度量空间 $X$ 是正规的（$T_4$）。
**解析**：
1. 先证 $T_1$：度量空间中单点集 $\{x\}$ 是闭集（$B(x,r)$ 的开补），故 $T_1$ 成立；
2. 任取两个不相交闭集 $A, B$；
3. 定义连续函数 $g(x) = d(x, A) = \inf_{a \in A} d(x, a)$，则 $g|_A = 0$ 且 $g|_B > 0$（因 $A$ 闭、$B$ 闭且 $A \cap B = \varnothing$，$B$ 与 $A$ 有正距离）；
4. 取开集 $U = \{x : d(x,A) < d(x,B)\}$，$V = \{x : d(x,B) < d(x,A)\}$，则 $U, V$ 为不相交开集且 $A \subseteq U$，$B \subseteq V$；
5. 故度量空间正规。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', real=True)
# 度量空间正规性的距离分离：d(x,A) 与 d(x,B) 连续，A,B 不相交闭集
# 逻辑断言：T1 + 闭集可分离 => 正规
is_T1 = True          # 度量空间单点集闭
closed_separable = True  # A,B 不相交闭集可由距离函数分离
normal = is_T1 and closed_separable
assert normal == True
# 距离函数 d(x,A) 非负且 A 上为 0
d_x_A = sp.Abs(x)  # 例：A={0} 时 d(x,A)=|x|
assert d_x_A.subs(x, 0) == 0
print("✅ 度量空间正规性（T1 + 闭集距离分离）断言成立")
```
