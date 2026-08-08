# 复分析专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="holomorphic-cr"></a>
## 复可微、全纯与Cauchy-Riemann (`holomorphic-cr`)

- 识别：complex differentiable、holomorphic、analytic、Cauchy-Riemann
- 主线：写u+iv→检验偏导与CR→必要时用Wirtinger或极坐标形式
- 必查条件：CR加一阶偏导连续可保证全纯；单点CR不足
- 独立校验：沿两条方向差商一致，导数表达与u_x+iv_x吻合

<a id="series"></a>
## 幂级数、Taylor与Laurent展开 (`series`)

- 识别：power series、Taylor、Laurent、annulus of convergence
- 主线：定位奇点→按区域选择几何级数展开→确定收敛环域
- 必查条件：展开中心和环域必须声明；逐项微积分只在收敛域内部
- 独立校验：乘回/代回函数，系数与奇点主部吻合

<a id="contour-cauchy"></a>
## 复路径积分与Cauchy定理/公式 (`contour-cauchy`)

- 识别：contour integral、closed curve、Cauchy integral formula、primitive
- 主线：检查域、路径和奇点→用原函数/Cauchy定理/公式→处理绕数
- 必查条件：全纯域与同伦条件；Cauchy公式点在曲线内部且路径定向正确
- 独立校验：变形路径不穿过奇点，常数与2πi符号正确

<a id="singularities"></a>
## 零点、孤立奇点与分类 (`singularities`)

- 识别：removable、pole、essential、order of zero
- 主线：求Laurent主部或极限→分可去/极点/本性→用零点阶
- 必查条件：先确认奇点孤立；商函数需比较分子分母零点阶
- 独立校验：乘(z-z0)^m后的极限，主部项数与分类一致

<a id="residues"></a>
## 留数、围道积分与实积分 (`residues`)

- 识别：residue、pole、evaluate real integral、semicircle
- 主线：列出围道内奇点→算留数→估计附加弧→取极限
- 必查条件：围道定向、边界上无奇点或另作凹口主值处理；弧积分确实趋零
- 独立校验：简单极点用两种公式复算，数值/实虚性质与原积分一致

<a id="analytic-principles"></a>
## 最大模、Liouville、开映射与Schwarz (`analytic-principles`)

- 识别：maximum modulus、Liouville、open mapping、Schwarz lemma
- 主线：验证非恒定/有界/单位圆盘映射条件→套相应原则→分析等号
- 必查条件：函数在相关连通域全纯；最大模需内部极值；Schwarz需f(0)=0且映入单位盘
- 独立校验：常函数和边界情况单独处理，等号导致旋转形式

<a id="zeros-counting"></a>
## 辐角原理与Rouché定理 (`zeros-counting`)

- 识别：number of zeros、argument principle、Rouche
- 主线：选比较函数g→在边界证|f-g|<|g|→计零极点含重数
- 必查条件：边界上函数无零/极点，围道简单闭合且定向明确
- 独立校验：零点数为整数并与低阶/数值根粗检一致

<a id="conformal-maps"></a>
## 共形映射与Möbius变换 (`conformal-maps`)

- 识别：conformal、Mobius、map disk/half-plane、cross ratio
- 主线：用三点确定Möbius；分解平移旋转缩放反演；检查区域一侧
- 必查条件：导数非零保证局部共形；Möbius矩阵行列式非零
- 独立校验：边界圆/直线映到圆/直线，测试内部点确定正确半域
