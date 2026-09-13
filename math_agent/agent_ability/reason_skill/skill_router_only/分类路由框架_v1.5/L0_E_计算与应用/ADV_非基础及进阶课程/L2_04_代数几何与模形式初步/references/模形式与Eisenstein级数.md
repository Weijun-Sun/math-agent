# 模形式与Eisenstein级数

## 板块 1：核心定理与公式闭式
1. **模群作用**：$\gamma=\begin{pmatrix}a&b\\c&d\end{pmatrix}\in SL_2(\mathbb Z)$ 作用于上半平面 $\mathbb H$：
   $$\gamma z=\frac{az+b}{cz+d}$$
2. **权 $k$ 模形式**：全纯函数 $f:\mathbb H\to\mathbb C$ 满足
   $$f(\gamma z)=(cz+d)^k f(z),\quad\forall\gamma\in SL_2(\mathbb Z)$$
   且在尖点 $i\infty$ 全纯（Fourier 展开 $f(z)=\sum_{n\ge0}a_n q^n$，$q=e^{2\pi iz}$）。
3. **Eisenstein 级数**（权 $2k\ge4$）：
   $$G_{2k}(z)=\sum_{(m,n)\neq(0,0)}\frac1{(mz+n)^{2k}}$$
4. **Fourier 展开**：
   $$G_{2k}(z)=2\zeta(2k)+\frac{2(2\pi i)^{2k}}{(2k-1)!}\sum_{n=1}^\infty\sigma_{2k-1}(n)q^n,\qquad \sigma_r(n)=\sum_{d\mid n}d^r$$
5. **归一化 Eisenstein 级数**：$E_4(z)=\dfrac{G_4}{2\zeta(4)}=1+240\displaystyle\sum_{n\ge1}\sigma_3(n)q^n$。

## 板块 2：判定条件与触发特征
- 权/级/尖点、Eisenstein 级数 Fourier 系数；
- $\sigma_k(n)$ 除数幂和、模判别式 $\Delta$、$j$-不变量；
- 验证模变换律（只需生成元 $T:z\mapsto z+1$ 与 $S:z\mapsto-1/z$）。

## 板块 3：标准推导/证明骨架 (CoT)
1. 验证模性：在 $T$ 与 $S$ 两生成元上验证变换律。
2. Fourier 展开：用 Lipschitz 求和公式
   $$\sum_{n\in\mathbb Z}\frac1{(z+n)^k}=\frac{(-2\pi i)^k}{(k-1)!}\sum_{r=1}^\infty r^{k-1}e^{2\pi i rz}$$
3. 合并 $m$ 的求和得 $\sigma_{k-1}(n)$ 系数。

## 板块 4：反例与边界陷阱
- **奇权无非零模形式**（无字符）：$-I$ 作用给出 $f=(-1)^k f$，$k$ 奇时 $f\equiv0$。
- **$G_2$ 非模形式**：条件收敛，需加修正常数项，否则不满足变换律。
- 权 $2k<4$ 的 Eisenstein 级数不绝对收敛。
- 模形式要求尖点**全纯**（非亚纯），否则得到的是亚纯模形式（弱模形式）。

## 板块 5：经典竞赛范例
**题目**：写出 $E_4(z)=1+240q+2160q^2+\cdots$ 的 Fourier 系数，验证 $a_1=240\sigma_3(1)$、$a_2=240\sigma_3(2)$。
**解析**：
1. $E_4=\dfrac{G_4}{2\zeta(4)}$，$2\zeta(4)=2\cdot\dfrac{\pi^4}{90}=\dfrac{\pi^4}{45}$。
2. $G_4$ 的 $q^n$ 系数为 $\dfrac{2(2\pi)^4}{3!}\sigma_3(n)=\dfrac{16\pi^4}{3}\sigma_3(n)$。
3. 归一化后 $E_4$ 的 $q^n$ 系数为 $\dfrac{16\pi^4/3}{\pi^4/45}\sigma_3(n)=240\,\sigma_3(n)$。
4. $\sigma_3(1)=1$，$\sigma_3(2)=1+8=9$，故 $E_4=1+240q+2160q^2+\cdots$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
def sigma(k, N):
    return sum(d**k for d in sp.divisors(N))
assert sigma(3, 1) == 1 and sigma(3, 2) == 9
# 常数项 2ζ(4)=π⁴/45，q 系数 = 16π⁴/3，归一化系数比 = 240
c0, c1 = sp.Rational(1, 45), sp.Rational(16, 3)
assert sp.simplify(c1 / c0) == 240
assert sp.simplify(sp.zeta(4) - sp.pi**4/90) == 0
print("✅ E4 = 1 + 240q + 2160q² + …（σ₃(1)=1, σ₃(2)=9, 系数比 240）")
```
