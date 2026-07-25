# Challenge-Cup-2026 项目长期笔记

## 项目概览
数学推理智能体评测系统。核心是 ReasoningAgent.solve()，通过路由分类→规则求解→大模型推理→验证→答案抽取的流程解题。

## 关键目录
- agent_core/：解题核心（router_taxonomy 路由分类、rule_solvers 规则求解、answer_check 答案校验）
- math_tools/：各数学子领域算法工具
- tools/evaluation/：评测工具（build_ledger 逐题账本、eval_sample 评测、benchmark_rules、compare_runs）
- tools/problem_pipeline/：离线题目研发工具（2026-07-19 新增）
- data/math_kb_203.jsonl：微信题库 203 题（2026-07-22 导入，idx 300-502）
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

## route_mismatch 闭环完成（2026-07-22）
- route_mismatch 从 12 降到 0，完整闭环
- 修复历程：12→6(round-1采纳 discrete_math/OR)→5(probe 222 整数规划)→4(probe 225 域→域论)→0(本轮4条)
- 本轮 4 条根因及修法：210 PDE `偏微分方程|偏微分`长词优先、211 ODE加`摄动|perturbation`、213 FA加`Heine-Borel`、215 calculus加`勒贝格测度|Lebesgue`
- 关键诊断模式：classify_subject 的 subfield 回退路径（subject全0→classify_subfield）是误路由主根因，优先在 subject 层加精确词短路回退
- commit 84a29ce

## 已知坑
- build_ledger.build_row 用 item.subject 直接比较，中文 subject（如"复分析"）vs 英文 meta_route.subject（如"complex_analysis"）会误报 route_or_subject_mismatch。problem_pipeline 的 error_detector 已自行用 normalize_problem_type 归一化解决。
- math_kb_203.jsonl 路由匹配率仅 26.1%（53/203），因题面简短无关键词大量落 general——路由器 patterns 需针对此批题风格做增量增强，否则评测依赖 LLM fallback。
- Excel 列名不一致坑：Part 1&3 的"分类线索"列才是题目、"题目"列是答案（列名反了），Part 2 正常。Python falsy bug（int 0→空串）已修复。

## 环境约束（跨会话，重要）
- **本 WorkBuddy 沙箱无法向 GitHub 鉴权**：无 `gh` CLI、无 `GH_TOKEN`/`GITHUB_TOKEN`、GCM(credential.helper) 在非交互终端无法弹窗 → 任何 `git push`/`git fetch`/`git ls-remote` 对私有远程必 401/128 失败。需要 push 时直接交回用户在其已认证终端执行，不要在沙箱里反复重试空耗。
- `Weijun-Sun/Challenge-Cup-2026` 是**私有仓库**（GitHub API 未认证返回 404）。
- 沙箱里的 `origin/<branch>` 远程跟踪分支是**陈旧本地缓存**，在 fetch 失败前提下不可信；判远程文件存在性用 `git ls-tree <ref> -- <path>` 或公网 `raw.githubusercontent.com` URL，**不要用 `git ls-files <ref>`**（它查的是本地索引不是远程树）。
- 本地仓库路径 `C:/Users/menghao/Documents/GitHub/Challenge-Cup-2026` 是用户真实机器目录（非临时沙箱），所以 `git commit` 有效、只有 push 受阻。

## 获取结果的方式
1. 解题结果：python main.py --input_file data/dev_extra.jsonl --output_dir outputs/dev_run
2. 正确率：python tools/evaluation/eval_sample.py --input_file ... --output_dir ... --show_correct
3. 逐题账本+错误报告：python tools/evaluation/build_ledger.py --input_file ... --output_dir ... --ledger_out ... --markdown_out ... --summary_out ...
