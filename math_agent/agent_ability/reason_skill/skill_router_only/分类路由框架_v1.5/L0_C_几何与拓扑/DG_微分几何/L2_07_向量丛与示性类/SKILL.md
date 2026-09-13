# 向量丛与示性类调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`DG_微分几何`
- **二级子域名称**：`向量丛与示性类`
- **教材对应单元**：`向量丛与示性类理论`
- **核心关键词**：向量丛, 联络, 曲率形式, Chern类, Chern-Weil, 示性类, Euler类, Pfaffian, Gauss-Bonnet-Chern

## 二、基础通法清单 (Base Methods)
- **向量丛联络与曲率形式 Ω=dω+ω∧ω**
- **结构方程与Bianchi恒等式**
- **Chern-Weil同态与Chern类**
- **总Chern类与示性类计算**
- **Euler类/Pfaffian与Gauss-Bonnet-Chern**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 联络形式 $\omega$ 不是整体定义的张量，依赖局部标架，曲率 $\Omega=d\omega+\omega\wedge\omega$ 中的 $\omega\wedge\omega$ 项在非交换情形不可省略；
- 矩阵值形式的楔积与乘法顺序敏感，$\omega\wedge\omega\neq 0$ 除非结构群交换（如 $U(1)$）；
- Chern 类的代表形式依赖联络，但其上同调类无关，不同联络给出同调类相同的闭形式；
- Euler 类/Pfaffian 只对定向实向量丛有定义，需要定向与欧氏度量。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`向量丛联络与曲率形式.md`](references/向量丛联络与曲率形式.md) | 联络与曲率形式、结构方程 | 联络形式、曲率形式、Ω=dω+ω∧ω、Bianchi 恒等式、结构方程 |
| [`Chern类与Chern-Weil理论.md`](references/Chern类与Chern-Weil理论.md) | Chern-Weil 同态与 Chern 类 | Chern 类、Chern-Weil、总 Chern 类、det(I+iΩ/2π)、示性类不变量 |
| [`Euler类与Gauss-Bonnet-Chern定理.md`](references/Euler类与Gauss-Bonnet-Chern定理.md) | Euler 类、Pfaffian 与 Gauss-Bonnet-Chern | Euler 类、Pfaffian、Gauss-Bonnet-Chern、χ(M)=∫Pf(Ω/2π) |


## 三、实战技能卡列表 (References)
- [Chern类与Chern-Weil理论](references/Chern类与Chern-Weil理论.md)
- [Euler类与Gauss-Bonnet-Chern定理](references/Euler类与Gauss-Bonnet-Chern定理.md)
- [向量丛与示性类核心定理与标准化推导](references/向量丛与示性类核心定理与标准化推导.md)
- [向量丛联络与曲率形式](references/向量丛联络与曲率形式.md)
