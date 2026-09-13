# Laplace变换求解初值问题

## 板块 1：核心定理与公式闭式
1. **导数的 Laplace 变换（含初值项）**：
   $$\mathcal{L}\{y'\}(s) = sY(s) - y(0),\qquad \mathcal{L}\{y''\}(s) = s^2Y(s) - s\,y(0) - y'(0)$$
   高阶类推：$\mathcal{L}\{y^{(n)}\} = s^nY - s^{n-1}y(0) - s^{n-2}y'(0) - \cdots - y^{(n-1)}(0)$。**初值项必须带负号**。
2. **Laplace 变换解初值问题流程**：
   对 $ay'' + by' + cy = f(t)$ 逐项取 Laplace，得关于 $Y(s)$ 的代数方程：
   $$(as^2 + bs + c)Y(s) = a\big(s\,y(0) + y'(0)\big) + b\,y(0) + F(s)$$
   解出 $Y(s)$ 后作逆变换 $y(t) = \mathcal{L}^{-1}\{Y\}(s)$。
3. **常用变换表**：
   $$\mathcal{L}\{e^{at}\} = \frac{1}{s-a},\quad \mathcal{L}\{\cos\omega t\} = \frac{s}{s^2+\omega^2},\quad \mathcal{L}\{\sin\omega t\} = \frac{\omega}{s^2+\omega^2},\quad \mathcal{L}\{t^n\} = \frac{n!}{s^{n+1}}$$
   逆变换对应：$\mathcal{L}^{-1}\{\frac{1}{s^2+\omega^2}\} = \frac{1}{\omega}\sin\omega t$（**勿漏 $1/\omega$**）。
4. **rest 初始条件**：$y(0) = y'(0) = 0$ 时初值项全为 $0$，代数方程最简。

## 板块 2：判定条件与触发特征
- 线性常系数微分方程带初值 $y(0), y'(0)$，题面明确要求 "Use the Laplace transform"；
- 右端 $f(t)$ 是常见函数（常数、$\sin$、$\cos$、$e^{at}$、方波、冲激 $\delta$）；
- 解出的 $Y(s)$ 是有理分式，需部分分式后逆变换；
- 初值非零（如 $y(0)=1, y'(0)=0$）时最易在初值项符号/漏项上出错。

## 板块 3：标准推导/证明骨架 (CoT)
1. **逐项取 Laplace**：对 $y''$ 写 $s^2Y - sy(0) - y'(0)$、对 $y'$ 写 $sY - y(0)$、对 $f(t)$ 查表，**初值项每一步显式带负号写出**；
2. **代入初值**：把 $y(0), y'(0)$ 数值代入，整理成关于 $Y(s)$ 的代数方程；
3. **解出 $Y(s)$**：移项合并为有理分式 $P(s)/Q(s)$，分步核对分子合并（如 $s\cdot y(0) + y'(0) + F(s)$ 通分后分子）；
4. **部分分式分解**：分母因式分解、设分式、通分比较系数（见"部分分式分解与逆变换"卡）；
5. **逆变换**：逐项查表，注意 $1/(s^2+\omega^2) \to \frac{1}{\omega}\sin\omega t$；
6. **验初值**：逆变换后代入 $y(0), y'(0)$ 核对，能抓住漏项（如 $y'(0)$ 对不上即漏项）。

## 板块 4：反例与边界陷阱
- **初值项漏项/符号反**：$\mathcal{L}\{y''\} = s^2Y - s\,y(0) - y'(0)$，漏 $-sy(0)$ 或把 $y(0)$ 配到错误幂次会导致 $Y(s)$ 整体错误；**验 $y'(0)$ 能抓出漏项**；
- **逆变换漏 $1/\omega$**：$\mathcal{L}^{-1}\{1/(s^2+\omega^2)\} = \frac{1}{\omega}\sin\omega t$，少写 $1/\omega$ 是高频错误（如 $\frac{1}{s^2+4}$ 逆变换为 $\frac{1}{2}\sin 2t$）；
- **部分分式系数方程组列错**：$(As+B)(s^2+4) + (Cs+D)(s^2+1)$ 展开后逐幂次对照原分子，每列一个方程核一眼，分解后**通分验算还原分子**；
- **整理 $Y(s)$ 分子越滚越乱**：分步核对分子合并，每一步验证再进入下一步。

## 板块 5：经典竞赛范例
**题目**：用 Laplace 变换求 $y'' + 4y = \sin t,\; y(0) = 1,\; y'(0) = 0$。
**解析**：
1. $\mathcal{L}\{y''\} = s^2Y - s\cdot 1 - 0 = s^2Y - s$，$\mathcal{L}\{4y\} = 4Y$，$\mathcal{L}\{\sin t\} = \frac{1}{s^2+1}$；
2. 代数方程 $(s^2 + 4)Y = s + \frac{1}{s^2+1}$，故 $Y(s) = \frac{s}{s^2+4} + \frac{1}{(s^2+4)(s^2+1)}$；
3. 部分分式 $\frac{1}{(s^2+4)(s^2+1)} = \frac{A}{s^2+1} + \frac{B}{s^2+4}$：$1 = A(s^2+4) + B(s^2+1)$，比较系数得 $A = 1/3, B = -1/3$；
4. 逆变换：$\frac{s}{s^2+4} \to \cos 2t$，$\frac{1/3}{s^2+1} \to \frac{1}{3}\sin t$，$-\frac{1/3}{s^2+4} \to -\frac{1}{6}\sin 2t$（$1/\omega$ 因子）；
5. $y(t) = \cos 2t + \frac{1}{3}\sin t - \frac{1}{6}\sin 2t$；验 $y(0) = 1$、$y'(0) = 2\cdot 0 + \frac{1}{3} - \frac{1}{3} = 0$ ✓。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
t = sp.symbols('t', positive=True)
s = sp.symbols('s')

# 解法: y''+4y=sin t, y(0)=1, y'(0)=0
# L[y''] = s^2 Y - s*y(0) - y'(0) = s^2 Y - s
Y = sp.symbols('Y')
Ysol = sp.cancel((s + 1/(s**2 + 1)) / (s**2 + 4))
ysol = sp.inverse_laplace_transform(Ysol, s, t)
expected = sp.cos(2*t) + sp.S(1)/3*sp.sin(t) - sp.S(1)/6*sp.sin(2*t)
assert sp.simplify(ysol - expected) == 0
print("OK Laplace 初值问题:", ysol)

# 验证 y(0)=1, y'(0)=0
assert sp.simplify(ysol.subs(t, 0)) == 1
assert sp.simplify(sp.diff(ysol, t).subs(t, 0)) == 0
print("OK 初值核对: y(0)=1, y'(0)=0")

# 标准逆变换 1/(s^2+4) -> (1/2) sin 2t
ft = sp.inverse_laplace_transform(1/(s**2 + 4), s, t)
assert sp.simplify(ft - sp.sin(2*t)/2) == 0
print("OK 逆变换 1/(s^2+4) -> sin(2t)/2 (勿漏 1/omega)")
```
