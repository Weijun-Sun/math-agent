# 广义线性模型调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`LR_线性回归`
- **二级子域名称**：`广义线性模型`
- **教材对应单元**：`广义线性模型`
- **核心关键词**：GLM, 指数族, 连接函数, Logit回归, Probit回归, Poisson回归, 逻辑斯蒂, 最大似然估计, 偏差分析, 迭代加权最小二乘

## 二、基础通法清单 (Base Methods)
- **指数族分布与 GLM 三要素（随机/系统/连接）**
- **Logistic 回归与 Logit 变换（$\log\frac{\pi}{1-\pi} = X\beta$）**
- **Probit 回归与逆正态连接**
- **Poisson 回归与 Log 连接（对数线性模型）**
- **GLM 参数最大似然估计与 Fisher 得分/迭代加权最小二乘 (IRLS)**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 连接函数不可交换：Logit 是 log-odds（$\log\frac{\pi}{1-\pi}$），Probit 是 $\Phi^{-1}(\pi)$，Poisson 是 $\log\mu$，混用会导致参数含义错误；
- 二分类响应不能用普通线性回归（异方差、预测值越界），必须用 GLM 并给出 $\hat\pi = \sigma(\hat{x}^T\hat\beta)$ 的回变换；
- 解释 Logistic 系数时注意是 **log-odds** 尺度：$\exp(\hat\beta)$ 才是比值比 (odds ratio)，直接说"概率增加 $\hat\beta$"是错的；
- GLM 的拟合准则不是最小二乘而是最大似然，检验用偏差 (Deviance) 差（近似 $\chi^2$）而非普通 $F$ 检验；
- Poisson 回归要求均值等于方差（等离散），过离散时需 Quasi-Poisson 或负二项修正，勿忽略。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`指数族分布与GLM三要素及连接函数.md`](references/指数族分布与GLM三要素及连接函数.md) | 指数族、自然参数、GLM 三要素、规范连接 | 指数族分布、自然参数、GLM 随机/系统/连接成分、规范连接、充分统计量 |
| [`Logistic回归与Logit连接及系数解释.md`](references/Logistic回归与Logit连接及系数解释.md) | Logit 变换、$\hat\pi$ 回变换、比值比、MLE | 二分类响应、Logistic 回归、Logit、odds ratio、$\exp(\hat\beta)$、$\hat\pi = \sigma(x^T\hat\beta)$ |
| [`Poisson回归与对数线性模型及偏差分析.md`](references/Poisson回归与对数线性模型及偏差分析.md) | Log 连接、$\mu=\exp(X\beta)$、偏差差检验 | 计数数据、Poisson 回归、对数线性、偏差 Deviance、过离散、$\log\mu = X\beta$ |


## 三、实战技能卡列表 (References)
- [Logistic回归与Logit连接及系数解释](references/Logistic回归与Logit连接及系数解释.md)
- [Poisson回归与对数线性模型及偏差分析](references/Poisson回归与对数线性模型及偏差分析.md)
- [广义线性模型核心定理与标准化推导](references/广义线性模型核心定理与标准化推导.md)
- [指数族分布与GLM三要素及连接函数](references/指数族分布与GLM三要素及连接函数.md)
