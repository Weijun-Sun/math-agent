# 函数列与函数项级数一致收敛判定_Weierstrass_M_Dini

## 板块 1：核心定理与公式闭式
1. **Weierstrass M-判别法（强判别法）**：
   若 $\forall x \in I, |u_n(x)| \le M_n$，且正项数项级数 $\sum M_n < +\infty$，则 $\sum u_n(x)$ 在 $I$ 上**绝对且一致收敛**。
2. **上确界判别法（充要条件）**：
   $f_n(x) \rightrightarrows f(x) \iff \lim_{n \to \infty} \sup_{x \in I} |f_n(x) - f(x)| = 0$。
3. **Dini 定理（紧集单调单向定理）**：
   若 $K$ 为紧集，$f_n \in C(K)$ 逐点单调收敛到连续函数 $f \in C(K)$，则 $f_n \rightrightarrows f$ 在 $K$ 上一致收敛。

## 板块 2：判定条件与触发特征
- 被积函数或项可直接用与 $x$ 无关的正数列 $M_n$ 控制；
- 若无法控制，求导寻找极值点 $x_n$，代入考查 $\sup_x |f_n(x) - f(x)|$ 的极限。

## 板块 3：标准推导/证明骨架 (CoT)
1. **M-判别**：找 $|u_n(x)| \le M_n$ 且 $\sum M_n < \infty$，用优级数余项一致控制 $\sum_{n>N}|u_n(x)|$；
2. **上确界法**：计算/估计 $\sup_x |f_n(x) - f(x)|$（对 $x$ 求导找极值点代入），极限为 0 则一致收敛；
3. **Dini**：验证紧集 $K$、$f_n$ 连续、逐点单调、极限连续，直接断言一致收敛；
4. **否定路径**：找一点列 $x_n$ 使 $|f_n(x_n) - f(x_n)| \ge \epsilon$ 则不一致收敛。

## 板块 4：反例与边界陷阱
- **陷阱**：Dini 定理要求紧集 + 单调性 + 连续极限——去掉任一条件都失败：$f_n = x^n$ 于 $[0,1]$ 单调但不一致收敛（极限不连续）；$f_n = \frac{nx}{1+nx}$ 单调、极限连续但 $K = [0,\infty)$ 非紧，不一致收敛；
- **陷阱**：M-判别法的 $M_n$ 必须是**与 $x$ 无关**的收敛优级数——$|u_n(x)| \le M_n(x)$ 型不足；
- **陷阱**：上确界法求极值点时 $x$ 可能在端点，需同时检查端点值。

## 板块 5：经典竞赛范例
**题目**：证明 $f_n(x) = \frac{nx}{1 + n^2 x^2}$ 在 $[0, 1]$ 上一致收敛（求极限并估计上确界）。
**解析**：
1. 逐点极限：$x = 0$ 时 $f_n(0) = 0$；$x > 0$ 时 $f_n(x) \sim \frac{1}{nx} \to 0$，故 $f \equiv 0$；
2. 上确界：$f_n'(x) = \frac{n(1 - n^2 x^2)}{(1+n^2x^2)^2}$，极值点 $x_n = \frac{1}{n}$；
3. $\sup_{[0,1]} f_n = f_n(1/n) = \frac{1}{2}$（$f_n$ 在 $x_n$ 处取最大值）；
4. $\lim \sup |f_n - 0| = \frac{1}{2} \ne 0$——**不一致收敛**！逐点收敛但上确界不趋于 0。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', positive=True)
n = sp.Symbol('n', positive=True)
f_n = n * x / (1 + n**2 * x**2)
# 极值点: f_n'(x) = 0 ⟹ x = 1/n
fp = sp.simplify(sp.diff(f_n, x))
crit = sp.solve(sp.Eq(fp, 0), x)
assert sp.simplify(crit[0] - 1 / n) == 0
# 上确界 = f_n(1/n) = 1/2 ≠ 0
sup = sp.simplify(f_n.subs(x, 1 / n))
assert sup == sp.Rational(1, 2)
# 逐点极限为 0
assert sp.limit(f_n, n, sp.oo) == 0
print("✅ 上确界法验证: sup f_n = 1/2 不趋于 0, 逐点收敛但不一致收敛")
```

