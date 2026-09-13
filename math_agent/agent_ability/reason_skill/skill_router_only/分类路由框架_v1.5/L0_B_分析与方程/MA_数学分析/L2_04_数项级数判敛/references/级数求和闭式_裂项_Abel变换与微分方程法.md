# 级数求和闭式_裂项_Abel变换与微分方程法

## 板块 1：核心定理与公式闭式
1. **裂项相消法**：若通项可分解为 $a_n = f(n) - f(n+k)$，则
$$S_N = \sum_{n=1}^N a_n = \sum_{j=1}^k f(j) - \sum_{j=1}^k f(N+j) \implies S = \sum_{j=1}^k f(j) - \lim_{N\to\infty} \sum_{j=1}^k f(N+j)$$
2. **Abel 求和公式（离散分部积分）**：设 $A_n = \sum_{k=1}^n a_k, A_0 = 0$，则
$$\sum_{k=1}^n a_k b_k = A_n b_n - \sum_{k=1}^{n-1} A_k (b_{k+1} - b_k)$$

## 板块 2：判定条件与触发特征
- 通项可写成差分 $a_n = f(n) - f(n+k)$（裂项）或乘积 $a_n b_n$（Abel 变换）；
- 级数收敛值可用幂级数在收敛半径边界取值（Abel 定理）确定。

## 板块 3：标准推导/证明骨架 (CoT)
1. **裂项识别**：把 $a_n$ 分解为相邻/隔项差，写出部分和 $S_N$ 的望远镜形式；
2. **极限求值**：$S = \lim_{N\to\infty} S_N$，尾部 $f(N+j) \to 0$ 时直接得闭式；
3. **Abel 变换**：对 $\sum a_k b_k$ 用部分和 $A_k$ 与差分 $\Delta b_k$ 重写；
4. **估值收敛**：$A_k$ 有界 + $b_k$ 单调 ⟹ 变换后的级数收敛（Dirichlet/Abel 判别法的离散版）。

## 板块 4：反例与边界陷阱
- **陷阱**：裂项相消后尾部 $f(N)$ 未必趋于 0——必须显式检验 $f(N+j)$ 的极限（如 $\sum \ln(1 + 1/n)$ 裂项后 $f(N) = \ln(N+1) \to \infty$，级数发散）；
- **陷阱**：Abel 变换中 $A_n b_n$ 的边界项不可丢（$b_n$ 无界时该项贡献主值）；
- **陷阱**：$\sum (-1)^n/n$ 条件收敛，但 Abel 变换结合 $b_n$ 单调时可用于 $\sum (-1)^n b_n/n$ 型级数求收敛值。

## 板块 5：经典竞赛范例
**题目**：求 $\sum_{n=1}^{\infty} \frac{1}{n(n+1)(n+2)}$ 的值。
**解析**：
1. 裂项：$\frac{1}{n(n+1)(n+2)} = \frac{1}{2}\left(\frac{1}{n(n+1)} - \frac{1}{(n+1)(n+2)}\right)$；
2. 部分和：$S_N = \frac{1}{2}\left(\frac{1}{1\cdot 2} - \frac{1}{(N+1)(N+2)}\right)$（望远镜）；
3. $N \to \infty$：$S = \frac{1}{2} \cdot \frac{1}{2} = \frac{1}{4}$；
4. 对称结论：$\sum_{n=1}^\infty \frac{1}{n(n+1)\cdots(n+k)} = \frac{1}{k \cdot k!}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
n = sp.Symbol('n', integer=True, positive=True)
# 裂项恒等式
term = 1 / (n * (n + 1) * (n + 2))
split = sp.Rational(1, 2) * (1 / (n * (n + 1)) - 1 / ((n + 1) * (n + 2)))
assert sp.simplify(term - split) == 0
# 级数求和
S = sp.Sum(term, (n, 1, sp.oo))
assert sp.simplify(S.doit()) == sp.Rational(1, 4)
# 一般化验证: Σ 1/(n(n+1)...(n+k)) = 1/(k·k!) 对 k=2
assert sp.Sum(1 / (n * (n + 1) * (n + 2)), (n, 1, sp.oo)).doit() == sp.Rational(1, 4)
print("✅ 裂项求和验证: Σ 1/[n(n+1)(n+2)] = 1/4")
```

