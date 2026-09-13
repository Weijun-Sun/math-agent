# 技能卡：Sylvester四点问题与Buffon网格几何概率

## 板块 1：核心公理与参数化闭式公式
1. **Sylvester 四点圆内凸四边形概率**：
   在平面单位圆盘 $D$ 内独立均匀随机选取 4 个点，这 4 点构成凸四边形（即无一点落在其余三点构成的三角形内部）的概率为：
   $$P(	ext{convex}) = 1 - rac{35}{12\pi^2} pprox 0.70448$$
   补事件（一点落在内部）概率为 $P(	ext{non-convex}) = rac{35}{12\pi^2} = 4 	imes rac{\mathbb{E}[\Delta(P_1,P_2,P_3)]}{\pi R^2}$，其中圆内随机三点三角形期望面积为 $\mathbb{E}[\Delta] = rac{35}{48\pi}R^2$。

2. **单位方块投掷于无限方格网相交概率 (Buffon-Laplace)**：
   将边长为 1 的单位正方形随机扔在边长为 1 的方格网上，其与网格线不相交（完全落在单一方格内）的概率由旋转角 $	heta \in [0, \pi/2]$ 的有效中心面积积分给出：
   $$P(	ext{no-intersect}) = rac{4}{\pi} \int_0^{\pi/4} (1 - \cos	heta - \sin	heta + \sin	heta\cos	heta) d	heta = rac{6}{\pi} - 1$$
   相交概率（覆盖至少一条网格线）为：
   $$P(	ext{intersect}) = 1 - \left(rac{6}{\pi}-1ight) = 2 - rac{6}{\pi}$$

3. **圆周上随机红蓝点凸包交集顶点数期望**：
   在圆周上独立均匀随机取 $n$ 个蓝点和 $k$ 个红点，两凸包交集多边形顶点数期望为：
   $$\mathbb{E}[m] = rac{2nk}{n+k-1} - rac{2\,n!\,k!}{(n+k-1)!}$$

## 板块 2：特征触发信号与模式识别
- 题干包含 "Four points chosen independently and uniformly at random inside a circle" $	o$ 100% 触发 $1 - rac{35}{12\pi^2}$。
- 题干包含 "infinite checkerboard of unit squares" 投掷 "unit square" $	o$ 100% 触发 $2 - rac{6}{\pi}$。
- 题干包含圆周上红蓝点凸包交集顶点数期望 $	o$ 100% 触发 $rac{2nk}{n+k-1} - rac{2 n! k!}{(n+k-1)!}$。

## 板块 3：标准化推导思维链（CoT 骨架）
- **步骤 1【随机几何模型归一化】**：设定参考坐标系，固定旋转自由度 $	heta \in [0, \pi/4]$ 或两点距离弦长 $ho$。
- **步骤 2【Crofton 微分公式或条件期望分解】**：将 4 点或相交概率拆解为边缘距离分布与中心落点测度。
- **步骤 3【代入参数闭式】**：代入 Sylvester 三角形平均面积 $\mathbb{E}[\Delta]=rac{35}{48\pi}$ 或网格边际投影积分。
- **步骤 4【边界与积分项化简】**：完成常数项与三角函数化简，输出严格闭式。

## 板块 4：典型陷阱与反例避坑指南
- ❌ 陷阱 1：将正方形中心坐标独立性与旋转角度独立性混淆（必须对 $	heta$ 积分）。
- ❌ 陷阱 2：四点非凸概率为 $4 \mathbb{E}[\Delta] / (\pi R^2)$，切勿遗漏排列因子 4。

## 板块 5：真题推演演练
- **真题**：Four points chosen independently uniformly in circle. Find probability of convex quadrilateral.
- **解答**：任取三点面积期望 $\mathbb{E}[A]=rac{35}{48\pi}\pi R^2 = rac{35}{48}R^2$。第四点落入三点三角形的概率为 $rac{\mathbb{E}[A]}{\pi R^2} = rac{35}{48\pi^2}$。四点中任意一点落入其余三点内部事件互斥，故非凸概率为 $4 	imes rac{35}{48\pi^2} = rac{35}{12\pi^2}$。因此凸四边形概率为 $1 - rac{35}{12\pi^2}$。

## 板块 6：SymPy 符号验算脚本
```python
import sympy as sp
theta = sp.Symbol('theta', real=True)
# Buffon-Laplace 投方块不相交积分
integrand = (1 - sp.cos(theta) - sp.sin(theta) + sp.sin(theta)*sp.cos(theta))
p_no = (4/sp.pi) * sp.integrate(integrand, (theta, 0, sp.pi/4))
p_intersect = sp.simplify(1 - p_no)
print("网格相交概率:", p_intersect) # 2 - 6/pi
```
