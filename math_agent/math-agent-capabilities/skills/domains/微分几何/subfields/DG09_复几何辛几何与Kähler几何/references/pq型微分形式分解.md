# (p,q) 型微分形式分解

## 代数分解

复化余切丛分成 (T^{*1,0}\oplus T^{*0,1})，从而
$
\Omega^k(M;\mathbb C)=\bigoplus_{p+q=k}\Omega^{p,q},qquad d=\partial+\bar\partial.
$
可积复结构给出 (\partial^2=\bar\partial^2=0) 和 (\partial\bar\partial+\bar\partial\partial=0)。

## 解题流程

1. 选局部复坐标，写 (dz^i,d\bar z^j)，按含有多少 (dz)/(d\bar z) 分类。
2. 对 wedge 乘积跟踪双次数和符号；用 (d) 的分解判断闭性/恰当性。
3. 复积分题检查顶型 ((n,n))；Dolbeault 共homology 题把 \(\bar\partial\)-闭形式模掉 \(\bar\partial\)-恰当形式。
4. Kähler 情形再使用共轭、Hodge 星和 Lefschetz 算子。

## 常见坑

非可积几乎复结构下 (d) 可能产生非纯 两类分量；不能无条件使用 Dolbeault 复形。共轭会把 ((p,q)) 变为 ((q,p))，但积分取向仍需声明。

## 识别信号

出现 (p,q)-形式、∂/∂bar、Dolbeault 上同调、复共轭、类型纯度或 Kähler 恒等式时调用。

## 选择路线

先在复坐标按 dz 与 dbar z 计数；可积时拆 d=∂+∂bar；积分问题只保留顶型；Kähler 情形再使用 Hodge 星、Lefschetz 和共轭对称。

## 推导/计算骨架

逐项追踪 wedge 次数和符号，验证 ∂^2、∂bar^2；用 d-闭性拆成两种双次数条件。对拉回、楔积和共轭分别记录双次数变化。

## 检查与失败条件

非可积时 d 可能含额外类型分量；共轭改变类型但不自动保持定向。把普通闭形式错当 ∂bar-闭形式是常见误路由。

## 高难题启发

双次数是复杂微分计算的守恒量；先做类型筛选，许多项会因维数或纯度自动消失，再把剩余问题交给 Hodge 或上同调。
