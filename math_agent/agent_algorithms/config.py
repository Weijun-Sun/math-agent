# Intern 配置模块：集中定义推理轮数、采样次数、工具预算和阶段开关。
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AgentConfig:
    policy_sample_times: int = 3
    policy_temperature: float = 0.6
    planner_temperature: float = 0.2
    max_tokens: int = 4096
    max_reasoning_rounds: int = 15
    # 传输重试与数学推理轮次分别计数；超时不得消耗使用返回证据所需的预算。
    max_model_request_failures: int = 2
    # 只计算回滚及替换未验证计划后缀的次数。
    max_replans: int = 8
    # 图执行的紧急上限；数学停止条件仍由状态预算和无进展规则控制。
    graph_recursion_limit: int = 200
    # 空值表示检查点只保存在进程内存中；相对路径会启用 JSONL 检查点，支持本地崩溃恢复。
    checkpoint_dir: str = ""
    checkpoint_retention: int = 128
    # 节点崩溃后最多从最近的本地检查点恢复一次。
    max_checkpoint_recovery_attempts: int = 1
    # 可选的跨运行记忆目录；空值表示只保存在内存中。
    memory_dir: str = ""
    reason_max_tokens: int = 4096
    # 控制器只选择动作；较长的数学工作交给局部助手和专用工具。
    reason_thinking_mode: bool = False
    planner_max_tokens: int = 4096
    # 只有规划器响应为空或格式错误时才进行第二次尝试。
    planner_max_attempts: int = 2
    # 优先使用短滚动计划，同时允许中等复杂题目一次表达完整可执行路线。
    planner_max_steps: int = 8
    planner_thinking_mode: bool = False
    # 覆盖优先规划：LLM 审查器不在活动链路中；系统接纳非空可解析计划，稍后验证数学内容。
    enable_plan_critic: bool = False
    plan_critic_max_tokens: int = 2048
    plan_critic_temperature: float = 0.0
    plan_critic_thinking_mode: bool = False
    enable_planning: bool = True
    # 早期消融配置：使用固定的模型辅助能力集，省去独立的领域和工具路由阶段。
    enable_routing: bool = False
    # Skill 路由通过窄职责 LLM 从紧凑的 Skill 元数据中选择。
    enable_skill_routing: bool = True
    skill_router_use_llm: bool = False
    skill_router_max_tokens: int = 512
    skill_router_temperature: float = 0.0
    skill_router_retrieval_top_k: int = 10
    skill_router_selection_top_k: int = 1
    helper_max_tokens: int = 50000
    code_agent_max_tokens: int = 10000
    code_agent_timeout: float = 30.0
    extractor_max_tokens: int = 1024
    # 题意抽取使用快速模式单次完成，避免分类阶段重复占用整题时间。
    extractor_max_attempts: int = 1
    enable_answer_formatter: bool = True
    enable_recover: bool = False
    answer_formatter_max_tokens: int = 2048
    answer_formatter_thinking_mode: bool = False
    max_conversation_chars: int = 256 * 1024
    # -1 关闭单步骤工具配额；重复抑制、停滞检测和总推理限制仍负责保证收敛。
    max_step_tool_calls: int = -1
    max_step_independent_methods: int = 1
    max_stagnant_rounds: int = 2

__all__ = ["AgentConfig"]
