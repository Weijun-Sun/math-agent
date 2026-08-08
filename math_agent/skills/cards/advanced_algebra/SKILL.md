---
name: solve-advanced-algebra
description: Solve advanced algebra and linear algebra problems involving matrices, determinants, linear systems, vector spaces, linear maps, eigenvalues, canonical forms, bilinear and quadratic forms, inner-product spaces, and univariate polynomials. Use when finite-dimensional linear structure, matrix representation, rank, similarity, or congruence determines the answer.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 高等代数竞赛解题 Skill

运行时标识：`advanced_algebra`  
比赛类别：`高等代数`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 出现矩阵、行列式、秩、线性空间/映射、特征值、Jordan形、二次型或多项式。
- 目标在有限维向量空间中由线性结构、相似、合同或内积决定。

不要误激活：

- 群、环、域、理想和域扩张为主时转抽象代数。
- 无限维Banach/Hilbert空间和有界算子为主时转泛函分析。

## 固定解题流程

1. 忠实抄录对象、定义域、参数范围、初始或边界条件、目标和答案类型，不补造题设。
2. 用定义而不是孤立关键词判断主板块；若问题跨域，按决定最终结论的数学结构选主 Skill。
3. 把目标改写为标准对象或标准方程，并先列出候选方法所需的全部假设。
4. 选择信息损失最少、验证路径最短的方法；解析推导优先，数值与工具计算作为可复算证据。
5. 分步推导并记录分支条件、等号条件、唯一性条件以及任何除法、换序、极限交换的合法性。
6. 至少使用两种独立检查：定义回代、边界/初值、小规模特例、量纲/符号、结构不变量或第二种算法。
7. 先给可判分的最终结论，再给必要推导；证明题保留关键方向，构造题验证全部约束。

## 专题路由

| 专题 | 范围 | 识别信号 | 最短主线 |
|---|---|---|---|
| `matrix-operations` | 矩阵、逆与分块运算 | matrix inverse、block matrix、trace、rank-one update | 先核对维度→利用分块/初等变换/低秩结构→求逆或恒等式 |
| `determinants` | 行列式与多线性结构 | determinant、minor、cofactor、Vandermonde | 用行列变换、展开、多线性或特征值；保留每步比例/符号 |
| `linear-systems` | 线性方程组、消元与秩 | Gaussian elimination、rank、consistency、null space | 增广矩阵行化简→比较秩→参数化解空间→按参数分类 |
| `vector-spaces` | 线性空间、基与维数 | basis、span、linear independence、dimension、coordinates | 把对象坐标化→行化简判无关/张成→交换引理/维数公式 |
| `linear-maps` | 线性映射、核像与表示矩阵 | linear transformation、kernel、image、change of basis、similar matrices | 用核像定理→选基求矩阵→基变换给相似关系 |
| `eigen-jordan` | 特征值、对角化与Jordan标准形 | eigenvalue、diagonalizable、minimal polynomial、Jordan form | 特征多项式→各特征子空间→几何/代数重数→最小多项式/Jordan链 |
| `quadratic-forms` | 双线性型、二次型与合同 | quadratic form、congruence、inertia、positive definite、Sylvester | 对称化矩阵→配方/合同变换→惯性指数→正定判据 |
| `inner-product` | 内积空间、正交化与谱定理 | Gram-Schmidt、orthogonal projection、unitary、spectral theorem、SVD | 验证内积→Gram-Schmidt→投影/最小二乘→正交/酉对角化或SVD |
| `polynomials` | 一元多项式与矩阵多项式 | gcd of polynomials、division、roots、Cayley-Hamilton、minimal polynomial | Euclid/带余除法→因式与重根→把多项式作用到矩阵 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 矩阵计算尽量使用精确有理/符号算术；浮点结果需残差和条件数。
- 特征/Jordan结果用迹、行列式、最小多项式和核维数独立复核。
- 参数矩阵必须分支处理使主元或判别式为零的情形。

工具失败、解析不适用或规模超限时，必须返回结构化“不适用”并改走理论推理；不得编造计算结果。

## 验证与提交

读取 [`references/verification-and-output.md`](references/verification-and-output.md)，
逐项检查本板块的不变量、易错前提、边界条件和答案格式。覆盖范围、交界与知识来源见
[`references/coverage-map.md`](references/coverage-map.md)。

答案契约：

- 跟随题目语言作答；中英文混合题默认中文。
- 第一段给最终答案；选择题给选项和值，数值题给精确值并按需附近似值。
- 每次首次调用定理时说明本题为何满足其关键条件。
- 分类讨论必须穷尽且互斥；条件不足时给条件化结论，不臆造缺失信息。
- 证明题明确必要性、充分性或双向；反例题同时验证题设与反例破坏的结论。
- JSON 最终字段只放可判分答案，解释与校验放在独立字段，禁止输出 UNKNOWN 或占位语。

## Intern-S 竞赛运行契约

- 每题只注入最相关的一个专题切片；完整知识仍保存在本 Skill 与 `references/`，不重复塞入上下文。
- 读题、工具选择、验证和答案整理使用短输出并关闭 thinking；只有无确定性工具的证明或综合推理才启用深度 thinking。
- 原生 Tool Call 可用时直接调用注册工具；官方最小 Client 不暴露 tools 时退化为单个紧凑 MathMCP JSON，禁止混入解释文本。
- 发生截断、协议解析失败或工具失败时保留已验证事实，只重做当前最小目标；不得从头复述整条推理链。
- 提交前执行本领域定理条件、边界/反例、独立复算和答案格式四类检查，并保证 `answer_available`、`format_valid` 与真实状态一致。
