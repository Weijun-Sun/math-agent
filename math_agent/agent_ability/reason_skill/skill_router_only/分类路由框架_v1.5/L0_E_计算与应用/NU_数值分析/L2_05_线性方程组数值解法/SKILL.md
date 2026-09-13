# 线性方程组数值解法调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`NU_数值分析`
- **二级子域名称**：`线性方程组数值解法`
- **教材对应单元**：`线性方程组的数值解法`
- **核心关键词**：数值分析, 线性方程组, Gauss消元, 列主元, LU分解, Cholesky, 追赶法, Jacobi, Gauss-Seidel, 迭代收敛, 谱半径

## 二、基础通法清单 (Base Methods)
- **Gauss 消元与列主元选主元**
- **LU 分解（Doolittle）与前代回代**
- **Cholesky 分解（对称正定）与追赶法（三对角）**
- **Jacobi 迭代与收敛性分析**
- **Gauss-Seidel 迭代与谱半径判定**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 不选主元的 Gauss 消元在主元为零或过小时失效/数值不稳定；
- Cholesky 分解只适用于对称正定矩阵，一般对称不定矩阵需 $LDL^T$；
- 迭代收敛性判定应看谱半径 $\rho(B)<1$（充要），$\|B\|<1$ 只是充分条件；
- 追赶法要求对角占优或正定，否则分解可能不稳定。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Gauss消元与LU分解.md`](references/Gauss消元与LU分解.md) | Gauss 消元、列主元、LU 分解、前代回代 | 消元乘数 l_{ik}、LU 分解 A=LU、列主元 PA=LU、顺序主子式 |
| [`Cholesky分解与追赶法.md`](references/Cholesky分解与追赶法.md) | Cholesky 分解、LDL^T、追赶法解三对角 | Cholesky A=LL^T、对称正定、追赶法 Thomas、三对角 |
| [`Jacobi与Gauss-Seidel迭代收敛性.md`](references/Jacobi与Gauss-Seidel迭代收敛性.md) | Jacobi 迭代、Gauss-Seidel 迭代、谱半径收敛判定 | Jacobi 迭代矩阵 D^{-1}(L+U)、Gauss-Seidel、谱半径 ρ(B)<1、对角占优 |


## 三、实战技能卡列表 (References)
- [Cholesky分解与追赶法](references/Cholesky分解与追赶法.md)
- [Gauss消元与LU分解](references/Gauss消元与LU分解.md)
- [Jacobi与Gauss-Seidel迭代收敛性](references/Jacobi与Gauss-Seidel迭代收敛性.md)
- [线性方程组数值解法核心定理与标准化推导](references/线性方程组数值解法核心定理与标准化推导.md)
