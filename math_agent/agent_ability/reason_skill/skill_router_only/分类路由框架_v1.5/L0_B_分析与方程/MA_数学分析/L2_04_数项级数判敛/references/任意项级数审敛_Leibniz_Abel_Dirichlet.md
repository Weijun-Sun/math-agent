# 任意项级数审敛_Leibniz_Abel_Dirichlet

## 板块 1：核心定理与公式闭式
1. **Leibniz 判别法**：交错级数 $\sum (-1)^n a_n$（$a_n > 0$），若 $a_n$ 单调递减且 $\lim a_n = 0$，则级数收敛，且余项满足 $|R_n| \le a_{n+1}$。
2. **Abel 判别法**：$\sum a_n$ 收敛，$\{b_n\}$ 单调有界 $\implies \sum a_n b_n$ 收敛。
3. **Dirichlet 判别法**：部分和 $A_n = \sum_{k=1}^n a_k$ 有界，$\{b_n\}$ 单调趋于 $0 \implies \sum a_n b_n$ 收敛。

## 板块 2：判定条件与触发特征
- 级数项正负交替或带三角因子 $\sin n, \cos n$；
- 绝对收敛不成立，需证条件收敛。

## 板块 3：标准推导/证明骨架 (CoT)
1. **交错识别**：形如 $\sum (-1)^n a_n$（$a_n \ge 0$）用 Leibniz：验证 $a_n$ 单调递减 + $\lim a_n = 0$；
2. **部分和有界 + 单调因子**：$\sum a_n b_n$ 中 $A_n$ 有界（如 $\sum \sin n$ 用 Dirichlet 引理有界）、$b_n \downarrow 0$ → Dirichlet；
3. **收敛因子 + 单调有界**：$\sum a_n$ 收敛、$b_n$ 单调有界 → Abel；
4. **绝对收敛检验**：对 $\sum |a_n b_n|$ 再判一次（$\sin^2 n = \frac{1-\cos 2n}{2}$ 技巧）；
5. **余项估计**：Leibniz 级数余项 $|R_n| \le a_{n+1}$ 用于近似计算误差界。

## 板块 4：反例与边界陷阱
- **陷阱**：Leibniz 要求 $a_n$ 单调递减——$a_n = \frac{1}{n} + \frac{(-1)^n}{n^2}$ 型非单调反例：$\sum (-1)^n a_n$ 仍收敛但 Leibniz 不能直接用；
- **陷阱**：$\sum_{n} \frac{\sin n}{n}$ 收敛（Dirichlet：$\sum_{k=1}^n \sin k$ 有界，$1/n \downarrow 0$），但 $\sum \frac{|\sin n|}{n}$ 发散——条件收敛的典型；
- **陷阱**：$b_n$ 单调的条件在 Dirichlet/Abel 中不可省：$b_n = \frac{1}{n}(1 + \frac{1}{2}\sin n)$ 非单调且 $\sum \frac{\sin n}{n}(1+\frac12\sin n)$ 未必收敛。

## 板块 5：经典竞赛范例
**题目**：证明 $\sum_{n=1}^{\infty} \frac{\sin n}{n}$ 条件收敛。
**解析**：
1. 收敛性：$\left|\sum_{k=1}^n \sin k\right| = \left|\frac{\cos\frac12 - \cos(n+\frac12)}{2\sin\frac12}\right| \le \frac{1}{\sin\frac12}$ 有界；
2. $\frac{1}{n}$ 单调递减趋于 0；
3. Dirichlet 判别法：$\sum \frac{\sin n}{n}$ 收敛；
4. 非绝对收敛：$|\sin n| \ge \sin^2 n = \frac{1 - \cos 2n}{2}$，$\sum \frac{1 - \cos 2n}{2n}$ 发散（$\sum \frac{1}{2n}$ 发散，$\sum \frac{\cos 2n}{2n}$ 收敛），故 $\sum \frac{|\sin n|}{n} = \infty$；
5. 结论：条件收敛。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
n = sp.Symbol('n', integer=True, positive=True)
# 部分和有界性: |Σ_{k=1}^n sin k| = |cos(1/2)-cos(n+1/2)| / (2 sin(1/2))
S = sp.Sum(sp.sin(k), (k, 1, n)).doit() if False else None
# 数值验证部分和有界
import mpmath as mp
bounded = max(abs(sum(mp.sin(k) for k in range(1, N+1))) for N in range(1, 2000))
bound = float(1 / mp.sin(0.5))
assert bounded <= bound + 1e-9
# 数值求和 Σ sin n / n ≈ 1.0708
val = float(mp.nsum(lambda k: mp.sin(k) / k, [1, mp.inf]))
assert 1.06 < val < 1.08
print(f"✅ Dirichlet 验证: |Σ sin k| ≤ {bound:.3f}, Σ sin n/n = {val:.4f}")
```

