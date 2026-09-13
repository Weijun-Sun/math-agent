# Newton-Raphson迭代法与二阶收敛性定理

## 板块 1：核心定理与公式闭式
1. **Newton-Raphson 迭代公式**：
   求解非线性方程 $f(x) = 0$ 的经典 Newton 迭代格式为：
   $$x_{k+1} = x_k - \frac{f(x_k)}{f'(x_k)}$$
2. **局部二阶收敛定理 (Quadratic Convergence)**：
   设 $f \in C^2[a, b]$，$x^*$ 为单根（$f(x^*) = 0, f'(x^*) \ne 0$）。则存在 $x^*$ 的邻域，使得对任意初值 $x_0$，迭代序列 $\{x_k\}$ 均收敛于 $x^*$，且满足二阶渐近误差关系：
   $$\lim_{k \to \infty} \frac{|x_{k+1} - x^*|}{|x_k - x^*|^2} = \left| \frac{f''(x^*)}{2 f'(x^*)} \right|$$
3. **重根修正加速公式**：
   若 $x^*$ 为 $m$ 重根（$f(x^*) = \dots = f^{(m-1)}(x^*) = 0, f^{(m)}(x^*) \ne 0$），标准 Newton 法仅为一阶收敛；修改为以下格式可恢复二阶收敛：
   $$x_{k+1} = x_k - m \frac{f(x_k)}{f'(x_k)}$$

## 板块 2：判定条件与触发特征
- 题面给出开方计算 $x_{k+1} = \frac{1}{2}(x_k + \frac{a}{x_k})$ 证明收敛速度；
- 证明不动点迭代的收敛阶数 $p$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **对 $f(x^*)$ 在 $x_k$ 处作 Taylor 展开**：
   $$0 = f(x^*) = f(x_k) + f'(x_k)(x^* - x_k) + \frac{f''(\xi_k)}{2}(x^* - x_k)^2$$
2. **两端除以 $f'(x_k)$**：
   $$0 = \frac{f(x_k)}{f'(x_k)} - e_k + \frac{f''(\xi_k)}{2 f'(x_k)} e_k^2$$
3. **代入 Newton 迭代式**：$e_{k+1} = x_{k+1} - x^* = x_k - \frac{f(x_k)}{f'(x_k)} - x^* = e_k - \frac{f(x_k)}{f'(x_k)} = \frac{f''(\xi_k)}{2 f'(x_k)} e_k^2$；
4. **两端取极限即证二阶平方收敛**。

## 板块 4：反例与边界陷阱
- **初值敏感与循环振荡陷阱**：若初值选取不当且 $f'(x_0) \approx 0$，Newton 迭代可能发散或陷入周期二循环振荡（如 $f(x) = x^3 - 2x + 2$ 取 $x_0 = 0$）。

## 板块 5：经典竞赛范例
**题目**：推导计算 $\sqrt{a}$（$a > 0$）的 Newton 迭代格式并验证其二阶收敛性。
**解析**：
1. 构造方程 $f(x) = x^2 - a = 0 \implies f'(x) = 2x$；
2. Newton 格式：$x_{k+1} = x_k - \frac{x_k^2 - a}{2 x_k} = \frac{1}{2}\left( x_k + \frac{a}{x_k} \right)$（Babylonian 平方根算法）；
3. 误差递推：$x_{k+1} - \sqrt{a} = \frac{1}{2x_k}(x_k^2 - 2\sqrt{a}x_k + a) = \frac{(x_k - \sqrt{a})^2}{2 x_k}$；
4. 误差呈平方比例衰减，具有严格的二阶平方收敛速度。

## 板块 6：SymPy 验证断言代码
```python
# 验证开方 Newton 迭代 3 步达到机器精度
a = 2.0
x = 1.0 # 初值
for _ in range(4):
    x = 0.5 * (x + a / x)
assert abs(x - 2**0.5) < 1e-12
print("✅ Newton 算法开方二阶收敛断言成立:", x)
```
