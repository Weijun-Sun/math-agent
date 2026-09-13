# Taylor展开与高阶无穷小渐近消去

## 板块 1：核心定理与公式闭式
常用一维 Maclaurin 展开式（$x \to 0$）：
1. $\sin x = x - \frac{x^3}{6} + \frac{x^5}{120} + O(x^7)$
2. $\cos x = 1 - \frac{x^2}{2} + \frac{x^4}{24} + O(x^6)$
3. $\ln(1+x) = x - \frac{x^2}{2} + \frac{x^3}{3} - \frac{x^4}{4} + O(x^5)$
4. $e^x = 1 + x + \frac{x^2}{2} + \frac{x^3}{6} + O(x^4)$
5. $(1+x)^\alpha = 1 + \alpha x + \frac{\alpha(\alpha-1)}{2} x^2 + \frac{\alpha(\alpha-1)(\alpha-2)}{6} x^3 + O(x^4)$

## 板块 2：判定条件与触发特征
- 分子分母相减出现“首项抵消”（如 $x - \sin x$、$e^x - 1 - x$）；
- 涉及复合函数，L'Hopital 法则求导后愈发繁琐。

## 板块 3：标准推导/证明骨架 (CoT)
1. **定阶**：观察分母的最低非零次幂 $x^k$，确定展开阶数必须达到 $O(x^k)$；
2. **分层展开**：自内向外展开复合项，保留至 $x^k$ 项，截断更高阶为 $O(x^{k+1})$；
3. **合并同类项**：相减消去低阶共模项，显式提取主部系数；
4. **取极限定值**：$\lim_{x \to 0} \frac{C x^k + O(x^{k+1})}{D x^k + O(x^{k+1})} = \frac{C}{D}$。

## 板块 4：反例与边界陷阱
- **陷阱**：在加减法中只展开到某一函数的第 1 项而对另一函数展开到第 2 项，破坏等阶一致性导致漏项。

## 板块 5：经典竞赛范例
**题目**：求极限 $\lim_{x \to 0} \frac{\cos(\sin x) - \cos x}{x^4}$。
**破局证明**：
1. $\cos u = 1 - \frac{u^2}{2} + \frac{u^4}{24} + O(u^6)$；
2. 代入 $u = \sin x = x - \frac{x^3}{6} + O(x^5)$：
   - $u^2 = x^2 - \frac{x^4}{3} + O(x^6)$；
   - $u^4 = x^4 + O(x^6)$；
   - 故 $\cos(\sin x) = 1 - \frac{x^2}{2} + \frac{5}{24} x^4 + O(x^6)$；
3. 另有 $\cos x = 1 - \frac{x^2}{2} + \frac{1}{24} x^4 + O(x^6)$；
4. 分子相减：$\cos(\sin x) - \cos x = \frac{4}{24} x^4 = \frac{1}{6} x^4 + O(x^6)$；
5. 原极限为 $\frac{1}{6}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
expr = (sp.cos(sp.sin(x)) - sp.cos(x)) / x**4
print("极限值:", sp.limit(expr, x, 0)) # 输出 1/6
```
