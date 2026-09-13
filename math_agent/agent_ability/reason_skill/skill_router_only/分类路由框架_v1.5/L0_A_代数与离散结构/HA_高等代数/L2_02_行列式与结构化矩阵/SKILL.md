# 行列式与结构化矩阵调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`HA_高等代数`
- **二级子域名称**：`行列式与结构化矩阵`
- **教材对应单元**：`行列式`
- **核心关键词**：行列式, 分块矩阵, Schur补, Vandermonde, 伴随矩阵, Cauchy-Binet, 循环矩阵, 三对角矩阵

## 二、基础通法清单 (Base Methods)
- **分块矩阵初等变换**
- **Schur补降维公式**
- **Vandermonde构造法**
- **Laplace定理展开**
- **Cauchy-Binet二项展开**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 严密检查分块矩阵可逆性前提，不可在不可逆分块上盲目求逆；
- 注意区分行列式标量恒等式与矩阵乘法非对易性；
- 展开高阶行列式时保持下标排序一致，避免正负号系统性失误。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`分块矩阵初等变换与Schur补降维公式.md`](references/分块矩阵初等变换与Schur补降维公式.md) | 分块矩阵初等变换与Schur补降维公式 | 计算 2x2 分块矩阵行列式 det([[A,B],[C,D]])、矩阵可逆条件下 Schur 补公式 det(M) = det(A)*det(D - C A^{-1} B) |
| [`Vandermonde与Cauchy行列式构造与特征多项式.md`](references/Vandermonde与Cauchy行列式构造与特征多项式.md) | Vandermonde与Cauchy行列式构造与特征多项式 | 计算各行各列呈等比幂次分布的行列式、Vandermonde 行列式 prod_{1<=j<i<=n} (x_i - x_j) |
| [`Laplace展开定理与伴随矩阵代数恒等式.md`](references/Laplace展开定理与伴随矩阵代数恒等式.md) | Laplace展开定理与伴随矩阵代数恒等式 | Laplace 按 k 行展开定理、伴随矩阵核心公式 A A^* = A^* A = det(A) I |
| [`Cauchy-Binet二项展开公式与子式乘积.md`](references/Cauchy-Binet二项展开公式与子式乘积.md) | Cauchy-Binet二项展开公式与子式乘积 | 计算矩形矩阵乘积行列式 det(AB) 其中 A 是 m*n 且 B 是 n*m、Cauchy-Binet 展开公式 det(AB) = sum_{alpha} det(A_alpha)*det(B_alpha) |
