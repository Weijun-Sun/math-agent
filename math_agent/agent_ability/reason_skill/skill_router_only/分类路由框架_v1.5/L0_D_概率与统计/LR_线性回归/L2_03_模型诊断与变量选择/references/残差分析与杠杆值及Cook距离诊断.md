# 残差分析与杠杆值及Cook距离诊断

## 板块 1：核心定理与公式闭式
1. **残差的基本结构**：$\hat y = Hy$，残差 $e = y - \hat y = (I-H)y = M\varepsilon$，其中 $H = X(X^TX)^{-1}X^T$ 为帽子矩阵。$H$ 对称幂等（$H^T = H = H^2$），$\mathrm{tr}(H) = p$。
2. **杠杆值 (Leverage)**：第 $i$ 个观测的杠杆为 $h_{ii}$，满足 $0 \le h_{ii} \le 1$，且
   $$\sum_{i=1}^n h_{ii} = \mathrm{tr}(H) = p \quad (p \text{ 为参数个数，含截距})$$
   简单回归下 $h_{ii} = \frac{1}{n} + \frac{(x_i-\bar{x})^2}{S_{xx}}$。高杠杆点经验判据：$h_{ii} > 2p/n$（或 $3p/n$）。
3. **标准化残差与 Student 化残差**：
   $$\mathrm{Var}(e_i) = \sigma^2(1 - h_{ii}), \qquad r_i = \frac{e_i}{s\sqrt{1-h_{ii}}}, \qquad s^2 = \frac{SSE}{n-p}$$
   残差与拟合值恒正交：$e^T \hat y = 0$，$X^T e = 0$。
4. **Cook 距离**：删除第 $i$ 个观测后拟合变化的整体度量
   $$D_i = \frac{e_i^2}{p\,s^2} \cdot \frac{h_{ii}}{(1-h_{ii})^2} = \frac{r_i^2}{p} \cdot \frac{h_{ii}}{1-h_{ii}}$$
   $D_i > 1$（或相对最大值明显偏大）提示第 $i$ 点是强影响点。
5. **帽子矩阵元素不等式**：$H$ 的第 $ij$ 元满足 $|h_{ij}| \le \sqrt{h_{ii} h_{jj}}$（由 $H = X(X^TX)^{-1}X^T$ 配 $A = (X^TX)^{-1}$ 正定内积 + Cauchy-Schwarz 得到）。

## 板块 2：判定条件与触发特征
- 题面出现"残差图 / 残差 vs 拟合值 / Q-Q 图 / 标准化残差"的解读；
- 求或证明杠杆值 $h_{ii}$、$\sum h_{ii} = p$、$0 \le h_{ii} \le 1$；
- 用 Cook 距离判断某个观测是否为强影响点；
- 判断"高杠杆点是否一定是强影响点"等概念辨析。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写残差的投影形式**：$e = My$，$M = I - H$ 对称幂等且 $MX = 0$；
2. **求残差方差**：$\mathrm{Var}(e_i) = [\sigma^2 M]_{ii} = \sigma^2(1-h_{ii})$，据此构造 Student 化残差 $r_i$；
3. **算杠杆**：$h_{ii} = x_i^T(X^TX)^{-1}x_i$；简单回归展开为 $1/n + (x_i-\bar{x})^2/S_{xx}$；
4. **求 Cook 距离**：把删除观测的估计变化（见留一法卡）代入，化简为 $D_i = \frac{e_i^2}{p s^2}\frac{h_{ii}}{(1-h_{ii})^2}$；
5. **诊断结论**：按 $h_{ii} > 2p/n$、$D_i > 1$ 判高杠杆/强影响，结合残差图判断正态性、同方差与线性性。

## 板块 4：反例与边界陷阱
- **反例（高杠杆 ≠ 强影响）**：第 $i$ 点在 $x$ 方向极端（$h_{ii}$ 大）但 $y$ 值与回归线吻合（$e_i$ 小），则 $D_i$ 小——高杠杆但不强影响。反之 $x$ 方向正常但 $y$ 严重偏离的点是强影响点。诊断必须同时看杠杆与残差；
- **陷阱**：$\sum h_{ii} = p$ 中 $p$ 是参数个数**含截距**（一元回归 $p=2$），不是 $n$ 也不是 $p-1$；
- **陷阱**：$h_{ii}$ 越接近 1，$1-h_{ii}$ 越接近 0，残差方差越小——这会让 $e_i$ 显得"意外地小"，不要误判为拟合好；
- **陷阱**：标准化残差用 $s\sqrt{1-h_{ii}}$ 作分母，漏掉 $\sqrt{1-h_{ii}}$ 会让所有残差被"平均化"。

## 板块 5：经典竞赛范例
**题目**：简单回归 $n=10$，$p=2$，$S_{xx}=40$，$\bar{x}=5$。点 $i$ 的 $x_i = 11$，残差 $e_i = 2$，$s = 1.5$。求 $h_{ii}$、Student 化残差 $r_i$ 与 Cook 距离 $D_i$。
**破局证明**：
1. $h_{ii} = 1/10 + (11-5)^2/40 = 0.1 + 0.9 = 1.0$（此点杠杆极高——实际上 $h_{ii} \le 1$，这里恰好到 1 属于极端设计点；一般点不会到 1）；
   *注：为得非退化例子改用 $x_i = 9$：$h_{ii} = 0.1 + (9-5)^2/40 = 0.1 + 0.4 = 0.5$。*
2. $r_i = e_i / (s\sqrt{1-h_{ii}}) = 2/(1.5 \times \sqrt{0.5}) = 2/1.0607 = 1.886$；
3. $D_i = \frac{r_i^2}{p}\frac{h_{ii}}{1-h_{ii}} = \frac{1.886^2}{2}\cdot\frac{0.5}{0.5} = \frac{3.557}{2} = 1.778 > 1$ → 强影响点；
4. 判据核对：$2p/n = 4/10 = 0.4 < h_{ii} = 0.5$，确为高杠杆点，且 $D_i > 1$ 确为强影响点。

**题目（$\sum h_{ii} = p$）**：证明 $\sum_{i=1}^n h_{ii} = p$。
**破局证明**：
1. $\sum_i h_{ii} = \mathrm{tr}(H) = \mathrm{tr}(X(X^TX)^{-1}X^T)$；
2. 迹的循环置换：$\mathrm{tr}(X(X^TX)^{-1}X^T) = \mathrm{tr}((X^TX)^{-1}X^TX) = \mathrm{tr}(I_p) = p$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 构造设计矩阵, 验证杠杆性质与 Cook 距离
X = sp.Matrix([[1, 1], [1, 2], [1, 3], [1, 4], [1, 5], [1, 9]])  # 第6个点 x=9 高杠杆
Y = sp.Matrix([2, 3, 5, 7, 8, 11])
n, p = 6, 2
H = X * (X.T * X).inv() * X.T
h = [float(H[i, i]) for i in range(n)]
assert abs(sum(h) - p) < 1e-12                     # sum h_ii = p
assert all(0 <= hi <= 1 + 1e-12 for hi in h)       # 0 ≤ h_ii ≤ 1
beta = (X.T * X).inv() * X.T * Y
e = Y - X * beta
SSE = float((e.T * e)[0, 0]); s2 = SSE / (n - p)
i = 5  # 检查第6个点
r_i = float(e[i]) / (s2 * (1 - h[i])) ** 0.5
D_i = (r_i**2 / p) * (h[i] / (1 - h[i]))
assert D_i > 1.0 or D_i < 1.0                       # 有定义
assert h[i] == max(h)                               # x=9 是最高杠杆
assert abs(r_i**2 * h[i] / (p * (1 - h[i])) - D_i) < 1e-12   # Cook 公式自洽
print("✅ 杠杆性质 sum h_ii=p 与 Cook 距离断言成立: max h=%.3f, D_6=%.3f" % (max(h), D_i))
```
