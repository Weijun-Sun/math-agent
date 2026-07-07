# 团队轻量协作方案

这份方案适合 2-5 人参加本项目比赛使用。目标是：分工清楚、代码不乱、实验可追踪、提交前能稳定复现结果。

## 1. 工具选择

推荐使用：

```text
代码仓库：GitHub
任务管理：GitHub Projects
任务讨论：GitHub Issues
代码合并：Pull Request
日常沟通：微信群 / 飞书群
文档沉淀：仓库 Markdown / 飞书文档
本地 Git：VS Code Git 面板 + GitHub Desktop + 命令行
自动检查：GitHub Actions
```

不建议一开始使用 Jira、企业级 DevOps 平台或复杂 Scrum 工具。这个项目更需要快速迭代和稳定评测。

## 2. 团队分工

建议按模块分工，而不是所有人一起改同一个文件。

```text
负责人 A：智能体主逻辑
主要文件：user_agent.py
任务：prompt、多候选、verifier、FINAL_ANSWER 抽取

负责人 B：评测与实验
主要文件：tools/evaluation/eval_sample.py、sample_outputs*/
任务：本地评测、按题型统计、自测集、实验记录

负责人 C：数学规则工具
主要文件：user_agent.py 或新增 tools/
任务：复分析、线代、数论、组合、微积分规则求解

负责人 D：项目管理与提交
主要文件：README.md、LEARNING_GUIDE.md、requirements.txt
任务：Issue、PR、提交检查、最终打包
```

如果只有 2-3 人，可以合并职责：

```text
1 人负责 Agent
1 人负责评测和数据
1 人负责数学规则和提交
```

## 3. Git 分支规则

主分支只放稳定代码：

```text
main：稳定分支，随时能跑 sample
feature/*：功能开发分支
fix/*：修 bug 分支
experiment/*：实验分支
```

分支命名示例：

```text
feature/residue-solver
feature/subject-eval
feature/candidate-voting
fix/final-answer-extract
experiment/prompt-v3
```

不要直接往 `main` 推代码。所有改动通过 Pull Request 合并。

## 4. 标准开发流程

每个任务按这个流程走：

```text
1. 在 GitHub Issues 创建任务
2. 从 main 新建分支
3. 本地修改代码
4. 本地跑验证命令
5. 提交 commit
6. push 到 GitHub
7. 创建 Pull Request
8. 队友 review
9. 通过后合并到 main
10. 更新 Project 看板状态
```

本地开发命令示例：

```bash
git checkout main
git pull
git checkout -b feature/residue-solver

# 修改代码后
.venv310/bin/python -m py_compile user_agent.py tools/evaluation/eval_sample.py llm_client.py main.py
.venv310/bin/python tools/evaluation/eval_sample.py --input_file sample_data/dev.jsonl --output_dir sample_outputs_v9 --show_correct

git status
git add user_agent.py
git commit -m "Add residue solver rule"
git push -u origin feature/residue-solver
```

## 5. GitHub Projects 看板

看板只需要 4 列：

```text
Todo：准备做
In Progress：正在做
Review：等待 PR 检查
Done：已完成
```

每个 Issue 只放一个明确任务，避免一个 Issue 包含太多内容。

推荐第一批 Issue：

```text
#1 tools/evaluation/eval_sample.py 支持按 subject 汇总正确率
#2 新建 data/dev_extra.jsonl，加入 30 道自测题
#3 增加复分析简单留数规则
#4 增加答案一致性投票
#5 统计每道题模型调用次数和耗时
#6 整理提交前检查清单
```

## 6. Issue 模板

每个任务建议这样写：

````markdown
## 目标
说明这个任务要解决什么问题。

## 改动范围
- user_agent.py
- tools/evaluation/eval_sample.py
- data/dev_extra.jsonl

## 验收标准
- 能通过 py_compile
- sample_data/dev.jsonl 评测不低于 3/3
- 新功能有可观察输出

## 验证命令
```bash
.venv310/bin/python -m py_compile user_agent.py tools/evaluation/eval_sample.py llm_client.py main.py
.venv310/bin/python tools/evaluation/eval_sample.py --input_file sample_data/dev.jsonl --output_dir sample_outputs_v9 --show_correct
```
````

## 7. Pull Request 模板

PR 描述建议这样写：

````markdown
## 改动内容
- 增加 xxx
- 修复 xxx

## 为什么改
说明这个改动对正确率、稳定性或可维护性的帮助。

## 验证结果
```text
py_compile: passed
sample eval: 3/3
```

## 风险
- 是否影响 user_agent.py 主流程
- 是否增加 API 调用次数
- 是否依赖本地路径或本地文件
````

## 8. Commit 规范

Commit 信息短一点，但要说清楚。

推荐格式：

```text
Add subject accuracy summary
Fix final answer extraction for boxed fractions
Add simple residue solver
Update learning guide
```

不推荐：

```text
update
fix
改了一下
final
final2
```

## 9. 每次合并前必须检查

PR 合并前至少跑：

```bash
.venv310/bin/python -m py_compile user_agent.py tools/evaluation/eval_sample.py llm_client.py main.py
.venv310/bin/python tools/evaluation/eval_sample.py --input_file sample_data/dev.jsonl --output_dir sample_outputs_v9 --show_correct
```

要求：

```text
代码能编译
样例不能退化
final_response 必须是短答案
不能把 API key 写进代码
不能依赖本机绝对路径
不能读取 sample answer 来作弊
```

## 10. 实验记录

建议新增一个 `EXPERIMENT_LOG.md`，记录每次重要实验：

````markdown
# 实验记录

| 版本 | 改动 | sample | 自测集 | 平均耗时 | 备注 |
| --- | --- | --- | --- | --- | --- |
| v9 | FINAL_ANSWER 抽取 + 窄规则 | 3/3 | 待测 | - | 当前稳定版 |
| v10 | 加复分析留数规则 | 3/3 | - | - | 待验证 |
````

这个表很重要。否则后面会不知道哪个改动真的提分。

## 11. API Key 管理

API key 只放本地环境变量，不写进仓库。

正确方式：

```bash
export INTERN_API_KEY="你的 key"
```

错误方式：

```python
INTERN_API_KEY = "your_api_key_here"
```

如果不小心提交了 key：

```text
1. 立刻删除代码里的 key
2. 重新生成/更换 key
3. 检查 git 历史是否泄露
4. 通知队友更新本地环境变量
```

## 12. 每周节奏

比赛项目可以按小周期推进：

```text
每天：
- 每人同步今天做什么、卡在哪里
- main 分支保持可运行

每 2-3 天：
- 合并一批稳定 PR
- 跑一次 sample 和自测集
- 更新实验记录

提交前 2 天：
- 停止大改 user_agent.py
- 只修 bug 和格式问题
- 清理无关文件
- 做最终提交演练
```

## 13. 当前项目建议的下一批任务

按优先级排序：

```text
P0：保护 main 分支，所有代码走 PR
P0：建立 GitHub Project 看板
P0：把当前 sample_outputs_v9 作为稳定基线
P1：新增 data/dev_extra.jsonl 自测集
P1：tools/evaluation/eval_sample.py 增加按 subject 统计
P1：user_agent.py 增加复分析留数规则
P2：多候选答案一致性投票
P2：统计 API 调用次数和耗时
P2：建立 EXPERIMENT_LOG.md
```

## 14. 最小可执行版本

如果今天就要开始团队协作，只做这 5 件事：

```text
1. GitHub 建仓库
2. main 分支放当前稳定代码
3. 建 GitHub Project 四列表
4. 把下一批任务拆成 Issues
5. 所有人通过 feature 分支 + PR 合代码
```

记住一个原则：

```text
main 永远能跑，实验必须可追踪，提交前结果必须可复现。
```
