# de Rham 复形与上同调

## 复形

\[
0\longrightarrow\Omega^0(M)\xrightarrow d\Omega^1(M)
\xrightarrow d\cdots\xrightarrow d\Omega^n(M)\longrightarrow0,
\]
其中 \(d^2=0\)。定义
\[
Z^k(M)=\ker(d:\Omega^k\to\Omega^{k+1}),\qquad
B^k(M)=\operatorname{im}(d:\Omega^{k-1}\to\Omega^k),
\]
\[
H^k_{\mathrm{dR}}(M)=Z^k(M)/B^k(M).
\]

## 解题流程

1. 先算 \(d\omega\)，判断 \(\omega\) 是否闭；
2. 若闭，再判断它是否为全局 \(d\eta\)；
3. 用 Poincaré 引理处理局部/可缩区域；
4. 若区域有洞，计算周期积分或使用 Mayer–Vietoris；
5. 最后用拓扑模型核对维数。

## 结构启发

上同调不是“闭形式的集合”，而是闭形式模去恰当形式；恰当形式的积分沿闭链必为零。拉回诱导上同调映射，微分同伦映射诱导同一上同调映射，这为证明拓扑不变量提供主线。
