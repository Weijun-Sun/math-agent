# Eisenstein判别法与有理域不可约多项式

## 板块 1：核心定理与公式闭式
1. **Gauss 引理 (Gauss's Lemma)**：
   设 $f(x) \in \mathbb{Z}[x]$ 是本原多项式（系数最大公约数为 1），则 $f(x)$ 在 $\mathbb{Q}[x]$ 中可约当且仅当 $f(x)$ 在 $\mathbb{Z}[x]$ 中可分解为两个次数 $\ge 1$ 的整系数多项式乘积。
2. **Eisenstein 不可约判别法**：
   设整系数多项式 $f(x) = a_n x^n + a_{n-1} x^{n-1} + \dots + a_1 x + a_0 \in \mathbb{Z}[x]$。若存在素数 $p$ 满足：
   - $p \nmid a_n$（素数不整除首项系数）；
   - $p \mid a_i \quad (\forall 0 \le i \le n-1)$（素数整除其余所有系数）；
   - $p^2 \nmid a_0$（素数平方不整除常数项）；
   则 $f(x)$ 在有理数域 $\mathbb{Q}$ 上严格不可约。
3. **平移变换法**：若 $f(x+c)$ 满足 Eisenstein 条件，则原多项式 $f(x)$ 必在 $\mathbb{Q}$ 上不可约。

## 板块 2：判定条件与触发特征
- 题面要求证明某具体或带参多项式在 $\mathbb{Q}$ 上不可约；
- 涉及 $p$ 阶分圆多项式 $\Phi_p(x) = x^{p-1} + x^{p-2} + \dots + x + 1$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **化为本原多项式**：提取系数公因数，确认满足本原条件；
2. **寻找特征素数 $p$**：
   - 直接观察常数项的质因子 $p$，检查 $p^2 \nmid a_0$ 及其他系数是否为 $p$ 的倍数；
   - 若直接形式不满足，作变量平移 $x = y + c$（通常 $c=1$ 或 $c=-1$），展开 $g(y) = f(y+c)$；
3. **应用 Eisenstein 定理**：逐项写出三条条件并断言不可约性；
4. **反证法严格闭环（若需理论证明）**：设 $f(x) = g(x)h(x)$，模 $p$ 得到 $a_n x^n \equiv b_r c_s x^{r+s} \pmod p$，导出矛盾。

## 板块 4：反例与边界陷阱
- **逆命题不成立**：不满足 Eisenstein 条件的多项式未必可约（如 $x^2 + 1$ 在 $\mathbb{Q}$ 上不可约，但找不到任何素数满足条件）；
- **首项整除陷阱**：若 $p \mid a_n$，绝不可使用该判别法。

## 板块 5：经典竞赛范例
**题目**：证明 $p$ 阶分圆多项式 $\Phi_p(x) = \frac{x^p - 1}{x - 1} = x^{p-1} + x^{p-2} + \dots + x + 1$ 在 $\mathbb{Q}$ 上不可约。
**解析步骤**：
1. 直接形式常数项为 $1$，无法直接应用；作平移代换 $x = y + 1$：
   $$\Phi_p(y+1) = \frac{(y+1)^p - 1}{y} = y^{p-1} + \binom{p}{1} y^{p-2} + \binom{p}{2} y^{p-3} + \dots + \binom{p}{p-1}$$
2. 分析系数：首项为 $1$（不被 $p$ 整除）；中间所有组合数 $\binom{p}{k} = \frac{p!}{k!(p-k)!}$ 均被 $p$ 整除；常数项为 $\binom{p}{p-1} = p$，被 $p$ 整除但 $p^2 \nmid p$；
3. 由 Eisenstein 判别法，$\Phi_p(y+1)$ 在 $\mathbb{Q}$ 上不可约，从而 $\Phi_p(x)$ 在 $\mathbb{Q}$ 上不可约。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
p = 5
Phi_5 = (x**5 - 1)/(x - 1)
# 因子分解验证不可约性
factors = sp.factor_list(Phi_5, domain='Q')
assert len(factors[1]) == 1 and factors[1][0][1] == 1
print("✅ 分圆多项式 Phi_5(x) 在 Q 上严格不可约:", factors[1][0][0])
```
