# 边值问题可解性与Fredholm择一

## 板块 1：核心定理与公式闭式
1. **Fredholm 择一 (Fredholm Alternative)**：
   对自伴边值问题 $Ly = f$（$L = -(p\,\cdot')' + q$ 带齐次分离边界）：
   - 若齐次问题 $Ly = 0$ **只有零解**，则对任意 $f$ 非齐次问题**唯一可解**；
   - 若齐次问题有**非零解** $\varphi_1, \ldots, \varphi_k$（特征值问题），则非齐次可解当且仅当 $f$ 与所有齐次解正交：
     $$\langle f, \varphi_i\rangle = \int_a^b f(x)\varphi_i(x)\,dx = 0\quad (i = 1, \ldots, k)$$
2. **可解性条件来源**：$\langle Ly, \varphi\rangle = \langle y, L\varphi\rangle = \langle y, 0\rangle = 0$（$\varphi$ 为齐次伴随解，自伴时即齐次解），故 $\langle f, \varphi\rangle = 0$ 为必要条件；Fredholm 择一说明它也是充分条件。
3. **Green 表示**：齐次仅零解时解由 Green 算子给出
   $$u(x) = \int_a^b G(x, \xi)f(\xi)\,d\xi$$
4. **共振例**：$-u'' = \lambda u$，$u(0) = u(1) = 0$ 的特征值为 $\lambda_n = (n\pi)^2$、特征函数 $\sin(n\pi x)$。非齐次 $-u'' = \lambda_n u + f$ 在特征值处须满足
   $$\int_0^1 f(x)\sin(n\pi x)\,dx = 0$$
   否则无解（共振）。

## 板块 2：判定条件与触发特征
- 边值问题 $Ly = f$ 是否可解/解是否唯一；
- 齐次问题有非零解（特征值问题）时判非齐次可解性；
- $-u'' = f$（$u(0) = u(1) = 0$）求可解性与解表示；
- 特征值处共振（$\lambda = \lambda_n$ 时 $f$ 与特征函数不正交则无解）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **解齐次边值**：$Ly = 0$ + 边条件，判定齐次解空间是 $\{0\}$ 还是含非零解；
2. **判可解性**：
   - 齐次仅零解 → 对任意 $f$ 唯一可解；
   - 齐次有非零解 → Fredholm 条件 $\langle f, \varphi_i\rangle = 0$（$i = 1, \ldots, k$）；
3. **表示解**：齐次零解时 $u = \int G(x,\xi)f(\xi)\,d\xi$（Green 存在）；齐次非零解时给正交条件；
4. **共振特例**：$\lambda$ 等于特征值时须检查 $f$ 与对应特征函数是否正交。

## 板块 4：反例与边界陷阱
- **齐次解空间判断错**：先解 $Ly = 0$ 并明确是零解还是非零解，再下结论；
- **Fredholm 条件方向**：可解条件是 $\langle f, \varphi\rangle = 0$（**等于** 0），不是 $\ne 0$；
- **共振时误断言唯一解**：$\lambda = \lambda_n$ 且 $f$ 不与 $\sin(n\pi x)$ 正交则**无解**（不是唯一解）；
- **可解性结论空泛**：不能只写"存在唯一解"，要给出齐次解空间判断 + Green 表示或正交条件；
- **Green 存在性与齐次零解的等价**：齐次仅零解 ⟺ Green 存在 ⟺ 任意 $f$ 唯一可解。

## 板块 5：经典竞赛范例
**题目**：讨论 $-u'' = f(x)$，$u(0) = u(1) = 0$ 的可解性并给出解。
**解析**：
1. 齐次 $u'' = 0$，$u(0) = u(1) = 0 \Rightarrow u \equiv 0$（唯一零解）；
2. 齐次仅零解 → 对任意连续 $f$ 非齐次**唯一可解**（无额外正交条件）；
3. 解 $u(x) = \int_0^1 G(x,\xi)f(\xi)\,d\xi$，$G(x,\xi) = \min(x,\xi) - x\xi$。

**题目**：$-u'' = \lambda u$，$u(0) = u(1) = 0$ 的特征值 $\lambda_n = (n\pi)^2$。讨论 $-u'' = \lambda_n u + f$ 的可解性。
**解析**：
1. 齐次 $-u'' = \lambda_n u$ 有非零解 $\sin(n\pi x)$（特征函数）；
2. 由 Fredholm 择一，非齐次可解当且仅当 $\int_0^1 f(x)\sin(n\pi x)\,dx = 0$；
3. 否则（$\langle f, \sin(n\pi x)\rangle \ne 0$）**无解**（共振）；
4. 可解时解不唯一（加齐次解 $c\sin(n\pi x)$ 仍是解）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.symbols('x')

# Fredholm: -u''=λu, u(0)=u(1)=0, λ=(2π)^2 时特征函数 sin(2πx)
# f=sin(2πx) 与特征函数共振: <f, sin(2πx)>=1/2 ≠ 0 -> 无解
f = sp.sin(2*sp.pi*x)
inner = sp.integrate(f*sp.sin(2*sp.pi*x), (x, 0, 1))
assert sp.simplify(inner) == sp.Rational(1,2)   # 非 0 -> 共振不可解
print("OK Fredholm: <sin(2πx), sin(2πx)>=1/2≠0 -> 共振无解")

# f=cos(2πx) 与 sin(2πx) 正交 -> 可解
f2 = sp.cos(2*sp.pi*x)
inner2 = sp.integrate(f2*sp.sin(2*sp.pi*x), (x, 0, 1))
assert sp.simplify(inner2) == 0
print("OK Fredholm: <cos(2πx), sin(2πx)>=0 -> 可解")

# 齐次仅零解: -u''=0, u(0)=u(1)=0 -> u≡0
y = sp.Function('y')
sol = sp.dsolve(sp.Eq(y(x).diff(x, 2), 0), y(x), ics={y(0): 0, y(1): 0})
assert sp.simplify(sol.rhs) == 0
print("OK 齐次 -u''=0 边值唯一零解 -> 任意 f 唯一可解")

# 解表示: -u''=sin(πx), u(0)=u(1)=0 -> u=sin(πx)/π^2
u = sp.sin(sp.pi*x)/sp.pi**2
assert sp.simplify(-sp.diff(u, x, 2) - sp.sin(sp.pi*x)) == 0
assert sp.simplify(u.subs(x, 0)) == 0 and sp.simplify(u.subs(x, 1)) == 0
print("OK 解表示 u=sin(πx)/π^2 满足 -u''=sin(πx) 与边值")
```
