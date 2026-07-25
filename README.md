# Challenge-Cup-2026

这是一个面向数学题自动求解的智能体项目。当前主线以 `DRT-Math` 作为在线求解流程，核心链路是：

题目输入 -> 题意解析 -> 能力路由 -> 上下文装配 -> 推理与工具调用 -> 验证与修复 -> 最终答案编排。

## 入口文件

- `user_agent.py`：比赛统一入口，负责选择算法并返回 `ReasoningAgent`
- `main.py`：本地批量运行入口，模拟外部评测系统
- `llm_client.py`：根目录唯一 LLM Client
- `requirements.txt`：依赖列表

## 当前项目结构

### `math_agent/`
在线主实现包。

- `agent_algorithms/`
  - `baseline/`：基线算法
  - `drt_math/`：主算法 DRT-Math
    - `solver.py`：算法执行器，负责组装配置、初始化状态、启动工作流
    - `workflow.py`：流程拓扑定义，只管节点和边
    - `nodes/`：流程节点实现
      - `extract.py`：题意抽取节点
      - `route.py`：能力路由节点
      - `context.py`：规则上下文装配节点
      - `reason.py`：推理与动作生成节点
      - `verify.py`：候选答案评分与验证节点
      - `recover.py`：修复、重路由与控制分支节点
      - `rule_solve.py`：确定性规则直解节点
      - `finalize.py`：最终答案编排节点
    - `extraction/`、`routing/`、`reasoning/`、`policies/`、`verification/`、`answering/`：按职责拆分的子模块
- `answering/`：答案抽取、修复、编排与规范化
- `common/`：通用工具和基础异常
- `knowledge/`
  - `taxonomy/`：能力分类与路由分类体系
  - `skills/`：Skill 注册与知识卡片
- `mathmcp/`：MathMCP 协议、状态、证据、动作校验、工具执行与事件日志
- `math_tools/`：数学工具实现与目录
- `rule_tools/`：确定性规则工具
- `schemas/`：全系统公共数据契约
- `verification/`：确定性验证器

### 其他目录

- `data/`：题目数据、知识数据、样例数据与 schema
- `docs/`：架构、流程、汇报和说明文档
- `experiments/`：实验分支与尝试内容
- `output/`、`outputs/`：运行结果
- `reports/`：汇报材料、PDF 和展示文件
- `scripts/`：脚本工具
- `tests/`：测试用例
- `tools/`：离线分析、评测、题目流水线与覆盖率工具

## 运行方式

本地批量测试：

```powershell
python main.py --input_file data\sample_data\dev.jsonl --output_dir outputs\local_run
```

运行测试：

```powershell
python -m pytest tests -q
```

## 环境配置

在根目录创建 `.env`，至少配置：

```text
INTERN_API_KEY=你的密钥
```

`.env` 已加入忽略规则，不要提交到仓库。

## 说明

- `user_agent.py` 是比赛要求的统一装配入口，外部接口保持稳定
- `main.py` 只模拟外部测试系统，不承载核心算法
- 核心求解流程由 `ReasoningAgent.solve()` 统一调度
- `workflow.py` 只定义流程图，节点实现放在 `nodes/`

