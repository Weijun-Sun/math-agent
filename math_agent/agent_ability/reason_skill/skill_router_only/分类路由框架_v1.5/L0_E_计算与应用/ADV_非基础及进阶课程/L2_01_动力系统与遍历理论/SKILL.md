# 动力系统与遍历理论调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`ADV_非基础及进阶课程`
- **二级子域名称**：`动力系统与遍历理论`
- **教材对应单元**：`保测动力系统与遍历理论`
- **核心关键词**：动力系统, 遍历理论, Poincare回归, Birkhoff遍历定理, 保测变换, 不变测度, 拓扑共轭, 混沌

## 二、基础通法清单 (Base Methods)
- **Poincare回归定理**
- **Birkhoff各态历经/个体遍历定理**
- **von Neumann平均遍历定理**
- **不变测度与遍历性判据**
- **拓扑共轭与混沌Lyapunov指数**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 严密检查微积分、几何曲率与统计假设的前提边界；
- 谨防无限维与非紧致空间下经典极限定理的失效情况；
- 矩阵代数与特征值计算务必注意左右乘与正交化顺序。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Poincare回归定理与Birkhoff遍历定理.md`](references/Poincare回归定理与Birkhoff遍历定理.md) | Poincare回归定理与Birkhoff遍历定理 | Poincare 递归/回归定理 有限保测系统必定无限次返回、Birkhoff 个体遍历定理 时间平均等于空间平均 lim (1/n) sum f(T^k x) = int f d mu |
| [`拓扑动力系统与混沌Lyapunov指数.md`](references/拓扑动力系统与混沌Lyapunov指数.md) | 拓扑传递、Devaney 混沌、Lyapunov 指数 | 拓扑传递 周期点稠密 敏感依赖 Devaney 混沌、帐篷映射 logistic 移位映射、Lyapunov 指数 λ = lim (1/n) Σ log\|f'(f^k x)\| |
| [`不变测度与Koopman算子.md`](references/不变测度与Koopman算子.md) | 不变测度、Perron–Frobenius 算子、Koopman 算子谱 | 不变测度 保测变换 Krylov-Bogolyubov、Koopman 算子 U_T f = f∘T 特征函数、Perron-Frobenius 转移算子 不变密度 Gauss 变换 |


## 三、实战技能卡列表 (References)
- [Poincare回归定理与Birkhoff遍历定理](references/Poincare回归定理与Birkhoff遍历定理.md)
- [不变测度与Koopman算子](references/不变测度与Koopman算子.md)
- [拓扑动力系统与混沌Lyapunov指数](references/拓扑动力系统与混沌Lyapunov指数.md)
