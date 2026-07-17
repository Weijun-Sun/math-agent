# 项目结构说明

这个仓库的整理原则是：比赛平台必须直接看到的入口文件继续放在根目录；我们自己写的算法、工具、实验脚本放进对应文件夹。

## 根目录：比赛入口

- `user_agent.py`：比赛必须提交的核心入口，里面暴露 `ReasoningAgent`。
- `main.py`：本地调试 runner，用来模拟官方平台怎么调用智能体。
- `llm_client.py`：本地开发用的大模型 client，正式评测时平台会提供自己的 client。
- `README.md`：官方 baseline 说明和提交规范。
- `requirements.txt`：项目依赖。

根目录尽量只放这些关键文件，方便后面打包、提交和检查。

## agent_core：智能体核心代码

- `agent_core/router_taxonomy.py`：数学大类、小类、关键词和题目分类规则。
- `agent_core/rule_solvers.py`：确定性规则求解器的注册、分发和兜底逻辑。
- `math_tools/`：数学解题工具库，统一存放可复用、可测试的确定性数学计算工具。
- `math_tools/sympy_tools.py`：薄兼容入口，对外汇总已有 SymPy 工具接口。
- `math_tools/common/sympy_backend.py`：早期 SymPy 工具共享底层，后续不要继续堆新工具。
- `math_tools/*_tools.py`：第一版 10 个核心数学工具模块，比如表达式、方程、微积分、线性代数、概率统计、离散数学、ODE/数值分析和进阶数学。
- `agent_core/sympy_tools.py`：旧路径兼容入口，新代码优先使用根目录 `math_tools/`。
- `agent_core/answer_check.py`：本地评测时抽取答案、比较答案是否正确。
- `agent_core/math_types.py`：多个模块共用的数据结构，比如结构化解题结果。

队友如果负责“数学基础部件”或“规则求解器”，主要会改这里。

## tools/evaluation：本地评测和实验脚本

- `tools/evaluation/eval_sample.py`：评测某个输出目录的正确率。
- `tools/evaluation/build_ledger.py`：生成逐题账本和错题分析报告。
- `tools/evaluation/ablation_eval.py`：对比多组实验结果。
- `tools/evaluation/compare_runs.py`：逐题对比两次运行结果。
- `tools/evaluation/benchmark_router.py`：测试题目分类器准不准。
- `tools/evaluation/benchmark_rules.py`：测试规则求解层的命中率和正确率。

这些脚本不属于正式评测入口，主要给我们自己开发和复盘用。

## 数据、文档和实验产物

- `sample_data/`：官方样例数据。
- `data/`：我们自己的测试数据、候选题和数据说明。
- `experiments/outputs/`：历史本地运行输出，用来做实验对比。
- `docs/guides/`：学习、协作、队长管理和研发流程文档。
- `docs/issues/`：任务拆分、队友分工和 issue 模板。
- `reports/`：架构评审、实验报告、错题分析等研究材料。
- `reports/presentations/`：PPT、汇报材料等展示文件。
