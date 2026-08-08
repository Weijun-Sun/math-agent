# 泛函分析专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="normed-banach"></a>
## 赋范空间、Banach空间与完备性 (`normed-banach`)

- 识别：normed space、Banach、Cauchy sequence、equivalent norms
- 主线：验证范数→识别Cauchy序列→构造极限并证仍在空间；有限维用范数等价
- 必查条件：底域与范数明确；子空间完备当且仅当在Banach空间中闭
- 独立校验：极限同时满足点态/范数条件，反例检查未闭子空间

<a id="bounded-operators"></a>
## 有界线性算子与算子范数 (`bounded-operators`)

- 识别：bounded linear operator、continuous linear map、operator norm
- 主线：先证线性→找统一范数界→由单位球上确界求范数→核像分析
- 必查条件：线性映射连续等价于有界；只在一点连续亦可推出处处连续
- 独立校验：齐次缩放、单位向量逼近上确界、复合范数次乘性

<a id="dual-hahn-banach"></a>
## 对偶空间与Hahn-Banach (`dual-hahn-banach`)

- 识别：dual space、linear functional、extension、separation
- 主线：在子空间定义泛函→验证支配次线性函数/范数界→延拓→用分离构造
- 必查条件：实/复版本不同；延拓保持范数需要线性泛函有界
- 独立校验：延拓在原子空间一致，范数上下界相等

<a id="fundamental-theorems"></a>
## 一致有界、开映射与闭图 (`fundamental-theorems`)

- 识别：uniform boundedness、open mapping、closed graph、inverse theorem
- 主线：先验证Banach条件→将点态有界/满射/闭图转成统一范数结论
- 必查条件：定义域或值域的完备性按定理要求逐项核对；算子线性有界/闭
- 独立校验：缺失完备性的经典反例，结论常数是否真正统一

<a id="hilbert"></a>
## Hilbert空间、正交投影与Riesz表示 (`hilbert`)

- 识别：inner product、orthogonal projection、Riesz representation、adjoint
- 主线：用投影定理分解x=m+m⊥→构造代表向量→处理伴随
- 必查条件：子空间必须闭才能保证最近点；泛函有界；复内积线性槽约定明确
- 独立校验：P²=P、P*=P、残差正交、范数等式

<a id="weak-convergence"></a>
## 弱/弱星收敛与对偶性 (`weak-convergence`)

- 识别：weak convergence、weak-star、reflexive、Banach-Alaoglu
- 主线：按所有连续线性泛函测试弱收敛；用有界性和紧致性抽取子列
- 必查条件：弱与弱星拓扑区分；序列紧致与一般紧致在不可分情形不同
- 独立校验：弱收敛序列必范数有界，范数下半连续

<a id="compact-fredholm"></a>
## 紧算子与Fredholm理论 (`compact-fredholm`)

- 识别：compact operator、Fredholm alternative、finite rank、integral operator
- 主线：把有界序列映为有收敛子列→用有限秩逼近/Arzelà-Ascoli→分析I-K
- 必查条件：空间完备性和算子紧性；Fredholm替代通常针对紧算子及特定空间
- 独立校验：单位球像相对紧，核有限维，非零谱点特征向量存在

<a id="spectrum"></a>
## 谱、预解式与谱半径 (`spectrum`)

- 识别：spectrum、resolvent、spectral radius、self-adjoint、normal operator
- 主线：判断λI-T可逆且逆有界→分点/连续/剩余谱→用谱半径公式
- 必查条件：Banach代数元素或有界算子；自伴/正规结论只在Hilbert空间
- 独立校验：谱非空紧致，包含于||T||圆盘；有限维退化为特征值
