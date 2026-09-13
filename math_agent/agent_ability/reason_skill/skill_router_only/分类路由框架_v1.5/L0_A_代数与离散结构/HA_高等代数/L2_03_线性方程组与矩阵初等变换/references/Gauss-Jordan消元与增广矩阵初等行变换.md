# Gauss-Jordan消元与增广矩阵初等行变换

## 板块 1：核心定理与公式闭式
1. **Rouché-Capelli 定理 (线性方程组相容性判定定理)**：
   线性方程组 $Ax = b$ 有解当且仅当系数矩阵的秩等于增广矩阵的秩：
   $$\text{rank}(A) = \text{rank}(A \mid b)$$
   - 若 $\text{rank}(A) = \text{rank}(A \mid b) = n$（未知量个数），方程组有唯一解；
   - 若 $\text{rank}(A) = \text{rank}(A \mid b) = r < n$，方程组有无穷多解，自由度为 $n - r$；
   - 若 $\text{rank}(A) < \text{rank}(A \mid b)$，方程组无解。
2. **Gauss-Jordan 消元矩阵乘法表示**：
   存在可逆矩阵 $P$ 使得 $P(A \mid b) = (R \mid \tilde{b})$，其中 $R$ 为行阶梯最简形 (RREF)。

## 板块 2：判定条件与触发特征
- 题面给出带参数 $\lambda, \mu$ 的线性方程组，要求讨论有唯一解、无解、无穷多解的参数范围；
- 求解矩阵方程 $AXB = C$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写出增广矩阵**：构造 $(A \mid b)$；
2. **初等行变换化阶梯形**：选择非零主元，自上而下消去下方元素，自下而上回代消去上方元素；
3. **主元与自由元分离**：确定主元列下标 $j_1 < j_2 < \dots < j_r$，其余变量设为自由参数 $c_1, \dots, c_{n-r}$；
4. **参数临界值讨论**：分析主元表达式为 0 时的分歧情况。

## 板块 4：反例与边界陷阱
- **列变换陷阱**：解方程组时**绝对不能做初等列变换**，初等列变换会改变解向量的分量含义；
- **除以零陷阱**：在参数讨论中用参数除行时，必须先单独讨论参数等于 0 的情形。

## 板块 5：经典竞赛范例
**题目**：设 $a, b, c$ 互不相等。解关于 $x, y, z$ 的线性方程组：$\begin{cases} x + y + z = 1 \\ ax + by + cz = d \\ a^2 x + b^2 y + c^2 z = d^2 \end{cases}$。
**解析**：系数矩阵为 Vandermonde 矩阵，$\det(A) = (b-a)(c-a)(c-b) \ne 0$。由 Cramer 法则，解为 $x = \frac{(d-b)(d-c)}{(a-b)(a-c)}, y = \frac{(d-a)(d-c)}{(b-a)(b-c)}, z = \frac{(d-a)(d-b)}{(c-a)(c-b)}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[1, 1, 1], [1, 2, 3], [2, 3, 4]])
b = sp.Matrix([1, 2, 3])
sol, params = A.gauss_jordan_solve(b)
assert A * sol == b
print("✅ Gauss-Jordan 消元求解成功:", sol)
```
