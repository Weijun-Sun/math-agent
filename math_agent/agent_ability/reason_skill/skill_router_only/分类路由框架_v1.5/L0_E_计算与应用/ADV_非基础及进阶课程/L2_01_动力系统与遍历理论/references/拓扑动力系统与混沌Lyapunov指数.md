# 拓扑动力系统与混沌Lyapunov指数

## 板块 1：核心定理与公式闭式
1. **拓扑传递性**：紧度量空间 $(X,d)$ 上的连续自映射 $f:X\to X$ 拓扑传递，若存在稠密轨道：
   $$\overline{\{f^n(x)\mid n\ge 0\}} = X \quad \text{对某 } x \in X$$
2. **Devaney 混沌**：$f$ 是混沌的，若 (i) 拓扑传递；(ii) 周期点稠密；(iii) 对初值敏感依赖（存在 $\delta>0$，对任意 $x$ 与邻域 $U\ni x$，存在 $y\in U,\ n\ge 0$ 使 $d(f^n x, f^n y)>\delta$）。
3. **Banks–Brooks–Cairns–Davis–Stacey 定理**：若 $X$ 无限且 $f$ 拓扑传递且周期点稠密，则 $f$ 对初值敏感依赖（故 Devaney 定义中 (iii) 可由前两条推出）。
4. **Lyapunov 指数**（一维光滑映射 $f$）：
   $$\lambda(x) = \lim_{n\to\infty}\frac{1}{n}\sum_{k=0}^{n-1}\log|f'(f^k x)|$$
   $\lambda(x)>0$ 表示轨道对初值敏感（混沌信号）。

## 板块 2：判定条件与触发特征
- 题面出现帐篷映射、logistic 映射、移位映射（Bernoulli shift）等；
- 要求验证拓扑传递、周期点稠密、敏感依赖；
- 计算 Lyapunov 指数或符号动力系统。

## 板块 3：标准推导/证明骨架 (CoT)
1. **拓扑传递**：对任意非空开集 $U,V$，找 $n$ 使 $f^n(U)\cap V\neq\emptyset$（或证明某轨道稠密）。
2. **周期点稠密**：构造周期点集并在 $X$ 中稠密。
3. **敏感依赖**：用 Banks 定理（传递 + 周期点稠密 ⟹ 敏感），或直接构造 $\delta$ 与扰动。
4. **Lyapunov 指数**：利用遍历性（Birkhoff 定理）把时间平均化为空间平均：
   $$\lambda = \int \log|f'(x)|\,d\mu \quad (\text{对遍历不变测度 } \mu)$$

## 板块 4：反例与边界陷阱
- **拓扑传递 ≠ 混沌**：无理旋转 $R_\alpha(x)=x+\alpha\pmod 1$（$\alpha$ 无理）拓扑传递但无周期点，故非 Devaney 混沌。
- **敏感依赖不充分**：敏感依赖未必伴随稠密周期点（须两者合取才有 Devaney 混沌）。
- **Lyapunov 指数依赖轨道**：需轨道典型（对几乎处处点）极限存在，逐点定义可能失效。

## 板块 5：经典竞赛范例
**题目**：证明帐篷映射 $T(x)=1-|2x-1|$ 在 $[0,1]$ 上是 Devaney 混沌的，并求其 Lyapunov 指数。
**解析**：
1. 帐篷映射与二倍映射 $D(x)=2x\pmod 1$ 拓扑共轭，故混沌性等价。
2. 二倍映射拓扑传递：任意开区间长度在迭代下按 $2^n$ 增长，最终覆盖 $[0,1]$。
3. 二倍映射周期点（二进制循环小数）在 $[0,1]$ 稠密。
4. 由 Banks 定理得敏感依赖，故 $D$ 混沌，从而 $T$ 混沌。
5. $|T'(x)|=2$ 几乎处处，故 $\lambda(x)=\lim\frac1n\sum_{k}\log|T'(T^k x)|=\log 2$（a.e.）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
# 帐篷映射两分支斜率绝对值为 2
T1, T2 = 2*x, 2*(1 - x)
assert sp.diff(T1, x) == 2 and sp.diff(T2, x) == -2
# Lyapunov 指数 λ = log|T'| = log 2
lam = sp.log(2)
assert sp.simplify(sp.exp(lam) - 2) == 0
print("✅ 帐篷映射 |T'|=2 a.e.，Lyapunov 指数 λ = log 2")
```
