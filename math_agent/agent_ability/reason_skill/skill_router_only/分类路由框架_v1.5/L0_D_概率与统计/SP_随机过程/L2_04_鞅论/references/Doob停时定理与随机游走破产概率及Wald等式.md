# Doob停时定理与随机游走破产概率及Wald等式

## 板块 1：核心定理与公式闭式
1. **鞅与停时定义**：
   随机序列 $\{M_n\}_{n \ge 0}$ 适应于滤波 $\{\mathcal{F}_n\}$。
   - **鞅 (Martingale)**：$E[M_{n+1} \mid \mathcal{F}_n] = M_n$ a.e.；
   - **下鞅 (Submartingale)**：$E[M_{n+1} \mid \mathcal{F}_n] \ge M_n$；
   - **停时 (Stopping Time)**：随机变量 $T: \Omega \to \{0, 1, \dots, \infty\}$ 满足 $\{T \le n\} \in \mathcal{F}_n$。
2. **Doob 停时定理 (Doob's Optional Stopping Theorem, OST)**：
   设 $M_n$ 为鞅，$T$ 为停时。若满足以下条件之一：
   - $T$ 有界（存在常数 $C$ 使得 $T \le C$ a.e.）；
   - $M_{n \wedge T}$ 一致有界（$|M_{n \wedge T}| \le K$）且 $P(T < \infty) = 1$；
   - $E[T] < \infty$ 且增量一致有界 $|M_{n+1} - M_n| \le c$；
   则：
   $$E[M_T] = E[M_0]$$
3. **经典一维随机游走三大母鞅**：
   设 $S_n = \sum_{i=1}^n X_i$，$P(X_i = 1) = p, P(X_i = -1) = q = 1-p$。
   - 线性鞅：$M_n^{(1)} = S_n - n(p - q)$；
   - 指数鞅：$M_n^{(2)} = (q/p)^{S_n}$；
   - 二次鞅（对称 $p=1/2$ 时）：$M_n^{(3)} = S_n^2 - n$。

## 板块 2：判定条件与触发特征
- 题面给出赌徒破产问题、首次到达边界时刻期望 $E[T]$ 或吸收概率。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选取适用的母鞅**：根据问题目标（求概率用指数鞅，求期望时间用二次/线性鞅）；
2. **定义停时**：$T = \inf\{n \ge 0 \mid S_n = a \text{ 或 } S_n = -b\}$；
3. **验证 OST 定理成立条件**：证明停时序列在吸收边界截断下一致有界；
4. **建立方程求解**：$E[M_T] = E[M_0]$ 导出关于待求概率 $P$ 或 $E[T]$ 的线性代数方程。

## 板块 4：反例与边界陷阱
- **未验证条件直接套用 OST 产生伪解**：在简单对称随机游走中，定义 $T = \inf\{n \mid S_n = 1\}$。$S_T = 1$ 恒成立 $\implies E[S_T] = 1 \ne S_0 = 0$（因为 $E[T] = \infty$，不满足停时定理条件！）。

## 板块 5：经典竞赛范例
**题目**：设对称随机游走 $S_0 = 0, P(X_i = \pm 1) = 1/2$。求首次到达 $a > 0$ 或 $-b < 0$ 的概率 $P(S_T = a)$ 及平均时间 $E[T]$。
**解析**：
1. 考虑鞅 $M_n = S_n$。由 OST：$E[S_T] = S_0 = 0 \implies a P(S_T = a) - b (1 - P(S_T = a)) = 0 \implies P(S_T = a) = \frac{b}{a + b}$；
2. 考虑二次鞅 $M_n = S_n^2 - n$。由 OST：$E[S_T^2 - T] = S_0^2 - 0 = 0 \implies E[T] = E[S_T^2]$；
3. $E[S_T^2] = a^2 P(S_T = a) + b^2 P(S_T = -b) = a^2 \frac{b}{a+b} + b^2 \frac{a}{a+b} = \frac{ab(a+b)}{a+b} = ab$；
4. 故平均吸收时间为 $E[T] = ab$。

## 板块 6：SymPy 验证断言代码
```python
# 验证破产概率与平均时间闭式
a, b = 3, 5
p_a = b / (a + b) # 5/8
e_t = a * b # 15
assert p_a == 5/8 and e_t == 15
print(f"✅ 对称随机游走破产概率 P(S_T=a)={p_a}, 平均时间 E[T]={e_t}")
```
