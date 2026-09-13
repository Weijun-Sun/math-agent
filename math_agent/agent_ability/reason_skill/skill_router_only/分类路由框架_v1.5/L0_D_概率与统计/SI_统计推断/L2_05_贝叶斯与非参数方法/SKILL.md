# 贝叶斯与非参数方法调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`SI_统计推断`
- **二级子域名称**：`贝叶斯与非参数方法`
- **教材对应单元**：`贝叶斯与非参数方法初步`
- **核心关键词**：后验分布, 先验分布, 共轭先验, Bayes估计, 后验均值, 后验中位数, 平方损失, Bernstein-von Mises, 经验分布函数, Bootstrap, Glivenko-Cantelli, 符号检验, 秩检验

## 二、基础通法清单 (Base Methods)
- **贝叶斯公式求后验**（π(θ|x) ∝ L(x|θ)·π(θ)）
- **共轭先验族**（Beta-Binomial、Gamma-Poisson、Normal-Normal）
- **Bayes 估计与损失函数**（平方损失→后验均值、绝对损失→后验中位数）
- **Bernstein-von Mises 后验渐近正态**（π(θ|x) ≈ N(θ̂, (nI(θ))⁻¹)）
- **经验分布函数与 Glivenko-Cantelli 定理**（sup|F̂ₙ-F|→0 a.s.）
- **Bootstrap 重抽样与符号/秩非参数检验**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 共轭先验核匹配错误：合并指数/幂次后必须核对参数更新规则（α→α+x），先验与似然不同族时不可直接断言共轭；
- 后验均值存在性：如 U(0,θ) 配无信息先验得 Pareto 后验，n ≤ 2 时后验均值发散，须检查可积性；
- 用 MLE 思路代替 Bayes 估计：Bayes 估计是后验均值/中位数，不是最大化后验的众数（MAP 仅众数）；
- 把 p 值类思想套进非参数检验：符号检验/秩检验统计量的分布是**离散**的，临界值用组合计数而非正态近似（除非大样本）；
- Bootstrap 有效性论证漏写"条件地、在概率意义下"限定词；
- Bernstein-von Mises 缺正则条件陈述（先验连续正、似然平滑可微、信息正定）。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`贝叶斯后验分布与共轭先验.md`](references/贝叶斯后验分布与共轭先验.md) | 后验 ∝ 先验×似然、共轭先验族、核识别 | 后验分布、先验、共轭先验、π(θ|x)∝、Beta-Binomial、Gamma-Poisson |
| [`Bayes估计与后验渐近正态.md`](references/Bayes估计与后验渐近正态.md) | 损失函数下的 Bayes 估计、后验均值/中位数、BvM 定理 | Bayes估计、后验均值、平方损失、绝对损失、Bernstein-von Mises、后验渐近正态 |
| [`非参数方法与经验分布Bootstrap.md`](references/非参数方法与经验分布Bootstrap.md) | 经验分布函数、Glivenko-Cantelli、Bootstrap 重抽样、符号/秩检验 | 经验分布、Bootstrap、Glivenko-Cantelli、符号检验、Wilcoxon秩检验、非参数 |


## 三、实战技能卡列表 (References)
- [Bayes估计与后验渐近正态](references/Bayes估计与后验渐近正态.md)
- [贝叶斯与非参数方法核心定理与标准化推导](references/贝叶斯与非参数方法核心定理与标准化推导.md)
- [贝叶斯后验分布与共轭先验](references/贝叶斯后验分布与共轭先验.md)
- [非参数方法与经验分布Bootstrap](references/非参数方法与经验分布Bootstrap.md)
