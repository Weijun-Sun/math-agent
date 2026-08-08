# 抽象代数专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="groups-subgroups"></a>
## 群、子群与循环群 (`groups-subgroups`)

- 识别：group、subgroup、cyclic、order of element、generator
- 主线：从封闭/单位/逆元或子群判据入手；循环群转化为整数模加法
- 必查条件：运算和底集固定；有限群阶与元素阶均为正整数
- 独立校验：单位元唯一、逆元唯一、元素阶整除群阶

<a id="cosets-quotients"></a>
## 陪集、正规子群与商群 (`cosets-quotients`)

- 识别：coset、normal subgroup、quotient group、index
- 主线：证明陪集分割；用gNg^{-1}=N或左右陪集判正规；再定义商运算
- 必查条件：商群必须N正规；无限群指数/基数论证另行处理
- 独立校验：商运算代表元无关，|G|=|N|[G:N]在有限情形成立

<a id="homomorphisms"></a>
## 同态、同构与结构定理 (`homomorphisms`)

- 识别：homomorphism、kernel、image、isomorphism theorem
- 主线：先证保持运算→求核像→用第一同构定理；再处理对应关系
- 必查条件：核是正规子群/理想；诱导映射需良定义
- 独立校验：核像闭合，商对象阶数/维数与目标吻合

<a id="actions-sylow"></a>
## 群作用、轨道与Sylow理论 (`actions-sylow`)

- 识别：group action、orbit、stabilizer、class equation、Sylow
- 主线：构造作用→轨道稳定子→类方程/计数；按Sylow同余与整除约束
- 必查条件：作用公理成立；Sylow只针对有限群及素数幂分解
- 独立校验：轨道大小和为集合大小，n_p≡1 mod p且n_p|m

<a id="rings-ideals"></a>
## 环、理想与商环 (`rings-ideals`)

- 识别：ring、ideal、principal、prime/maximal ideal、quotient ring
- 主线：逐项验证理想吸收性；用商映射和核；以商环是否整环/域判素/极大
- 必查条件：交换性和单位元约定需声明；左/右/双边理想分清
- 独立校验：商运算良定义，理想闭合且吸收，零因子与单位元复核

<a id="polynomials"></a>
## 多项式、整除与不可约性 (`polynomials`)

- 识别：polynomial ring、irreducible、Eisenstein、Gauss lemma、factor
- 主线：先看次数/根/模素数约化；再用Eisenstein或Gauss引理
- 必查条件：底环是UFD/域的条件；模p约化须首项不被p消掉
- 独立校验：因式次数与首尾系数重构，多项式因子乘回原式

<a id="fields-extensions"></a>
## 域扩张与最小多项式 (`fields-extensions`)

- 识别：field extension、minimal polynomial、degree、algebraic、basis
- 主线：求最小多项式→扩张次数→幂基/塔式法则→计算共轭
- 必查条件：最小多项式在基域上首一不可约；简单代数扩张同构为F[x]/(m)
- 独立校验：基的线性无关与张成，次数乘法和元素表示唯一性

<a id="finite-fields"></a>
## 有限域与初等Galois结构 (`finite-fields`)

- 识别：GF(q)、finite field、Frobenius、splitting field、Galois
- 主线：写q=p^n→用不可约多项式构造→Frobenius与循环乘法群
- 必查条件：有限域特征为素数，阶必为素数幂；Galois结论需正规且可分
- 独立校验：元素满足x^q=x，乘法群阶q-1，子域阶对应整除关系
