# Chern类与Chern-Weil理论

## 板块 1：核心定理与公式闭式
1. **Chern–Weil 同态**：对复向量丛 $E\to M$ 上的联络，曲率形式 $\Omega$，定义总 Chern 类
   $$c(E)=\det\left(I+\frac{i\Omega}{2\pi}\right)=1+c_1(E)+c_2(E)+\cdots$$
   展开后 $c_k(E)\in H^{2k}(M;\mathbb{R})$。
2. **分量形式**：
   $$c_1(E)=\frac{i}{2\pi}\operatorname{tr}\Omega,\qquad c_2(E)=\frac{1}{8\pi^2}\left((\operatorname{tr}\Omega)^2-\operatorname{tr}(\Omega^2)\right)$$
3. **良定性**：$c(E)$ 的上同调类与联络选取无关（Chern–Weil 定理的核心结论）。
4. **可加性**：$c(E\oplus F)=c(E)\,c(F)$；直和的总类为各因子的乘积。

## 板块 2：判定条件与触发特征
- 题面要求计算 Chern 类、验证 Chern-Weil 展开，或证明示性类与联络无关；
- 出现"Chern 类、Chern-Weil、总 Chern 类、$\det(I+i\Omega/2\pi)$、示性类"等关键词；
- 涉及线丛的 $c_1$、复射影空间 $\mathbb{CP}^n$ 的 Chern 类等。

## 板块 3：标准推导/证明骨架 (CoT)
1. **算曲率形式**：由联络得 $\Omega$；
2. **构造多项式**：$c(E)=\det(I+i\Omega/2\pi)$；
3. **展开**：按 2-形式的阶展开得 $c_0=1,c_1,c_2,\dots$；
4. **验无关性**：用 Bianchi 恒等式证明改变联络只差一个恰当形式，故上同调类不变。

## 板块 4：反例与边界陷阱
- **代表依赖联络**：$c_k$ 的闭形式代表依赖联络，但上同调类无关；
- **次数**：$c_k$ 是 $2k$ 次上同调类，$k$ 超过 $\operatorname{rank}E$ 时为零；
- **直和公式**：$c(E\oplus F)=c(E)c(F)$ 用于分解丛，但不能误用于张量积。

## 板块 5：经典竞赛范例
**题目**：验证 $2\times 2$ 复矩阵 $A$ 的 Chern-Weil 展开 $\det(I+A)=1+\operatorname{tr}A+\det A$。
**解析**：
1. 设 $A=\begin{pmatrix}a&b\\c&d\end{pmatrix}$，$I+A=\begin{pmatrix}1+a&b\\c&1+d\end{pmatrix}$；
2. $\det(I+A)=(1+a)(1+d)-bc=1+a+d+ad-bc$；
3. $\operatorname{tr}A=a+d$，$\det A=ad-bc$；
4. 故 $\det(I+A)=1+\operatorname{tr}A+\det A$，即 $c_1=\operatorname{tr}A$，$c_2=\det A$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
a, b, c, d = sp.symbols('a b c d')
A = sp.Matrix([[a, b], [c, d]])
det_IA = sp.expand((sp.eye(2) + A).det())
assert sp.simplify(det_IA - (1 + A.trace() + A.det())) == 0
c1 = A.trace(); c2 = A.det()
print("✅ Chern-Weil: det(I+A)=1+tr A+det A, c1=tr A, c2=det A 断言成立")
```
