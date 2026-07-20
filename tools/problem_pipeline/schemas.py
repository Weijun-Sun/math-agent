"""全部数据结构定义和常量枚举。

定义 12 类确认错误 + 1 类疑似错误的枚举、failure_stage 枚举、
trace step 枚举、粗归因到细归因映射表，以及所有核心 dataclass。
每个 dataclass 提供 to_dict() / from_dict() 便于 JSONL 序列化。
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


# ============================================================
# 常量枚举
# ============================================================

# 12 类确认错误（按优先级链顺序排列）
CONFIRMED_ERROR_TYPES: list[str] = [
    "runtime_error",           # 1 — 运行时异常
    "data_error",              # 2 — 数据质量问题
    "route_error",             # 3 — 大类路由错误
    "subfield_error",          # 4 — 子领域路由错误
    "rule_missing",            # 5 — 缺少规则定义
    "rule_not_triggered",      # 6 — 规则未触发
    "rule_error",              # 7 — 规则计算错误
    "parse_error",             # 8 — 题目解析失败
    "extract_error",           # 9 — 答案抽取失败
    "format_error",            # 10 — 答案格式差异
    "verify_error",            # 11 — 验证器判断错误
    "model_reasoning_error",    # 12 — LLM 推理错误（兜底）
]

# 疑似错误（无标准答案场景）
SUSPECTED_ERROR_TYPE: str = "suspected_error"

# 全部错误类型
ALL_ERROR_TYPES: list[str] = CONFIRMED_ERROR_TYPES + [SUSPECTED_ERROR_TYPE]

# failure_stage 枚举
FAILURE_STAGES: list[str] = [
    "data", "route", "rule", "model",
    "verify", "extract", "format", "runtime",
]

# trace step 枚举（来自 user_agent.py）
TRACE_STEPS: list[str] = [
    "extract_agent", "meta_route", "route_agent", "rule_agent",
    "rule_solver", "policy_call_*", "verifier_call_*",
    "select_final_response", "verification_failed", "route_adjust", "finalize",
]

# 粗归因 → 细归因映射（infer_failure_type 结果 → 我们的 12 类）
COARSE_TO_FINE: dict[str, list[str]] = {
    "missing_output":           ["data_error"],
    "runtime_error":            ["runtime_error"],
    "rule_error":               ["rule_error"],
    "route_or_subject_mismatch": ["route_error", "subfield_error"],
    "answer_mismatch":          ["extract_error", "format_error", "model_reasoning_error"],
    "model_or_verify_error":     ["parse_error", "model_reasoning_error", "verify_error",
                                  "rule_missing", "rule_not_triggered"],
}

# 候选规则状态（固定，永不自动采纳）
RULE_STATUS: str = "needs_review"


# ============================================================
# 核心 dataclass
# ============================================================

@dataclass
class ProblemRecord:
    """题目记录（collect 产出）。"""

    id: str
    problem: str
    answer: str
    subject: str
    subfield: str
    difficulty: str
    tags: list[str]
    source: dict[str, str]
    content_hash: str
    verification_status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProblemRecord":
        return cls(
            id=data.get("id", ""),
            problem=data.get("problem", ""),
            answer=data.get("answer", ""),
            subject=data.get("subject", "unknown"),
            subfield=data.get("subfield", "general"),
            difficulty=data.get("difficulty", "medium"),
            tags=list(data.get("tags", [])),
            source=dict(data.get("source", {})),
            content_hash=data.get("content_hash", ""),
            verification_status=data.get("verification_status", "unverified"),
        )


@dataclass
class ErrorCase:
    """错误记录（analyze 产出）。"""

    problem_id: str
    expected: str
    prediction: str
    subject: str
    subfield: str
    route_subject: str
    route_subfield: str
    rule_name: str
    failure_stage: str
    failure_type: str
    failure_reason: str
    evidence: dict[str, Any]
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ErrorCase":
        return cls(
            problem_id=data.get("problem_id", ""),
            expected=data.get("expected", ""),
            prediction=data.get("prediction", ""),
            subject=data.get("subject", "unknown"),
            subfield=data.get("subfield", "general"),
            route_subject=data.get("route_subject", ""),
            route_subfield=data.get("route_subfield", ""),
            rule_name=data.get("rule_name", ""),
            failure_stage=data.get("failure_stage", ""),
            failure_type=data.get("failure_type", ""),
            failure_reason=data.get("failure_reason", ""),
            evidence=dict(data.get("evidence", {})),
            confidence=float(data.get("confidence", 0.0)),
        )


@dataclass
class CorrectCase:
    """正确案例（analyze 产出，供 rule_miner 找反例、analogy 检索）。"""

    problem_id: str
    problem: str
    subject: str
    subfield: str
    route_subject: str
    route_subfield: str
    answer: str
    rule_name: str
    content_hash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CorrectCase":
        return cls(
            problem_id=data.get("problem_id", ""),
            problem=data.get("problem", ""),
            subject=data.get("subject", "unknown"),
            subfield=data.get("subfield", "general"),
            route_subject=data.get("route_subject", ""),
            route_subfield=data.get("route_subfield", ""),
            answer=data.get("answer", ""),
            rule_name=data.get("rule_name", ""),
            content_hash=data.get("content_hash", ""),
        )


@dataclass
class SuspectedError:
    """疑似错误（无标准答案场景）。"""

    problem_id: str
    confidence: float
    detection_methods: list[str]
    evidence: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SuspectedError":
        return cls(
            problem_id=data.get("problem_id", ""),
            confidence=float(data.get("confidence", 0.0)),
            detection_methods=list(data.get("detection_methods", [])),
            evidence=dict(data.get("evidence", {})),
        )


@dataclass
class RouteMismatch:
    """路由误匹配信号（analyze 产出，独立于 ErrorCase/SuspectedError）。

    专门捕捉「答案正确但 router 误路由」的盲区：classify_error 在答案正确时
    直接 return None，导致这类题永远不进入 route_error 检查。本结构独立记录
    该信号，供 rule_miner 聚合成 router 改进候选规则。
    """

    problem_id: str
    subject: str                 # 原始输入 subject
    expected_subject: str        # normalize_subject 归一化后的期望 subject
    route_subject: str           # router 实际路由到的 subject
    route_subfield: str
    problem: str                 # 题面文本
    expected: str                # 标准答案
    prediction: str              # 系统答案
    severity: str                # "high"（已知真实 subject）| "low"（expected 为 general）
    failure_type: str            # 常量 "route_mismatch"
    evidence: dict[str, Any]
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RouteMismatch":
        return cls(
            problem_id=data.get("problem_id", ""),
            subject=data.get("subject", ""),
            expected_subject=data.get("expected_subject", ""),
            route_subject=data.get("route_subject", ""),
            route_subfield=data.get("route_subfield", ""),
            problem=data.get("problem", ""),
            expected=data.get("expected", ""),
            prediction=data.get("prediction", ""),
            severity=data.get("severity", "low"),
            failure_type=data.get("failure_type", "route_mismatch"),
            evidence=dict(data.get("evidence", {})),
            confidence=float(data.get("confidence", 0.0)),
        )


@dataclass
class RuleCandidate:
    """候选规则（mine-rules 产出）。"""

    rule_id: str
    scope: str
    failure_type: str
    trigger: str
    proposed_action: dict[str, str]
    supporting_cases: list[str]
    counterexamples: list[str]
    support: int
    confidence: float
    status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RuleCandidate":
        return cls(
            rule_id=data.get("rule_id", ""),
            scope=data.get("scope", ""),
            failure_type=data.get("failure_type", ""),
            trigger=data.get("trigger", ""),
            proposed_action=dict(data.get("proposed_action", {})),
            supporting_cases=list(data.get("supporting_cases", [])),
            counterexamples=list(data.get("counterexamples", [])),
            support=int(data.get("support", 0)),
            confidence=float(data.get("confidence", 0.0)),
            status=data.get("status", RULE_STATUS),
        )


@dataclass
class Cluster:
    """错误聚类。"""

    cluster_id: str
    subfield: str
    failure_type: str
    members: list[str]
    member_count: int
    common_features: dict[str, Any]
    fingerprint_hash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Cluster":
        return cls(
            cluster_id=data.get("cluster_id", ""),
            subfield=data.get("subfield", ""),
            failure_type=data.get("failure_type", ""),
            members=list(data.get("members", [])),
            member_count=int(data.get("member_count", 0)),
            common_features=dict(data.get("common_features", {})),
            fingerprint_hash=data.get("fingerprint_hash", ""),
        )


@dataclass
class ProblemFingerprint:
    """题目指纹。"""

    subfield: str
    math_operations: list[str]
    expression_structure: list[str]
    target_format: str
    key_constraints: list[str]
    content_hash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProblemFingerprint":
        return cls(
            subfield=data.get("subfield", "general"),
            math_operations=list(data.get("math_operations", [])),
            expression_structure=list(data.get("expression_structure", [])),
            target_format=data.get("target_format", "auto"),
            key_constraints=list(data.get("key_constraints", [])),
            content_hash=data.get("content_hash", ""),
        )


@dataclass
class ErrorFingerprint:
    """错误指纹。"""

    failure_stage: str
    failure_type: str
    route_subfield: str
    rule_name: str
    error_signature: str
    missing_knowledge: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ErrorFingerprint":
        return cls(
            failure_stage=data.get("failure_stage", ""),
            failure_type=data.get("failure_type", ""),
            route_subfield=data.get("route_subfield", ""),
            rule_name=data.get("rule_name", ""),
            error_signature=data.get("error_signature", ""),
            missing_knowledge=data.get("missing_knowledge", ""),
        )


@dataclass
class AnalogyResult:
    """类比检索结果。"""

    query_problem_id: str
    matched_problem_id: str
    similarity: float
    shared_pattern: list[str]
    historical_fix: str
    case_type: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AnalogyResult":
        return cls(
            query_problem_id=data.get("query_problem_id", ""),
            matched_problem_id=data.get("matched_problem_id", ""),
            similarity=float(data.get("similarity", 0.0)),
            shared_pattern=list(data.get("shared_pattern", [])),
            historical_fix=data.get("historical_fix", ""),
            case_type=data.get("case_type", ""),
        )
