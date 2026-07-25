# 项目结构说明

本文档用于帮助团队成员快速判断：文件应该放哪里、从哪里开始读项目、哪些目录是正式代码，哪些目录只是实验或资料。

## 根目录

根目录只保留比赛入口、项目配置和少量说明：

- `main.py`：本地批量运行入口。
- `user_agent.py`：比赛核心提交文件，内部定义 `ReasoningAgent` 和 LangGraph 解题流程。
- `llm_client.py`：大模型 API 客户端，本地从 `.env` 读取密钥。
- `requirements.txt`：依赖列表。
- `README.md`：项目总入口说明。
- `.gitignore`：忽略本地缓存、密钥和运行输出。

不要把普通文档、实验结果、临时数据继续堆到根目录。

## 正式代码

### `agent_core/`

智能体系统的核心代码。

- `router_taxonomy.py`：数学大类、小类、关键词、方法、工具、验证器和预算的能力调度配置。
- `rule_solvers.py`：确定性规则求解器。当前定位是可调用工具，不再在主流程中命中后直接返回。
- `tool_dispatcher.py`：数学工具统一调度器，负责白名单、参数检查、超时执行和工具结果回传。
- `answer_check.py`：答案抽取和本地等价检查。
- `math_types.py`：结构化结果类型。
- `sympy_tools.py`：旧路径兼容入口，新代码优先使用根目录 `math_tools/`。

### `math_tools/`

数学基础工具库。这里的函数只实现基础公式和确定性计算，不写完整题目逻辑链。

- `expression_tools.py`：表达式解析、化简、展开、因式分解、代入、数值计算。
- `trig_exp_log_tools.py`：三角、反三角、指数、对数和恒等变形。
- `equation_tools.py`：方程、不等式、方程组、配方、判别式、分式分解。
- `calculus_tools.py`：极限、导数、偏导、Hessian、Taylor、积分、级数。
- `fourier_tools.py`：周期、傅里叶系数、积化和差、三角积分、级数赋值。
- `linear_algebra_tools.py`：矩阵、行列式、秩、RREF、特征值、二次型。
- `probability_tools.py`：条件概率、分布、期望、方差、PMF/CDF。
- `statistics_tools.py`：估计、检验、置信区间、OLS、残差、R 方。
- `discrete_tools.py`：集合、关系、组合、数论、模运算、图论基础。
- `ode_numeric_tools.py`：ODE、Newton、二分法、数值积分、Euler、RK4。
- `advanced_math_tools.py`：复分析、测度、泛函、微分几何等进阶基础工具。
- `common/`：格式化、解析、运行超时、SymPy 后端等公共基础设施。

### `tools/`

离线开发工具，不属于比赛入口。

- `tools/evaluation/`：评测、benchmark、对比实验、账本生成。
- `tools/problem_pipeline/`：题目归一化、错题检测、聚类、规则挖掘和报告生成。
- `tools/router_coverage/`：路由覆盖率分析。

### `tests/`

自动化测试。新增功能必须尽量补对应测试。

## 数据目录

### `sample_data/`

官方样例输入。

### `data/`

项目内部数据。

- `data/problem_test/`：较大的题目样例集。
- `data/candidates/`：候选数据和路由种子数据。
- `data/knowledge/`：错题、正确题、规则候选、路由不匹配记录和人工样例。
- `data/raw/`：原始数据说明。
- `data/schemas/`：数据格式说明。

## 文档目录

### `docs/guides/`

团队协作、学习路径、会议纪要、项目结构和负责人手册。

### `docs/architecture/`

架构设计和离线题目管线设计。

### `docs/diagrams/`

Mermaid 类图、时序图等。

### `docs/issues/`

任务拆分、分工说明和 issue 风格的工作卡片。

### `docs/archive/`

旧 baseline 说明、历史迁移资料等归档内容。

### `docs/notes/`

零散笔记和临时结论。

## 报告与实验

### `reports/`

研究报告、阶段总结、代码审查材料、展示页面和 PPT。

- `reports/presentations/`：PPT。
- `reports/pdfs/`：PDF 版本报告。

### `experiments/`

历史实验输出，用于对比不同算法版本。

### `outputs/`、`sample_outputs/`

本地运行生成的输出目录，通常不需要提交。

## 文件放置原则

1. 比赛平台必须直接看到的文件放根目录。
2. 智能体核心代码放 `agent_core/`。
3. 数学基础工具放 `math_tools/`。
4. 离线脚本放 `tools/`。
5. 测试放 `tests/`。
6. 题目、错题、知识数据放 `data/`。
7. 会议、协作、架构、任务说明放 `docs/`。
8. 汇报材料和阶段性成果放 `reports/`。
9. 临时运行输出不要提交，统一放被忽略的输出目录。
