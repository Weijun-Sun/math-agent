# 凸函数Jensen不等式与次微分

## 板块 1：核心定理与公式闭式
1. **Jensen 不等式（离散型）**：若 $f: I \to \mathbb{R}$ 为下凸函数（即 $f'' \ge 0$），$\lambda_i \ge 0, \sum_{i=1}^n \lambda_i = 1$，则
$$f\left(\sum_{i=1}^n \lambda_i x_i\right) \le \sum_{i=1}^n \lambda_i f(x_i)$$
2. **切线放缩不等式（一阶特征）**：下凸函数图象恒在任意切线上方：
$$f(x) \ge f(x_0) + f'(x_0)(x - x_0) \quad (\forall x, x_0 \in I)$$

## 板块 2：判定条件与触发特征
- 对称多元和式求极值或证明不等式；
- 目标函数可通过换元变形为单凸/凹函数形式。

## 板块 3：标准推导/证明骨架 (CoT)
1. **提取凸核函数**：确定一元函数 $f(t)$ 并计算二阶导 $f''(t)$；
2. **验证凸性**：证明在自变量定义域内 $f''(t) \ge 0$ 恒成立；
3. **选定权重与变量**：令 $\lambda_i = \frac{1}{n}$；
4. **应用 Jensen 不等式**：得出 $\sum f(x_i) \ge n f(\frac{\sum x_i}{n})$；
5. **等号条件确认**：当且仅当 $x_1 = x_2 = \dots = x_n$ 时等号成立。

## 板块 4：反例与边界陷阱
- **陷阱**：$f'' \ge 0$ 只是 $C^2$ 函数凸的判定——非光滑凸函数（如 $|x|$）仍满足 Jensen，须用定义/次微分处理；
- **陷阱**：Jensen 的方向：$f$ 下凸时是 $f(\text{加权平均}) \le \text{加权平均} f$，上凸（$f'' \le 0$）时不等式反向；
- **陷阱**：权重 $\lambda_i$ 必须非负且和为 1——允许负权重时不等式可被破坏。

## 板块 5：经典竞赛范例
**题目**：设 $x_1, \dots, x_n > 0$，证明 $\frac{x_1 + \cdots + x_n}{n} \ge \sqrt[n]{x_1 \cdots x_n}$（AM-GM 不等式）。
**解析**：
1. 取 $f(t) = -\ln t$（$t > 0$），$f''(t) = \frac{1}{t^2} > 0$，下凸；
2. Jensen：$f\left(\frac{1}{n}\sum x_i\right) \le \frac{1}{n}\sum f(x_i)$，即 $-\ln\left(\frac{\sum x_i}{n}\right) \le -\frac{1}{n}\sum \ln x_i$；
3. 两边乘 $-1$ 并取指数：$\frac{\sum x_i}{n} \ge \exp\left(\frac{1}{n}\sum \ln x_i\right) = \sqrt[n]{x_1 \cdots x_n}$；
4. 等号当且仅当 $x_1 = \cdots = x_n$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x1, x2 = sp.symbols('x1 x2', positive=True)
# AM-GM 两变量: (x1+x2)/2 ≥ sqrt(x1 x2)
lhs = (x1 + x2) / 2
rhs = sp.sqrt(x1 * x2)
diff = sp.simplify(lhs - rhs)
# diff = (x1 + x2 - 2√(x1x2))/2 = (√x1 - √x2)²/2 ≥ 0
assert sp.simplify(diff - (sp.sqrt(x1) - sp.sqrt(x2))**2 / 2) == 0
assert sp.simplify(sp.sqrt(x1) - sp.sqrt(x2))**2 / 2 >= 0
# 数值抽查
assert (1 + 9) / 2 >= sp.sqrt(9)
print("✅ Jensen/AM-GM 验证: (x1+x2)/2 - √(x1x2) = (√x1-√x2)²/2 ≥ 0")
```

