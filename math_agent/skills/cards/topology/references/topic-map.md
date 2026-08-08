# 拓扑学专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="spaces-bases"></a>
## 拓扑空间、基、子空间与闭包 (`spaces-bases`)

- 识别：topology、basis、subbasis、closure、interior、boundary
- 主线：按开集公理/基判据→由邻域刻画闭包/内部→处理子空间相交形式
- 必查条件：底集固定；基覆盖底集且交点局部可细化
- 独立校验：空集/全集、任意并/有限交；闭包算子Kuratowski性质

<a id="continuity-homeomorphism"></a>
## 连续映射、同胚与嵌入 (`continuity-homeomorphism`)

- 识别：continuous map、homeomorphism、embedding、open/closed map
- 主线：用开集逆像或基逆像判连续→双射逆连续判同胚→用不变量排除
- 必查条件：连续双射不必同胚；紧到Hausdorff时才自动
- 独立校验：逆映射、开/闭性与紧致/连通等不变量

<a id="product-quotient"></a>
## 积拓扑与商拓扑 (`product-quotient`)

- 识别：product topology、quotient map、identification、projection
- 主线：积空间用有限坐标限制基；商空间用q^{-1}(U)开判定；映射用泛性质
- 必查条件：积拓扑不等于箱拓扑（无限积）；商映射需满射连续且按定义识别开集
- 独立校验：投影连续，商映射常值于等价类，诱导映射良定义

<a id="separation-countability"></a>
## 分离公理与可数性 (`separation-countability`)

- 识别：T0/T1/T2、Hausdorff、regular、normal、first/second countable
- 主线：逐对点/点闭集构造邻域→区分可数局部基和全局基→用反例链
- 必查条件：正则/正规是否包含T1依教材约定；子空间/积/商继承性质不同
- 独立校验：标准反例：有限补、Sorgenfrey、不可数积等按需测试

<a id="compactness"></a>
## 紧致、局部紧致与紧化 (`compactness`)

- 识别：compact、open cover、finite subcover、sequential compact、local compact
- 主线：按开覆盖定义；度量空间可用序列/全有界+完备；构造有限子覆盖或坏覆盖
- 必查条件：闭有界等价只在有限维欧氏/Heine-Borel空间；序列紧与紧致一般不等价
- 独立校验：连续像紧、Hausdorff中紧集闭、有限交性质

<a id="connectedness"></a>
## 连通、道路连通与分支 (`connectedness`)

- 识别：connected、path connected、components、intermediate value
- 主线：排除分离或用连续像→构造路径→求连通/道路分支
- 必查条件：道路连通推出连通，逆一般不成立；局部条件另论
- 独立校验：像空间区间性、分支极大性、经典拓扑正弦曲线反例

<a id="metric-baire"></a>
## 度量化、完备性与Baire范畴 (`metric-baire`)

- 识别：metric topology、complete、Baire、dense G-delta
- 主线：构造/比较度量→Cauchy判完备→嵌套稠密开集应用Baire
- 必查条件：完备性依度量而拓扑可度量性另论；Baire对完备度量或局部紧Hausdorff
- 独立校验：等价度量可有不同完备性，极限仍在空间

<a id="homotopy-pi1"></a>
## 同伦、基本群与Van Kampen (`homotopy-pi1`)

- 识别：homotopy、fundamental group、loop、deformation retract、Van Kampen
- 主线：选基点→用变形收缩/积/粘合→Van Kampen生成元关系→用不变量排同胚
- 必查条件：道路连通和基点处理；Van Kampen覆盖开且交集道路连通等
- 独立校验：恒等/逆路径，已知π1(S1)=Z和单连通模型回归

<a id="covering"></a>
## 覆盖空间与提升 (`covering`)

- 识别：covering map、lift、deck transformation、universal cover
- 主线：验证均匀覆盖邻域→路径/同伦提升→用子群对应和deck群
- 必查条件：基空间常需道路连通、局部道路连通、半局部单连通以保证普遍覆盖
- 独立校验：纤维离散，提升初点唯一，环路提升终点与子群一致

<a id="homology"></a>
## 单纯/奇异同调基础 (`homology`)

- 识别：chain complex、boundary map、homology、Euler characteristic
- 主线：写链群和边界矩阵→验证∂²=0→求ker/im商→用长正合/Mayer-Vietoris
- 必查条件：系数群和同调理论版本明确；复形/空间分解满足定理条件
- 独立校验：Betti数非负，Euler示性数与胞腔计数/已知空间一致
