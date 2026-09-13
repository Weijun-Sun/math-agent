# 分式线性变换Moebius与Schwarz引理及自同构

## 板块 1：核心定理与公式闭式
1. **分式线性变换 (Möbius Transformation)**：
   $$w = f(z) = \frac{az + b}{cz + d} \quad (ad - bc \ne 0)$$
   - **保圆性**：将扩充复平面 $\overline{\mathbb{C}}$ 上的圆周或直线映射为圆周或直线；
   - **保交比不变性 (Cross-Ratio)**：四点的交比在任意 Möbius 变换下保持严格不变：
     $$(w, w_1, w_2, w_3) = (z, z_1, z_2, z_3) \iff \frac{w - w_1}{w - w_3} \cdot \frac{w_2 - w_3}{w_2 - w_1} = \frac{z - z_1}{z - z_3} \cdot \frac{z_2 - z_3}{z_2 - z_1}$$
   - **保对称点原理**：若点对 $z, z^*$ 关于圆 $C$ 对称，则其像点 $w, w^*$ 关于像圆 $f(C)$ 亦对称。
2. **Schwarz 引理 (Schwarz's Lemma)**：
   设 $f: \mathbb{D} \to \mathbb{D}$ 在单位圆盘 $\mathbb{D} = \{|z| < 1\}$ 内全纯，且 $f(0) = 0$。则：
   $$|f(z)| \le |z| \quad (\forall z \in \mathbb{D}), \quad |f'(0)| \le 1$$
   若存在非零点 $z_0$ 使得 $|f(z_0)| = |z_0|$ 或 $|f'(0)| = 1$，则 $f(z) = e^{i\theta} z$ 为纯旋转变换。
3. **单位圆盘自同构群 $\text{Aut}(\mathbb{D})$**：
   $$\text{Aut}(\mathbb{D}) = \left\{ f(z) = e^{i\theta} \frac{z - a}{1 - \bar{a} z} \;\middle|\; \theta \in \mathbb{R}, |a| < 1 \right\}$$
4. **上半平面 $\mathbb{H}$ 到单位圆盘 $\mathbb{D}$ 的标准共形映射**：
   $$w = \frac{z - i}{z + i}$$

## 板块 2：判定条件与触发特征
- 题面要求将上半平面、圆外区域、角形区域通过初等共形变换映射为单位圆盘；
- 证明全纯自映射的导数极值界限。

## 板块 3：标准推导/证明骨架 (CoT)
1. **边界三点定交比**：在定义域边界取三点 $z_1, z_2, z_3$ 对应目标边界点 $w_1, w_2, w_3$；
2. **写出交比方程求解 $w(z)$**；
3. **验证内部对应点**：检验一个内点（如 $z=i$）映射到单位圆盘内部（$|w| < 1$）。

## 板块 4：反例与边界陷阱
- **定向相反陷阱**：边界三点的遍历顺序决定了内部是映射为圆内还是圆外，必须保证“沿边界行走时左侧为区域内部”的定向一致性。

## 板块 5：经典竞赛范例
**题目**：求将上半平面 $\mathbb{H} = \{\text{Im}(z) > 0\}$ 映射为单位圆盘 $\mathbb{D} = \{|w| < 1\}$ 且满足 $f(i) = 0, \arg f'(i) = 0$ 的唯一共形映射。
**解析**：
1. 上半平面到单位圆的一般共形映射形式为 $w = e^{i\theta} \frac{z - z_0}{z - \bar{z}_0}$（$\text{Im}(z_0) > 0$）；
2. 由 $f(i) = 0 \implies z_0 = i$；
3. 故 $f(z) = e^{i\theta} \frac{z - i}{z + i}$；
4. 求导：$f'(z) = e^{i\theta} \frac{(z+i) - (z-i)}{(z+i)^2} = \frac{2i e^{i\theta}}{(z+i)^2}$。在 $z=i$ 处：$f'(i) = \frac{2i e^{i\theta}}{(2i)^2} = \frac{e^{i\theta}}{2i} = -\frac{i}{2} e^{i\theta}$；
5. 由 $\arg f'(i) = 0 \implies f'(i) > 0 \implies e^{i\theta} = i$；
6. 最终映射解析式为 $w = i \frac{z - i}{z + i} = \frac{iz + 1}{z + i}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
z = sp.Symbol('z')
f = (z - sp.I) / (z + sp.I)
# 验证 f(i) = 0 且模长在实轴为 1
assert f.subs(z, sp.I) == 0
x = sp.Symbol('x', real=True)
mod_w_sq = sp.simplify((f.subs(z, x) * sp.conjugate(f.subs(z, x))))
assert mod_w_sq == 1
print("✅ 上半平面到单位圆盘标准共形映射断言成立")
```
