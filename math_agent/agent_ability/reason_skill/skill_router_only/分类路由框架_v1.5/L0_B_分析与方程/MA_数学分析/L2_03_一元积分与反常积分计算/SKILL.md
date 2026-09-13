# 一元积分与反常积分计算 (MA03)

> L1 域：MA_数学分析 | 教材单元：一元积分

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：反常积分, 敛散性, Abel判别法, Dirichlet判别法, Cauchy主值, 变上限积分, Wallis公式
- **边界声明**：复变围道留数求实积分归入 CA03；含参变量积分一致收敛归入 MA08；Lebesgue 积分可积性归入 MT10。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：三角代换, 分部积分递推, 留数定理辅助, 对称区间奇偶消去, 有理函数分式拆分
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：对瑕积分忽视奇点位置，直接盲目套用 Newton-Leibniz 公式
- ❌ **陷阱**：在分部积分中未验证边界极限是否存在
- ❌ **陷阱**：混淆绝对收敛与条件收敛，直接对条件收敛反常积分作换元

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`反常积分敛散性判定_Abel与Dirichlet判别法.md`](references/反常积分敛散性判定_Abel与Dirichlet判别法.md) | 反常积分敛散性判定_Abel与Dirichlet判别法 | 无穷限积分 int_a^infty f(x)g(x)dx、含振荡因子 sin x, cos x 的乘积型积分 |
| [`换元积分法与分部积分递推公式.md`](references/换元积分法与分部积分递推公式.md) | 换元积分法与分部积分递推公式 | 计算复杂初等不定积分/定积分、三角有理式积分与万能代换 |
| [`积分中值定理与Cauchy-Schwarz积分不等式.md`](references/积分中值定理与Cauchy-Schwarz积分不等式.md) | 积分中值定理与Cauchy-Schwarz积分不等式 | 证明定积分与被积函数值的估计、连续函数积分等于中值点乘区间长度 |
| [`定积分几何应用与Simpson拟柱体体积公式.md`](references/定积分几何应用与Simpson拟柱体体积公式.md) | 定积分几何应用与Simpson拟柱体体积公式 | 已知平行截面面积函数 S(z) 求立体体积、拟柱体体积 Simpson 公式 V = h(B+4M+T)/6 |


## 三、实战技能卡列表 (References)
- [反常积分敛散性判定_Abel与Dirichlet判别法](references/反常积分敛散性判定_Abel与Dirichlet判别法.md)
- [定积分几何应用与Simpson拟柱体体积公式](references/定积分几何应用与Simpson拟柱体体积公式.md)
- [换元积分法与分部积分递推公式](references/换元积分法与分部积分递推公式.md)
- [积分中值定理与Cauchy-Schwarz积分不等式](references/积分中值定理与Cauchy-Schwarz积分不等式.md)
