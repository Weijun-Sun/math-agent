# 高等代数专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="matrix-operations"></a>
## 矩阵、逆与分块运算 (`matrix-operations`)

- 识别：matrix inverse、block matrix、trace、rank-one update
- 主线：先核对维度→利用分块/初等变换/低秩结构→求逆或恒等式
- 必查条件：涉及逆和Schur补时相应块可逆；乘法不可交换
- 独立校验：左右乘回单位阵，维度、迹和行列式不变量

<a id="determinants"></a>
## 行列式与多线性结构 (`determinants`)

- 识别：determinant、minor、cofactor、Vandermonde
- 主线：用行列变换、展开、多线性或特征值；保留每步比例/符号
- 必查条件：交换行变号、倍乘行改变因子、加倍数不变
- 独立校验：小阶展开、det(AB)=detA detB、三角矩阵对角积

<a id="linear-systems"></a>
## 线性方程组、消元与秩 (`linear-systems`)

- 识别：Gaussian elimination、rank、consistency、null space
- 主线：增广矩阵行化简→比较秩→参数化解空间→按参数分类
- 必查条件：底域和参数零值分支明确；行变换保持解集
- 独立校验：回代原方程，解空间维数=n-rank(A)

<a id="vector-spaces"></a>
## 线性空间、基与维数 (`vector-spaces`)

- 识别：basis、span、linear independence、dimension、coordinates
- 主线：把对象坐标化→行化简判无关/张成→交换引理/维数公式
- 必查条件：标量域一致；无限集合时有限线性组合定义
- 独立校验：基向量数等于维数，坐标表示唯一

<a id="linear-maps"></a>
## 线性映射、核像与表示矩阵 (`linear-maps`)

- 识别：linear transformation、kernel、image、change of basis、similar matrices
- 主线：用核像定理→选基求矩阵→基变换给相似关系
- 必查条件：矩阵表示的定义域/值域基次序明确；相似只适用于同一空间算子
- 独立校验：dim ker+rank=dim V，换基矩阵方向复核

<a id="eigen-jordan"></a>
## 特征值、对角化与Jordan标准形 (`eigen-jordan`)

- 识别：eigenvalue、diagonalizable、minimal polynomial、Jordan form
- 主线：特征多项式→各特征子空间→几何/代数重数→最小多项式/Jordan链
- 必查条件：Jordan形通常需代数闭域；对角化等价最小多项式无重根
- 独立校验：迹/行列式、Jordan块大小、(A-λI)^k核维数序列

<a id="quadratic-forms"></a>
## 双线性型、二次型与合同 (`quadratic-forms`)

- 识别：quadratic form、congruence、inertia、positive definite、Sylvester
- 主线：对称化矩阵→配方/合同变换→惯性指数→正定判据
- 必查条件：实二次型用对称矩阵；正定主子式判据要求Hermitian/实对称
- 独立校验：合同不改变惯性，随机向量代入符号和特征值复核

<a id="inner-product"></a>
## 内积空间、正交化与谱定理 (`inner-product`)

- 识别：Gram-Schmidt、orthogonal projection、unitary、spectral theorem、SVD
- 主线：验证内积→Gram-Schmidt→投影/最小二乘→正交/酉对角化或SVD
- 必查条件：谱定理对象为实对称/复Hermitian或正规算子；零向量不能归一化
- 独立校验：Q*Q=I、重构A、奇异值非负

<a id="polynomials"></a>
## 一元多项式与矩阵多项式 (`polynomials`)

- 识别：gcd of polynomials、division、roots、Cayley-Hamilton、minimal polynomial
- 主线：Euclid/带余除法→因式与重根→把多项式作用到矩阵
- 必查条件：底域决定分解；重根判据gcd(f,f')；矩阵最小多项式整除特征多项式
- 独立校验：因式乘回、次数/首项、p(A)=0直接复核
