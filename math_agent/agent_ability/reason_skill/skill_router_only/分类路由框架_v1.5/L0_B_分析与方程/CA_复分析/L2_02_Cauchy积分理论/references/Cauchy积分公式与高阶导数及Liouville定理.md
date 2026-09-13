# Cauchy积分公式与高阶导数及Liouville定理

## 板块 1：核心定理与公式闭式
1. **Cauchy-Goursat 闭路积分定理**：
   若 $f(z)$ 在单连通区域 $D$ 内全纯，则对 $D$ 内任意闭曲线 $\gamma$：
   $$\oint_\gamma f(z) dz = 0$$
2. **Cauchy 高阶导数积分公式 (Cauchy's Integral Formula)**：
   若 $f(z)$ 在区域 $D$ 内全纯，$\gamma$ 为包围 $z_0$ 的正向简单闭曲线，则 $f(z)$ 在 $z_0$ 处具有任意阶导数，且：
   $$f^{(n)}(z_0) = \frac{n!}{2\pi i} \oint_\gamma \frac{f(z)}{(z - z_0)^{n+1}} dz \quad (n = 0, 1, 2, \dots)$$
3. **Cauchy 不等式与 Liouville 定理**：
   在圆盘 $|z - z_0| \le R$ 上 $|f(z)| \le M$，则 $|f^{(n)}(z_0)| \le \frac{n! M}{R^n}$。
   - **Liouville 定理**：全平面 $\mathbb{C}$ 上的有界整函数必为常数函数。
4. **代数基本定理 (Fundamental Theorem of Algebra)**：
   任意 $n \ge 1$ 次复系数多项式 $P(z)$ 在 $\mathbb{C}$ 中必有零点。
   （反证法证明：若 $P(z) \ne 0$，则 $f(z) = 1/P(z)$ 是全平面有界整函数，由 Liouville 定理必为常数，矛盾！）。

## 板块 2：判定条件与触发特征
- 计算形如 $\oint_{|z|=R} \frac{e^z}{(z-1)^3} dz$ 的复积分；
- 证明整函数的增长阶与多项式次数关系（若 $|f(z)| \le C(1 + |z|^k)$，则 $f$ 为不超过 $k$ 次多项式）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **确定积分曲线内的孤立奇点**：确定奇点 $z_0$ 的位置与重数 $n+1$；
2. **提取全纯函数母体**：将积分写为 $\oint \frac{g(z)}{(z - z_0)^{n+1}} dz$，其中 $g(z)$ 在围道内全纯；
3. **应用高阶导数公式**：直接输出积分值 $I = \frac{2\pi i}{n!} g^{(n)}(z_0)$。

## 板块 4：反例与边界陷阱
- **奇点在围道外部**：若被积函数的奇点全部落在围道 $\gamma$ 的**外部**，则由 Cauchy 积分定理积分为 0，切勿机械套用导数公式！

## 板块 5：经典竞赛范例
**题目**：计算复积分 $I = \oint_{|z|=2} \frac{\cos z}{(z - 1)^3} dz$。
**解析**：
1. 奇点 $z_0 = 1$ 落在圆盘 $|z| < 2$ 内部，且阶数 $n+1 = 3 \implies n = 2$；
2. 令 $g(z) = \cos z$ 在全复平面全纯；
3. 计算二阶导数：$g'(z) = -\sin z, g''(z) = -\cos z \implies g''(1) = -\cos 1$；
4. 由 Cauchy 高阶导数积分公式：$I = \frac{2\pi i}{2!} g''(1) = -\pi i \cos 1$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
z = sp.Symbol('z')
# 留数验证 Cauchy 导数公式
res = sp.residue(sp.cos(z)/(z - 1)**3, z, 1)
assert res == -sp.cos(1)/2
integral_val = 2 * sp.pi * sp.I * res
assert integral_val == -sp.pi * sp.I * sp.cos(1)
print("✅ Cauchy 高阶导数复积分断言成功:", integral_val)
```
