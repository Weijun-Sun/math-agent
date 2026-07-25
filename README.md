# Challenge-Cup-2026

这是一个面向数学题求解的智能体项目。当前核心方向是 DRT-Math：动态路由与工具增强的数学推理框架。

## 快速入口

- `main.py`：本地批量运行入口，读取 JSONL 题目并写出结果。
- `user_agent.py`：比赛要求保留在根目录的核心智能体入口，包含 `ReasoningAgent`。
- `llm_client.py`：大模型 API 客户端，支持从本地 `.env` 读取配置。
- `requirements.txt`：运行依赖。

根目录尽量只放比赛入口和项目级配置。我们自己的代码、工具、文档和实验产物放到对应目录。

## 核心目录

- `agent_core/`：智能体核心能力，包括能力路由、规则工具、答案检查、结构化结果类型和工具调度器。
- `math_tools/`：数学基础工具库，只实现确定性公式和基础计算，不写完整题目逻辑链。
- `tools/`：离线评测、错题归因、题目管线和路由覆盖率分析脚本。
- `tests/`：自动化测试。
- `data/`：样例题、候选题、知识数据、错题数据和 schema。
- `sample_data/`：官方样例输入。
- `docs/`：项目设计、协作说明、结构说明、图和会议资料。
- `reports/`：研究报告、阶段总结、PDF 和展示材料。
- `experiments/`：历史实验输出和对比产物。
- `scripts/`：辅助脚本。

## 当前解题框架

当前线上流程是：

```text
题意解析
→ 能力调度型路由
→ LLM 生成解题方案
→ 按需调用 Math Tools 或规则工具
→ 工具结果反馈给 LLM
→ 生成候选答案
→ 多层校验
→ 规范化输出
```

旧的 `rule_solvers.py` 不再作为“命中后直接返回”的主流程分支，而是作为 `MathToolDispatcher` 中的高置信度确定性工具，供数学推理智能体按需调用。

## 常用命令

```powershell
python -m pytest tests -q
python tools\evaluation\benchmark_rules.py
python main.py --input_file sample_data\dev.jsonl --output_dir outputs\api_smoke_test
```

## 配置 API

本地开发可在根目录创建 `.env`：

```text
INTERN_API_KEY=你的密钥
```

`.env` 已加入忽略规则，不要提交密钥。

更多目录说明见 `docs/guides/PROJECT_STRUCTURE.md`。
