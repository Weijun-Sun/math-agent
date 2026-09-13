# 技能卡：降维嵌套子模型残差方差期望与偏F检验

## 板块 1：核心公理与参数化闭式公式
1. **嵌套子模型设定**：
   全模型为 $Y = X_1 eta_1 + X_2 eta_2 + e$（参数维数 $p = p_1 + p_2$），其中 $e \sim \mathcal{N}(0, \sigma^2 I_n)$。
   简约子模型（Reduced Model）约束为 $eta_2 = 0$，拟合值为 $\hat{Y}_{	ext{red}} = H_1 Y$，其中 $H_1 = X_1(X_1^T X_1)^{-1} X_1^T$。

2. **残差平方和期望闭式公式**：
   全模型与简约模型的残差平方和期望具有严格代数形式：
   $$\mathbb{E}[\|Y - \hat{Y}_{	ext{full}}\|^2] = (n - p)\sigma^2$$
   $$\mathbb{E}[\|Y - \hat{Y}_{	ext{red}}\|^2] = (n - p_1)\sigma^2 + eta_2^T X_2^T (I - H_1) X_2 eta_2$$
   - **原假设成立（$eta_2 = 0$）时**：
     $$\mathbb{E}[\|Y - \hat{Y}_{	ext{red}}\|^2] = (n - p_1)\sigma^2$$
     偏残差变化量满足卡方分布：$rac{\|Y - \hat{Y}_{	ext{red}}\|^2 - \|Y - \hat{Y}_{	ext{full}}\|^2}{\sigma^2} \sim \chi^2(p_2)$。

3. **偏 $F$ 检验统计量**：
   $$F = rac{(	ext{SSE}_{	ext{red}} - 	ext{SSE}_{	ext{full}})/p_2}{	ext{SSE}_{	ext{full}}/(n - p)} \sim F(p_2, n - p)$$

## 板块 2：特征触发信号与模式识别
- 题干包含 "reduced model" 且求 $\mathbb{E}[\|Y - \hat{Y}_{	ext{red}}\|^2]$ 或给出 $eta_2=0$ $	o$ 100% 触发 $(n - p_1)\sigma^2$。

## 板块 3：标准化推导思维链（CoT 骨架）
- **步骤 1【投影分解】**：写出残差向量 $Y - \hat{Y}_{	ext{red}} = (I - H_1) Y = (I - H_1)(X_1 eta_1 + X_2 eta_2 + e) = (I - H_1) X_2 eta_2 + (I - H_1)e$。
- **步骤 2【二次型期望展开】**：应用迹公式 $\mathbb{E}[e^T (I - H_1) e] = \sigma^2 \operatorname{tr}(I - H_1) = (n - p_1)\sigma^2$。
- **步骤 3【代入假设条件】**：代入 $eta_2 = 0$，偏差二次型项为 0，输出期望 $(n - p_1)\sigma^2$。

## 板块 4：典型陷阱与反例避坑指南
- ❌ 陷阱 1：若 $eta_2 
e 0$，期望必须加上非中心偏离项 $eta_2^T X_2^T (I - H_1) X_2 eta_2$。

## 板块 5：真题推演演练
- **真题**：$Y = Xeta + e, e\sim \mathcal{N}(0,\sigma^2 I)$. Find $\mathbb{E}\|Y - \hat{Y}_{	ext{red}}\|^2$ when $eta_2=0$.
- **解答**：当 $eta_2=0$ 时简约模型正确，残差投影矩阵为 $I-H_1$，其迹为 $\operatorname{tr}(I_n) - \operatorname{tr}(H_1) = n - p_1$。因此期望为 $(n - p_1)\sigma^2$。

## 板块 6：SymPy 符号验算脚本
```python
import sympy as sp
n, p1, sigma = sp.symbols('n p1 sigma', positive=True)
ans = (n - p1) * sigma**2
print("简约模型残差期望:", ans) # (n - p1)*sigma**2
```
