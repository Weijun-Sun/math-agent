# Challenge-Cup-2026 项目长期笔记

## 项目概览
数学推理智能体评测系统。核心是 ReasoningAgent.solve()，通过路由分类→规则求解→大模型推理→验证→答案抽取的流程解题。

## 关键目录
- agent_core/：解题核心（router_taxonomy 路由分类、rule_solvers 规则求解、answer_check 答案校验）
- math_tools/：各数学子领域算法工具
- tools/evaluation/：评测工具（build_ledger 逐题账本、eval_sample 评测、benchmark_rules、compare_runs）
- tools/problem_pipeline/：离线题目研发工具（2026-07-19 新增）
- main.py：解题入口
- user_agent.py：对外评测接口 ReasoningAgent.solve()
- tests/：problem_pipeline 的测试文件

## 解题系统调用链
ReasoningAgent.solve() → _route_problem() → _try_rule_solve() → rule_solvers.solve_by_rules() → _solve_one_rule() → 具体算法/math_tools

新增某一类题目的算法处理器需改三处：
1. router_taxonomy.py 的 SubfieldSpec 配置 rule_priority
2. rule_solvers.py 的 RULE_SOLVER_REGISTRY 登记（status="implemented"）
3. rule_solvers.py 的 _solve_one_rule() 内 solvers 映射注册可调用函数（最关键）
算法本体放 math_tools/*_tools.py，函数签名 problem: str -> str | None

## problem_pipeline 工具（2026-07-19 新增）
独立的离线题目研发工具，通过标准 SOP 实现。
- 位置：tools/problem_pipeline/
- CLI：python -m tools.problem_pipeline {collect|analyze|mine-rules|retrieve}
- 功能：题目采集→清洗去重→12类错误识别→聚类→候选规则挖掘→类比检索
- 约束：候选规则只生成建议（status=needs_review），绝不自动改 router_taxonomy.py/rule_solvers.py
- 测试：tests/ 目录，147 passed
- 文档：docs/problem_pipeline_prd.md + docs/problem_pipeline_design.md

## 运行环境
- Python：C:\Users\menghao\.workbuddy\binaries\python\versions\3.13.12\python.exe
- 依赖：requirements.txt（含 sympy）
- 大模型：需配置 INTERN_API_KEY 环境变量

## 已知坑
- build_ledger.build_row 用 item.subject 直接比较，中文 subject（如"复分析"）vs 英文 meta_route.subject（如"complex_analysis"）会误报 route_or_subject_mismatch。problem_pipeline 的 error_detector 已自行用 normalize_problem_type 归一化解决。

## 获取结果的方式
1. 解题结果：python main.py --input_file data/dev_extra.jsonl --output_dir outputs/dev_run
2. 正确率：python tools/evaluation/eval_sample.py --input_file ... --output_dir ... --show_correct
3. 逐题账本+错误报告：python tools/evaluation/build_ledger.py --input_file ... --output_dir ... --ledger_out ... --markdown_out ... --summary_out ...
