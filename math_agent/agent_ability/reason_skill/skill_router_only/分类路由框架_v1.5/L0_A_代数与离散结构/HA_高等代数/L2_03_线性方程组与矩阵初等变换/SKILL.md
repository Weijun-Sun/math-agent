# 线性方程组与矩阵初等变换调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`HA_高等代数`
- **二级子域名称**：`线性方程组与矩阵初等变换`
- **教材对应单元**：`线性方程组`
- **核心关键词**：线性方程组, 基础解系, 通解, 初等变换, 矩阵的秩, Sylvester, Frobenius, 自由未知量

## 二、基础通法清单 (Base Methods)
- **Gauss-Jordan消元法**
- **基础解系构造**
- **Sylvester秩不等式**
- **Frobenius秩不等式**
- **相抵标准形分解**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 线性方程组初等行变换与初等列变换的混淆问题；
- Sylvester 秩不等式减去的中间矩阵维数不要混淆；
- 涉及非齐次特解时切勿漏加基础解系的任意线性组合。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Gauss-Jordan消元与增广矩阵初等行变换.md`](references/Gauss-Jordan消元与增广矩阵初等行变换.md) | Gauss-Jordan消元与增广矩阵初等行变换 | 解线性方程组 Ax = b、增广矩阵 (A|b) 初等行变换化为行最简形 |
| [`齐次与非齐次线性方程组基础解系与通解结构.md`](references/齐次与非齐次线性方程组基础解系与通解结构.md) | 齐次与非齐次线性方程组基础解系与通解结构 | 求 Ax = 0 的基础解系与解空间维数 n - rank(A)、非齐次通解 x = x_0 + c_1 eta_1 + ... + c_k eta_k |
| [`Sylvester与Frobenius矩阵秩不等式证明骨架.md`](references/Sylvester与Frobenius矩阵秩不等式证明骨架.md) | Sylvester与Frobenius矩阵秩不等式证明骨架 | 证明 Sylvester 秩不等式 rank(AB) >= rank(A) + rank(B) - n、Frobenius 秩不等式 rank(ABC) >= rank(AB) + rank(BC) - rank(B) |
| [`相抵标准形与初等变换分解定理.md`](references/相抵标准形与初等变换分解定理.md) | 相抵标准形与初等变换分解定理 | 矩阵相抵/等价变换 PAQ = [[I_r, 0], [0, 0]]、矩阵分解为初等矩阵之积 A = P_1 P_2 ... P_k |
