# 一元与多元线性回归调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`LR_线性回归`
- **二级子域名称**：`一元与多元线性回归`
- **教材对应单元**：`最小二乘法与多元回归`
- **核心关键词**：线性回归, 最小二乘法, OLS, 正规方程, Gauss-Markov定理, BLUE, 决定系数, 帽子矩阵, 广义最小二乘GLS, 简单回归闭式解, 平方和分解

## 二、基础通法清单 (Base Methods)
- **普通最小二乘法(OLS)正规方程与矩阵求导**（$\hat{\beta}=(X^TX)^{-1}X^TY$）
- **Gauss-Markov最佳线性无偏估计(BLUE)的 L/D 分解证明**
- **简单线性回归闭式估计（$b_1=S_{xy}/S_{xx}$, $b_0=\bar{y}-b_1\bar{x}$）与正规方程性质**
- **平方和分解 $SST=SSR+SSE$ 与决定系数 $R^2$**
- **广义最小二乘 GLS 白化变换（$\hat{\beta}=(X'\Omega^{-1}X)^{-1}X'\Omega^{-1}Y$）**

## 三、常见解题误区与避坑指南 (Pitfalls)
- $\sum e_i=0$ 依赖模型含截距项，无截距模型下残差和不必为零；
- Gauss-Markov 定理不依赖正态性假设，只在求分布时才引入正态；
- 多重共线性使 $X'X$ 不可逆，正规方程无唯一解，需岭回归或广义逆；
- $b_1$ 分子分母写反：$b_1=S_{xy}/S_{xx}$，不是 $S_{xx}/S_{xy}$；
- $\hat{\sigma}^2$ 自由度应为 $n-p$（观测数减参数数），分组模型勿数错；
- GLS 白化方向易写反：$P'P=\Omega^{-1}$ 且 $Cov(P\varepsilon)=\sigma^2 I$，两者互为表里。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`普通最小二乘法OLS与Gauss-Markov定理.md`](references/普通最小二乘法OLS与Gauss-Markov定理.md) | OLS正规方程、GM-BLUE、帽子矩阵、SST=SSR+SSE | 多元回归模型 $Y=X\beta+\varepsilon$、$\hat{\beta}=(X^TX)^{-1}X^TY$、BLUE、$H=X(X'X)^{-1}X'$ |
| [`简单线性回归闭式估计与决定系数R².md`](references/简单线性回归闭式估计与决定系数R².md) | 简单回归 $b_0/b_1$ 闭式、正规方程性质、$R^2$、ANOVA分解 | 一元回归、$b_1=S_{xy}/S_{xx}$、残差和为零、过均值点、决定系数 $R^2$ |
| [`广义最小二乘GLS与相关误差协方差处理.md`](references/广义最小二乘GLS与相关误差协方差处理.md) | GLS白化、BLUE证明、误差协方差加权 | 误差协方差 $\sigma^2\Omega$、相关误差、$\hat{\beta}_{GLS}=(X'\Omega^{-1}X)^{-1}X'\Omega^{-1}Y$、加权估计 |


## 三、实战技能卡列表 (References)
- [广义最小二乘GLS与相关误差协方差处理](references/广义最小二乘GLS与相关误差协方差处理.md)
- [普通最小二乘法OLS与Gauss-Markov定理](references/普通最小二乘法OLS与Gauss-Markov定理.md)
- [简单线性回归闭式估计与决定系数R²](references/简单线性回归闭式估计与决定系数R².md)
