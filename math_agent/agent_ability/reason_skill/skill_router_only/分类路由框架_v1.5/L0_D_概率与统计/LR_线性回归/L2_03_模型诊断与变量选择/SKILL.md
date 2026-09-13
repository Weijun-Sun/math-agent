# 模型诊断与变量选择调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`LR_线性回归`
- **二级子域名称**：`模型诊断与变量选择`
- **教材对应单元**：`模型诊断与变量选择`
- **核心关键词**：残差分析, 杠杆值, Cook距离, 帽子矩阵, 偏F检验, Mallows Cp, 惩罚回归, 岭回归, Lasso, 多重共线性

## 二、基础通法清单 (Base Methods)
- **残差分析与正态性/同方差诊断**（残差图、Q-Q 图、标准化残差）
- **杠杆值 $h_{ii}$ 与 Cook 距离 $D_i$（影响点诊断）**
- **留一法与秩一更新（Sherman-Morrison，$b-b_{(i)} = (X^TX)^{-1}x_i e_i/(1-h_{ii})$）**
- **偏 F 检验与嵌套模型比较（$F=[(SSE_R-SSE_F)/q]/[SSE_F/df_F]$）与 Mallows $C_p$**
- **惩罚回归：岭回归闭式解与 Lasso 次梯度 KKT**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 杠杆值 $h_{ii}$ 一定满足 $0 \le h_{ii} \le 1$，且 $\sum_i h_{ii} = p$，不要误写成 $p+1$（$p$ 为参数个数含截距）；
- Sherman-Morrison 公式是 $(A - x_ix_i^T)^{-1} = A^{-1} + A^{-1}x_ix_i^TA^{-1}/(1-h_{ii})$，分母漏 $1-h_{ii}$ 或符号写反是高频错误；
- 偏 F 检验必须确认嵌套关系（reduced ⊂ full），分子自由度 $q = p_{full} - p_{reduced}$，分母自由度 $df_F = n - p_{full}$；
- Mallows $C_p$ 的 $\hat\sigma^2$ 必须用全模型估计，全模型 $C_p = p$；简化模型正确时 $E[C_R] = p_1$；
- 岭回归是有偏估计：$E[\hat\beta_\lambda] = (X^TX+\lambda I)^{-1}X^TX\beta \neq \beta$（λ>0 时），Lasso 零分量条件写 $|X_j^T(y-X\hat\beta)| \le \lambda$ 而非等号；
- 多重共线性下"整体显著、单 t 不显著"不可直接删整组变量，须先做偏 F 联合检验。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`残差分析与杠杆值及Cook距离诊断.md`](references/残差分析与杠杆值及Cook距离诊断.md) | 残差图、$h_{ii}$、Cook距离、影响点 | 残差分析、标准化残差、杠杆值 $h_{ii}$、Cook 距离 $D_i$、高杠杆/强影响点 |
| [`留一法影响诊断与秩一更新Sherman-Morrison.md`](references/留一法影响诊断与秩一更新Sherman-Morrison.md) | 留一估计、DFBETA、秩一更新 | 删除第 i 个观测、leave-one-out、$b-b_{(i)}$、Sherman-Morrison/Woodbury、DFBETA、删除残差方差 |
| [`偏F检验与MallowsCp及惩罚回归变量选择.md`](references/偏F检验与MallowsCp及惩罚回归变量选择.md) | 偏F、$C_p$、Ridge闭式、Lasso KKT | 删除一组变量、嵌套模型比较、Mallows $C_p$、岭回归、Lasso 次梯度、变量选择 |


## 三、实战技能卡列表 (References)
- [偏F检验与MallowsCp及惩罚回归变量选择](references/偏F检验与MallowsCp及惩罚回归变量选择.md)
- [模型诊断与变量选择核心定理与标准化推导](references/模型诊断与变量选择核心定理与标准化推导.md)
- [残差分析与杠杆值及Cook距离诊断](references/残差分析与杠杆值及Cook距离诊断.md)
- [留一法影响诊断与秩一更新Sherman-Morrison](references/留一法影响诊断与秩一更新Sherman-Morrison.md)
