# Problem Pipeline 系统架构设计

> 架构师：高见远（software-architect）
> 输入：PRD `docs/problem_pipeline_prd.md`（产品经理许清楚）
> 仓库根目录：`C:\Users\menghao\Documents\GitHub\Challenge-Cup-2026`
> 日期：2026-07-18

---

## 目录

1. [实现方案 + 框架选型](#1-实现方案--框架选型)
2. [文件列表及相对路径](#2-文件列表及相对路径)
3. [数据结构和接口（类图）](#3-数据结构和接口类图)
4. [程序调用流程（时序图）](#4-程序调用流程时序图)
5. [任务列表](#5-任务列表)
6. [依赖包列表](#6-依赖包列表)
7. [共享知识（跨文件约定）](#7-共享知识跨文件约定)
8. [待明确事项](#8-待明确事项)

---

## 1. 实现方案 + 框架选型

### 1.1 技术挑战

| 挑战 | 解决方案 |
|------|---------|
| 把 `build_ledger.infer_failure_type` 的 5 类粗归因细分为 12 类 | 在 `infer_failure_type` 结果上叠加 trace 字段级判定，按优先级链逐一检查 |
| 题目/错误双指纹的构造与相似度计算 | 关键词正则 + `extract_agent` 的 `problem_type`/`possible_methods` 组合，sha256 指纹 hash |
| 聚类不上 sklearn | 分组（subfield → failure_type）+ 指纹 hash 聚类 + 高频特征统计 |
| 候选规则挖掘的完整流程 | 分组 → 聚类 → 统计高频特征 → 生成 trigger/proposed_action → 在 correct 题中找反例 → 算 confidence |
| 无标准答案时的疑似错误检测 | 规则求解结果 vs LLM 候选不一致 / verifier 约束未满足 / 多次采样不一致 |
| subject 中英文混用（样本数据用"复分析"，trace 内用 `complex_analysis`） | 统一通过 `router_taxonomy.normalize_problem_type()` 归一化后再比较 |

### 1.2 框架选型

- **纯 Python 标准库**：`argparse` / `json` / `hashlib` / `re` / `collections` / `dataclasses` / `typing` / `pathlib` / `sys`
- **复用现有模块**（只 import、不修改）：
  - `tools.evaluation.eval_sample`：`load_jsonl` / `load_output`
  - `tools.evaluation.build_ledger`：`trace_events` / `trace_content` / `trace_contents_prefix` / `infer_failure_type` / `build_row` / `summarize`
  - `agent_core.answer_check`：`answers_match` / `extract_answer` / `AnswerCheckResult`
  - `agent_core.rule_solvers`：`RULE_CATALOG` / `rule_priority_for_subject`
  - `agent_core.router_taxonomy`：`SUBFIELD_SPECS` / `SubfieldSpec` / `get_subfield_spec` / `normalize_problem_type` / `normalize_subfield` / `classify_subfield` / `rule_priority_for_subfield`
- **不引入新依赖**：problem_pipeline 预期新增依赖为 **0**

### 1.3 整体分层

```
┌─────────────────────────────────────────────────────┐
│  CLI 层 (cli.py)                                     │
│  argparse 子命令：collect / analyze / mine-rules /    │
│  retrieve                                            │
├─────────────────────────────────────────────────────┤
│  业务模块层                                          │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐            │
│  │ error_   │ │ error_   │ │ analogy  │            │
│  │ detector │ │ cluster  │ │          │            │
│  └──────────┘ └──────────┘ └──────────┘            │
│  ┌──────────┐ ┌──────────┐ ┌──────────────────┐    │
│  │ rule_    │ │ report   │ │ collectors/      │    │
│  │ miner    │ │          │ │ jsonl_collector  │    │
│  └──────────┘ └──────────┘ └──────────────────┘    │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐            │
│  │ schemas  │ │ normalize│ │ validate │            │
│  └──────────┘ └──────────┘ └──────────┘            │
│  ┌──────────┐                                        │
│  │ dedupli- │                                        │
│  │ cate     │                                        │
│  └──────────┘                                        │
├─────────────────────────────────────────────────────┤
│  复用层 (不修改)                                      │
│  tools.evaluation.build_ledger / eval_sample         │
│  agent_core.answer_check / rule_solvers /            │
│  router_taxonomy                                     │
├─────────────────────────────────────────────────────┤
│  数据层                                              │
│  data/candidates/ → data/verified/ → data/knowledge/ │
└─────────────────────────────────────────────────────┘
```

### 1.4 数据流

```
外部 JSONL ──collect──→ data/candidates/imported.jsonl
                              │ 人工确认
                              ▼
                     data/verified/dev.jsonl
                              │
                     analyze  │ ──→ data/knowledge/error_cases.jsonl
                              │      data/knowledge/correct_cases.jsonl
                              │
                   mine-rules  │ ──→ data/knowledge/rule_candidates.jsonl
                              │
                     retrieve │ ──→ 控制台输出 top-k 类比案例
```

---

## 2. 文件列表及相对路径

所有新文件均在 `tools/problem_pipeline/` 下，测试在 `tests/` 下。

| 文件路径 | 职责 |
|---------|------|
| `tools/problem_pipeline/__init__.py` | 包标记，声明 `__all__` |
| `tools/problem_pipeline/cli.py` | CLI 入口，argparse 四子命令（collect/analyze/mine-rules/retrieve） |
| `tools/problem_pipeline/schemas.py` | 全部 dataclass 定义 + 常量枚举（错误类型、failure_stage、trace step） |
| `tools/problem_pipeline/normalize.py` | 文本归一化、subject/subfield 归一化、content_hash 计算、关键词提取 |
| `tools/problem_pipeline/deduplicate.py` | 按 content_hash 去重，返回 (unique, duplicates) |
| `tools/problem_pipeline/validate.py` | 字段校验（ProblemRecord / ErrorCase / RuleCandidate） |
| `tools/problem_pipeline/error_detector.py` | 核心：12 类错误分类 + suspected_error 检测 |
| `tools/problem_pipeline/error_cluster.py` | 聚类：分组 → 指纹 hash → 共同特征统计 |
| `tools/problem_pipeline/analogy.py` | 双指纹检索，优先级链打分，返回 top-k |
| `tools/problem_pipeline/rule_miner.py` | 候选规则挖掘：聚类 → 特征统计 → 生成 trigger → 找反例 → 算 confidence |
| `tools/problem_pipeline/report.py` | Markdown 汇总报告生成 |
| `tools/problem_pipeline/collectors/__init__.py` | collectors 包标记 |
| `tools/problem_pipeline/collectors/jsonl_collector.py` | 最小 JSONL 导入：读取 → 归一化 → 去重 → 校验 → 写出 |
| `tests/__init__.py` | 测试包标记 |
| `tests/conftest.py` | 共享 fixtures：样本题目、样本 output+trace、临时目录 |
| `tests/test_schemas.py` | dataclass 创建、序列化、校验 |
| `tests/test_normalize.py` | content_hash、subject 归一化 |
| `tests/test_error_detector.py` | 12 类错误 + suspected_error 分类 |
| `tests/test_error_cluster.py` | 聚类逻辑 |
| `tests/test_analogy.py` | 检索优先级链 |
| `tests/test_rule_miner.py` | 规则挖掘 + 反例搜索 |
| `tests/test_cli.py` | 四命令端到端集成测试 |

---

## 3. 数据结构和接口（类图）

### 3.1 schemas.py 完整定义

```python
# ============================================================
# 常量枚举
# ============================================================

# 12 类确认错误 + 1 类疑似错误
CONFIRMED_ERROR_TYPES = [
    "data_error",           # 1
    "route_error",          # 2
    "subfield_error",       # 3
    "rule_missing",         # 4
    "rule_not_triggered",   # 5
    "rule_error",           # 6
    "parse_error",          # 7
    "model_reasoning_error",# 8
    "verify_error",         # 9
    "extract_error",        # 10
    "format_error",         # 11
    "runtime_error",        # 12
]
SUSPECTED_ERROR_TYPE = "suspected_error"
ALL_ERROR_TYPES = CONFIRMED_ERROR_TYPES + [SUSPECTED_ERROR_TYPE]

# failure_stage 枚举
FAILURE_STAGES = ["data", "route", "rule", "model", "verify", "extract", "format", "runtime"]

# trace step 枚举（来自 user_agent.py）
TRACE_STEPS = [
    "extract_agent", "meta_route", "route_agent", "rule_agent",
    "rule_solver", "policy_call_*", "verifier_call_*",
    "select_final_response", "verification_failed", "route_adjust", "finalize",
]

# 粗归因 → 细归因映射（infer_failure_type → 我们的 12 类）
COARSE_TO_FINE = {
    "missing_output":          ["data_error"],
    "runtime_error":           ["runtime_error"],
    "rule_error":              ["rule_error"],
    "route_or_subject_mismatch":["route_error", "subfield_error"],
    "answer_mismatch":         ["extract_error", "format_error", "model_reasoning_error"],
    "model_or_verify_error":   ["parse_error", "model_reasoning_error", "verify_error",
                                "rule_missing", "rule_not_triggered"],
}

# 候选规则状态
RULE_STATUS = "needs_review"  # 固定，永不自动采纳


# ============================================================
# 核心 dataclass
# ============================================================

@dataclass
class ProblemRecord:
    """题目记录（collect 产出）"""
    id: str                           # "{source}:{原编号}"
    problem: str                      # 题面文本
    answer: str                       # 标准答案
    subject: str                      # 归一化后的英文 subject ID
    subfield: str                     # 归一化后的英文 subfield ID
    difficulty: str                   # easy / medium / hard
    tags: list[str]                   # 细粒度标签
    source: dict[str, str]            # {name, url, license, collected_at}
    content_hash: str                 # sha256(归一化题面)[:16]
    verification_status: str          # verified / unverified


@dataclass
class ErrorCase:
    """错误记录（analyze 产出）"""
    problem_id: str                   # 题目 idx 或 id
    expected: str                     # 标准答案
    prediction: str                   # 系统输出/抽取的答案
    subject: str                      # 题目标注 subject（归一化）
    subfield: str                     # 题目标注 subfield（归一化或推断）
    route_subject: str                # meta_route.subject
    route_subfield: str               # meta_route.subfield
    rule_name: str                    # rule_solver.rule（无则空串）
    failure_stage: str               # data/route/rule/model/verify/extract/format/runtime
    failure_type: str                 # 12 类之一
    failure_reason: str               # 人类可读的归因说明
    evidence: dict                    # trace 证据
    confidence: float                 # 0~1


@dataclass
class CorrectCase:
    """正确案例（analyze 产出，供 rule_miner 找反例、analogy 找成功案例）"""
    problem_id: str
    problem: str                      # 题面文本（用于指纹和关键词）
    subject: str
    subfield: str
    route_subject: str
    route_subfield: str
    answer: str                       # 标准答案
    rule_name: str                    # 使用的规则名（无则空串）
    content_hash: str


@dataclass
class SuspectedError:
    """疑似错误（无标准答案场景）"""
    problem_id: str
    confidence: float                 # 0~1
    detection_methods: list[str]     # 触发了哪些检测手段
    evidence: dict


@dataclass
class RuleCandidate:
    """候选规则（mine-rules 产出）"""
    rule_id: str                      # "{subfield}_{failure_type}_{seq:03d}"
    scope: str                        # subfield
    failure_type: str                 # 对应的错误类型
    trigger: str                      # 可程序化判定的触发条件描述
    proposed_action: dict[str, str]   # {target_file, target_component}
    supporting_cases: list[str]      # 支持的 problem_id 列表
    counterexamples: list[str]       # 反例 problem_id 列表
    support: int                      # 支持案例数
    confidence: float                 # 0~1
    status: str                      # 固定 "needs_review"


@dataclass
class Cluster:
    """错误聚类"""
    cluster_id: str                   # "{subfield}_{failure_type}_{hash[:8]}"
    subfield: str
    failure_type: str
    members: list[str]               # member problem_ids
    member_count: int
    common_features: dict            # 共同特征摘要
    fingerprint_hash: str            # 聚类指纹 hash


@dataclass
class ProblemFingerprint:
    """题目指纹"""
    subfield: str
    math_operations: list[str]      # ["derivative", "integral", "eigenvalue", ...]
    expression_structure: list[str] # ["matrix", "polynomial", "fraction", ...]
    target_format: str               # "integer" / "number_or_expression" / ...
    key_constraints: list[str]      # 从 extract_agent.conditions 提取
    content_hash: str


@dataclass
class ErrorFingerprint:
    """错误指纹"""
    failure_stage: str
    failure_type: str
    route_subfield: str
    rule_name: str
    error_signature: str            # 报错签名或模型错误模式
    missing_knowledge: str           # 推断的缺失知识点


@dataclass
class AnalogyResult:
    """类比检索结果"""
    query_problem_id: str
    matched_problem_id: str
    similarity: float                # 0~1
    shared_pattern: list[str]        # 共同模式描述
    historical_fix: str              # 历史修复方案（成功案例的 rule_name 或错误案例的 failure_reason）
    case_type: str                   # "success" / "failure"
```

### 3.2 各模块公开函数签名

```python
# ============================================================
# normalize.py
# ============================================================
def compute_content_hash(problem_text: str) -> str
    """sha256(归一化题面)[:16]，归一化=去空白+小写"""

def normalize_subject(value: str) -> str
    """中英文 subject → 规范英文 ID，委托 router_taxonomy.normalize_problem_type"""

def normalize_subfield(value: str, subject: str | None = None) -> str
    """subfield 归一化，委托 router_taxonomy.normalize_subfield"""

def normalize_problem_text(text: str) -> str
    """去多余空白、统一标点，用于 hash 计算"""

def extract_math_keywords(text: str) -> list[str]
    """正则提取数学操作关键词（求导/积分/特征值/同余/行列式/...）"""

def extract_expression_structure(parsed: dict, text: str) -> list[str]
    """从 extract_agent.problem_type + possible_methods + 题面关键词推断表达式结构"""

def infer_missing_knowledge(failure_type: str, subfield: str, route_subfield: str) -> str
    """根据错误类型和子领域推断缺失的知识点"""


# ============================================================
# deduplicate.py
# ============================================================
def deduplicate_by_hash(records: list[dict]) -> tuple[list[dict], list[dict]]
    """返回 (unique_records, duplicate_records)"""


# ============================================================
# validate.py
# ============================================================
def validate_problem_record(record: dict) -> tuple[bool, list[str]]
    """校验 id/problem/answer/source 必填，返回 (is_valid, error_messages)"""

def validate_error_case(record: dict) -> tuple[bool, list[str]]
    """校验 ErrorCase 必填字段和枚举值合法性"""

def validate_rule_candidate(record: dict) -> tuple[bool, list[str]]
    """校验 RuleCandidate 必填字段和门槛条件"""


# ============================================================
# error_detector.py
# ============================================================
def detect_errors(items: list[dict], output_dir: Path) -> list[ErrorCase]
    """主入口：遍历 items，对每题分类错误类型，返回 ErrorCase 列表"""

def detect_suspected_errors(items: list[dict], output_dir: Path) -> list[SuspectedError]
    """无标准答案场景：检测疑似错误"""

def classify_error(item: dict, output: dict | None, trace: list[dict]) -> ErrorCase
    """单题错误分类核心逻辑，按 12 类优先级链逐一检查"""

def extract_correct_cases(items: list[dict], output_dir: Path) -> list[CorrectCase]
    """提取正确案例（status==correct），供 rule_miner 找反例和 analogy 检索"""

def _check_runtime_error(output: dict) -> ErrorCase | None
def _check_data_error(item: dict) -> ErrorCase | None
def _check_route_error(item: dict, trace: list[dict]) -> ErrorCase | None
def _check_subfield_error(item: dict, trace: list[dict]) -> ErrorCase | None
def _check_rule_missing(item: dict, trace: list[dict]) -> ErrorCase | None
def _check_rule_not_triggered(item: dict, trace: list[dict]) -> ErrorCase | None
def _check_rule_error(item: dict, trace: list[dict], check: AnswerCheckResult) -> ErrorCase | None
def _check_parse_error(item: dict, trace: list[dict]) -> ErrorCase | None
def _check_extract_error(item: dict, output: dict, check: AnswerCheckResult) -> ErrorCase | None
def _check_format_error(item: dict, check: AnswerCheckResult) -> ErrorCase | None
def _check_verify_error(item: dict, trace: list[dict], check: AnswerCheckResult) -> ErrorCase | None
def _check_model_reasoning_error(item: dict, trace: list[dict], check: AnswerCheckResult) -> ErrorCase | None
def _compute_confidence(failure_type: str, evidence: dict) -> float


# ============================================================
# error_cluster.py
# ============================================================
def cluster_errors(error_cases: list[ErrorCase]) -> list[Cluster]
    """主入口：按 subfield → failure_type → 指纹 hash 三级聚类"""

def compute_fingerprint_hash(error_case: ErrorCase, problem_text: str) -> str
    """计算单条 ErrorCase 的指纹 hash"""

def compute_common_features(members: list[ErrorCase]) -> dict
    """统计聚类成员的共同特征（交集关键词、共同 route_subfield 等）"""


# ============================================================
# analogy.py
# ============================================================
def retrieve_similar(
    query_problem_id: str,
    problem_text: str,
    error_cases: list[ErrorCase],
    correct_cases: list[CorrectCase],
    top_k: int = 5,
) -> list[AnalogyResult]
    """主入口：构造双指纹 → 优先级链打分 → 返回 top-k"""

def build_problem_fingerprint(problem_text: str, subfield: str, parsed: dict | None) -> ProblemFingerprint
def build_error_fingerprint(error_case: ErrorCase) -> ErrorFingerprint
def compute_similarity(
    query_pf: ProblemFingerprint, query_ef: ErrorFingerprint | None,
    target_pf: ProblemFingerprint, target_ef: ErrorFingerprint | None,
) -> float
    """优先级链打分（见 §7.4）"""


# ============================================================
# rule_miner.py
# ============================================================
def mine_rules(
    error_cases: list[ErrorCase],
    clusters: list[Cluster],
    correct_cases: list[CorrectCase],
) -> list[RuleCandidate]
    """主入口：对每个聚类挖掘候选规则"""

def generate_trigger(cluster: Cluster, members: list[ErrorCase]) -> str
    """从聚类共同特征生成触发条件描述"""

def generate_proposed_action(failure_type: str, cluster: Cluster) -> dict[str, str]
    """根据 failure_type 生成 target_file + target_component"""

def find_counterexamples(
    trigger_keywords: list[str],
    cluster_subfield: str,
    correct_cases: list[CorrectCase],
) -> list[str]
    """在正确案例中搜索匹配 trigger 的反例"""

def compute_rule_confidence(support: int, counterexample_count: int, trigger_quality: float) -> float
    """启发式置信度计算（见 §7.5）"""


# ============================================================
# report.py
# ============================================================
def generate_report(
    error_cases: list[ErrorCase],
    clusters: list[Cluster],
    rule_candidates: list[RuleCandidate],
    suspected_errors: list[SuspectedError] | None = None,
) -> str
    """生成 Markdown 汇总报告"""

def generate_error_distribution(error_cases: list[ErrorCase]) -> dict
def generate_subfield_error_rates(error_cases: list[ErrorCase]) -> dict
def generate_next_actions(rule_candidates: list[RuleCandidate]) -> list[str]


# ============================================================
# collectors/jsonl_collector.py
# ============================================================
def collect_jsonl(input_path: Path, output_path: Path) -> dict
    """读取外部 JSONL → 归一化 → 去重 → 校验 → 写出 imported.jsonl，返回统计摘要"""


# ============================================================
# cli.py
# ============================================================
def main() -> None
    """argparse 入口，分发到四个子命令"""

def cmd_collect(args: argparse.Namespace) -> None
def cmd_analyze(args: argparse.Namespace) -> None
def cmd_mine_rules(args: argparse.Namespace) -> None
def cmd_retrieve(args: argparse.Namespace) -> None
```

### 3.3 类图（Mermaid）

> 独立文件：`docs/class-diagram.mermaid`

```mermaid
classDiagram
    class ProblemRecord {
        +str id
        +str problem
        +str answer
        +str subject
        +str subfield
        +str difficulty
        +list~str~ tags
        +dict source
        +str content_hash
        +str verification_status
    }

    class ErrorCase {
        +str problem_id
        +str expected
        +str prediction
        +str subject
        +str subfield
        +str route_subject
        +str route_subfield
        +str rule_name
        +str failure_stage
        +str failure_type
        +str failure_reason
        +dict evidence
        +float confidence
    }

    class CorrectCase {
        +str problem_id
        +str problem
        +str subject
        +str subfield
        +str route_subject
        +str route_subfield
        +str answer
        +str rule_name
        +str content_hash
    }

    class SuspectedError {
        +str problem_id
        +float confidence
        +list~str~ detection_methods
        +dict evidence
    }

    class RuleCandidate {
        +str rule_id
        +str scope
        +str failure_type
        +str trigger
        +dict proposed_action
        +list~str~ supporting_cases
        +list~str~ counterexamples
        +int support
        +float confidence
        +str status
    }

    class Cluster {
        +str cluster_id
        +str subfield
        +str failure_type
        +list~str~ members
        +int member_count
        +dict common_features
        +str fingerprint_hash
    }

    class ProblemFingerprint {
        +str subfield
        +list~str~ math_operations
        +list~str~ expression_structure
        +str target_format
        +list~str~ key_constraints
        +str content_hash
    }

    class ErrorFingerprint {
        +str failure_stage
        +str failure_type
        +str route_subfield
        +str rule_name
        +str error_signature
        +str missing_knowledge
    }

    class AnalogyResult {
        +str query_problem_id
        +str matched_problem_id
        +float similarity
        +list~str~ shared_pattern
        +str historical_fix
        +str case_type
    }

    class ErrorDetector {
        +detect_errors(items, output_dir) list~ErrorCase~
        +detect_suspected_errors(items, output_dir) list~SuspectedError~
        +classify_error(item, output, trace) ErrorCase
        +extract_correct_cases(items, output_dir) list~CorrectCase~
    }

    class ErrorCluster {
        +cluster_errors(error_cases) list~Cluster~
        +compute_fingerprint_hash(error_case, problem_text) str
        +compute_common_features(members) dict
    }

    class Analogy {
        +retrieve_similar(query_id, text, errors, corrects, top_k) list~AnalogyResult~
        +build_problem_fingerprint(text, subfield, parsed) ProblemFingerprint
        +build_error_fingerprint(error_case) ErrorFingerprint
        +compute_similarity(q_pf, q_ef, t_pf, t_ef) float
    }

    class RuleMiner {
        +mine_rules(errors, clusters, corrects) list~RuleCandidate~
        +generate_trigger(cluster, members) str
        +find_counterexamples(keywords, subfield, corrects) list~str~
        +compute_rule_confidence(support, ce_count, quality) float
    }

    class Report {
        +generate_report(errors, clusters, rules, suspected) str
    }

    class JsonlCollector {
        +collect_jsonl(input_path, output_path) dict
    }

    class Cli {
        +main() void
        +cmd_collect(args) void
        +cmd_analyze(args) void
        +cmd_mine_rules(args) void
        +cmd_retrieve(args) void
    }

    %% 关系
    ErrorDetector ..> ErrorCase : "produces"
    ErrorDetector ..> CorrectCase : "produces"
    ErrorDetector ..> SuspectedError : "produces"
    ErrorCluster ..> ErrorCase : "consumes"
    ErrorCluster ..> Cluster : "produces"
    Analogy ..> ProblemFingerprint : "uses"
    Analogy ..> ErrorFingerprint : "uses"
    Analogy ..> AnalogyResult : "produces"
    Analogy ..> ErrorCase : "consumes"
    Analogy ..> CorrectCase : "consumes"
    RuleMiner ..> ErrorCase : "consumes"
    RuleMiner ..> Cluster : "consumes"
    RuleMiner ..> CorrectCase : "consumes (counterexamples)"
    RuleMiner ..> RuleCandidate : "produces"
    Report ..> ErrorCase : "consumes"
    Report ..> Cluster : "consumes"
    Report ..> RuleCandidate : "consumes"
    Cli ..> ErrorDetector : "calls"
    Cli ..> ErrorCluster : "calls"
    Cli ..> Analogy : "calls"
    Cli ..> RuleMiner : "calls"
    Cli ..> Report : "calls"
    Cli ..> JsonlCollector : "calls"
```

---

## 4. 程序调用流程（时序图）

> 独立文件：`docs/sequence-diagram.mermaid`

### 4.1 analyze 命令

```mermaid
sequenceDiagram
    participant CLI as cli.py
    participant ED as error_detector
    participant ES as eval_sample
    participant AC as answer_check
    participant BL as build_ledger
    participant RT as router_taxonomy

    CLI->>ES: load_jsonl(problems_path)
    ES-->>CLI: items[]

    loop 对每个 item
        CLI->>ED: classify_error(item, output, trace)
        CLI->>ES: load_output(output_dir, idx)
        ES-->>CLI: output (dict | None)

        alt output is None
            ED->>ED: _check_data_error(item) → data_error
        else output.status == "error"
            ED->>ED: _check_runtime_error(output) → runtime_error
        else output exists
            CLI->>BL: trace_events(output)
            BL-->>CLI: trace[]
            CLI->>BL: trace_content(trace, "meta_route")
            BL-->>CLI: {subject, subfield, rule_priority, ...}
            CLI->>BL: trace_content(trace, "extract_agent")
            BL-->>CLI: {problem_type, possible_methods, ...}
            CLI->>BL: trace_content(trace, "rule_solver")
            BL-->>CLI: {rule, answer, ...} | {}
            CLI->>BL: trace_contents_prefix(trace, "verifier_call_")
            BL-->>CLI: [{verdict, valid, issues, ...}]
            CLI->>BL: trace_content(trace, "select_final_response")
            BL-->>CLI: {answer, confidence_score, ...}
            CLI->>BL: trace_content(trace, "finalize")
            BL-->>CLI: {final_response, state_summary}

            CLI->>RT: normalize_problem_type(item["subject"])
            RT-->>CLI: normalized_subject

            CLI->>AC: answers_match(final_response, expected, options)
            AC-->>CLI: AnswerCheckResult

            ED->>ED: 按 12 类优先级链检查
            Note over ED: 1. data_error (answer 缺失)<br/>2. route_error (subject 不匹配)<br/>3. subfield_error (subfield 不匹配)<br/>4. rule_missing (rule_priority 空)<br/>5. rule_not_triggered (无 rule_solver)<br/>6. rule_error (rule_solver 错误)<br/>7. parse_error (problem_type=unknown)<br/>8. extract_error (答案在文本中)<br/>9. format_error (仅格式差异)<br/>10. verify_error (verifier 矛盾)<br/>11. model_reasoning_error (兜底)

            ED-->>CLI: ErrorCase
        end
    end

    CLI->>ED: extract_correct_cases(items, output_dir)
    ED-->>CLI: CorrectCase[]

    CLI->>CLI: write_jsonl(error_cases.jsonl)
    CLI->>CLI: write_jsonl(correct_cases.jsonl)
```

### 4.2 mine-rules 命令

```mermaid
sequenceDiagram
    participant CLI as cli.py
    participant EC as error_cluster
    participant RM as rule_miner
    participant BL as build_ledger

    CLI->>CLI: load_jsonl(error_cases.jsonl)
    CLI->>CLI: load_jsonl(correct_cases.jsonl)

    CLI->>EC: cluster_errors(error_cases)
    EC->>EC: 按 subfield 分组
    EC->>EC: 按 failure_type 二级分组
    EC->>EC: 计算每条 ErrorCase 指纹 hash
    EC->>EC: 同 hash 归入同一 Cluster
    EC->>EC: compute_common_features(members)
    EC-->>CLI: Cluster[]

    loop 对每个 Cluster
        CLI->>RM: mine_rules 单聚类处理
        RM->>RM: generate_trigger(cluster, members)
        Note over RM: 统计高频关键词、共同 route_subfield、<br/>共同 rule_name → 生成 trigger 描述

        RM->>RM: generate_proposed_action(failure_type, cluster)
        Note over RM: route_error → router_taxonomy.py / SubjectSpec.patterns<br/>subfield_error → router_taxonomy.py / SubfieldSpec.patterns<br/>rule_missing → rule_solvers.py / RULE_SOLVER_REGISTRY<br/>rule_not_triggered → rule_solvers.py / _solve_one_rule<br/>rule_error → rule_solvers.py / 对应 solver 函数

        RM->>RM: find_counterexamples(trigger_keywords, subfield, correct_cases)
        Note over RM: 在 correct_cases 中匹配 trigger 关键词<br/>如果匹配且答案正确 → 反例

        RM->>RM: compute_rule_confidence(support, ce_count, trigger_quality)
        Note over RM: base=0.4 + 0.15*min(support/10,1)<br/>+ 0.15*(ce_count==0)<br/>+ 0.1*(trigger 可程序化)<br/>+ 0.1*(action 具体)<br/>+ 0.1*(共同特征≥3)

        alt support >= 3 AND trigger 可程序化 AND action 具体
            RM-->>CLI: RuleCandidate(status="needs_review")
        else
            RM-->>CLI: 跳过（不满足门槛）
        end
    end

    CLI->>CLI: write_jsonl(rule_candidates.jsonl)
```

### 4.3 retrieve 命令

```mermaid
sequenceDiagram
    participant CLI as cli.py
    participant AN as analogy
    participant NM as normalize

    CLI->>CLI: load_jsonl(error_cases.jsonl)
    CLI->>CLI: load_jsonl(correct_cases.jsonl)
    CLI->>CLI: load_jsonl(problems_file) → 查找 problem_id 的题面

    CLI->>AN: retrieve_similar(problem_id, problem_text, errors, corrects, top_k)
    AN->>NM: extract_math_keywords(problem_text)
    NM-->>AN: keywords[]
    AN->>NM: extract_expression_structure(parsed, text)
    NM-->>AN: structures[]
    AN->>AN: build_problem_fingerprint(text, subfield, parsed)
    Note over AN: subfield + math_operations + expression_structure<br/>+ target_format + key_constraints + content_hash

    AN->>AN: build_error_fingerprint(error_case)
    Note over AN: failure_stage + failure_type + route_subfield<br/>+ rule_name + error_signature + missing_knowledge

    loop 对每个候选案例 (error + correct)
        AN->>AN: compute_similarity(query_pf, query_ef, target_pf, target_ef)
        Note over AN: 优先级链:<br/>L1: 同 subfield + 同 failure_type → 1.0<br/>L2: 同 subject + 同 failure_type → 0.8<br/>L3: 同 subfield + 不同 failure_type → 0.7<br/>L4: 指纹 hash 匹配 → 0.6<br/>L5: 关键词 Jaccard → 0.0~0.5<br/>取最高适用级 + 关键词 overlap 微调
        AN-->>AN: similarity score
    end

    AN->>AN: 按 similarity 降序排列
    AN->>AN: 去重 + 多样性保证 (同聚类最多 2 条)
    AN-->>CLI: AnalogyResult[top_k]

    CLI->>CLI: print(结果表格)
```

---

## 5. 任务列表

### 5.1 任务总览

| ID | 任务名 | 文件 | 依赖 | 优先级 |
|----|--------|------|------|--------|
| T01 | 项目基础设施 + 数据结构定义 | `__init__.py`, `schemas.py` | — | P0 |
| T02 | 采集与校验层 | `collectors/__init__.py`, `collectors/jsonl_collector.py`, `normalize.py`, `deduplicate.py`, `validate.py` | T01 | P0 |
| T03 | 错误检测核心模块 | `error_detector.py` | T01, T02 | P0 |
| T04 | 错误聚类模块 | `error_cluster.py` | T01, T03 | P0 |
| T05 | 类比检索模块 | `analogy.py` | T01, T03 | P0 |
| T06 | 候选规则挖掘模块 | `rule_miner.py` | T01, T03, T04 | P0 |
| T07 | 汇总报告模块 | `report.py` | T01, T03, T04, T06 | P0 |
| T08 | CLI 入口与集成 | `cli.py` | T01–T07 | P0 |
| T09 | 单元测试与集成测试 | `tests/` 全部 | T01–T08 | P1 |

### 5.2 任务依赖图

```mermaid
graph TD
    T01[T01: 基础设施 + schemas] --> T02[T02: 采集与校验层]
    T01 --> T03[T03: error_detector]
    T02 --> T03
    T01 --> T04[T04: error_cluster]
    T03 --> T04
    T01 --> T05[T05: analogy]
    T03 --> T05
    T01 --> T06[T06: rule_miner]
    T03 --> T06
    T04 --> T06
    T01 --> T07[T07: report]
    T03 --> T07
    T04 --> T07
    T06 --> T07
    T01 --> T08[T08: CLI 集成]
    T02 --> T08
    T03 --> T08
    T04 --> T08
    T05 --> T08
    T06 --> T08
    T07 --> T08
    T08 --> T09[T09: 测试]
```

### 5.3 各任务详细说明

#### T01: 项目基础设施 + 数据结构定义

- **源文件**：`tools/problem_pipeline/__init__.py`、`tools/problem_pipeline/schemas.py`
- **实现要点**：
  - `__init__.py`：空文件或声明 `__all__`
  - `schemas.py`：定义全部 dataclass（ProblemRecord / ErrorCase / CorrectCase / SuspectedError / RuleCandidate / Cluster / ProblemFingerprint / ErrorFingerprint / AnalogyResult）和全部常量枚举（CONFIRMED_ERROR_TYPES / FAILURE_STAGES / TRACE_STEPS / COARSE_TO_FINE / RULE_STATUS）
  - 每个 dataclass 提供 `to_dict()` 和 `from_dict()` 方法，便于 JSONL 序列化
  - 常量定义必须与 PRD §5.1 的 12 类错误枚举完全一致
- **依赖**：无
- **优先级**：P0

#### T02: 采集与校验层

- **源文件**：`tools/problem_pipeline/collectors/__init__.py`、`tools/problem_pipeline/collectors/jsonl_collector.py`、`tools/problem_pipeline/normalize.py`、`tools/problem_pipeline/deduplicate.py`、`tools/problem_pipeline/validate.py`
- **实现要点**：
  - `normalize.py`：
    - `compute_content_hash(text)`: sha256(归一化文本)[:16]
    - `normalize_subject(value)`: 委托 `router_taxonomy.normalize_problem_type()`
    - `normalize_subfield(value, subject)`: 委托 `router_taxonomy.normalize_subfield()`
    - `extract_math_keywords(text)`: 正则匹配数学关键词（求导/导数/积分/极限/特征值/行列式/同余/逆元/排列/组合/概率/期望/群/环/域/矩阵/多项式/级数/收敛/复数/留数/极点/二次型/正定...）
    - `extract_expression_structure(parsed, text)`: 从 `extract_agent` 的 `problem_type` + `possible_methods` + 题面关键词推断结构标签（matrix / polynomial / fraction / equation_system / integral_expr / derivative_expr ...）
    - `infer_missing_knowledge(failure_type, subfield, route_subfield)`: 根据错误类型和子领域推断缺失知识点
  - `deduplicate.py`: `deduplicate_by_hash(records)` 按 `content_hash` 去重
  - `validate.py`: 校验 ProblemRecord / ErrorCase / RuleCandidate 的必填字段和枚举值
  - `jsonl_collector.py`: `collect_jsonl(input, output)` 读取 → 逐条转 ProblemRecord → 去重 → 校验 → 写 JSONL
- **依赖**：T01（schemas）
- **优先级**：P0

#### T03: 错误检测核心模块

- **源文件**：`tools/problem_pipeline/error_detector.py`
- **实现要点**：
  - `detect_errors(items, output_dir)` 主入口
  - 对每题调用 `load_output` → `trace_events` → `trace_content` / `trace_contents_prefix` 提取各 step 内容
  - 调用 `answers_match(final_response, expected, options)` 获取 `AnswerCheckResult`
  - 调用 `normalize_problem_type(item["subject"])` 归一化题目标注 subject（解决中英文混用问题）
  - 按 §7.1 的 12 类优先级链逐一检查，第一个命中的类型即为最终归因
  - 构建 ErrorCase，填充 evidence 和 confidence
  - `extract_correct_cases(items, output_dir)`: 对 `answers_match().gold_match == True` 的题提取 CorrectCase
  - `detect_suspected_errors(items, output_dir)`: 无标准答案时的疑似错误检测（规则 vs LLM 不一致 / verifier 约束未满足 / 多次采样不一致）
- **依赖**：T01（schemas）、T02（normalize）
- **优先级**：P0

#### T04: 错误聚类模块

- **源文件**：`tools/problem_pipeline/error_cluster.py`
- **实现要点**：
  - `cluster_errors(error_cases)`: 三级聚类
    1. 按 `subfield` 分组
    2. 在每组内按 `failure_type` 分组
    3. 在每 (subfield, failure_type) 组内计算指纹 hash，同 hash 归入同一 Cluster
  - `compute_fingerprint_hash(error_case, problem_text)`: 将 ProblemFingerprint + ErrorFingerprint 的关键字段拼接后 sha256[:8]
  - `compute_common_features(members)`: 交集关键词、共同 route_subfield、共同 rule_name、共同 missing_knowledge
  - 过滤掉 member_count < 2 的聚类
- **依赖**：T01（schemas）、T03（ErrorCase 结构）
- **优先级**：P0

#### T05: 类比检索模块

- **源文件**：`tools/problem_pipeline/analogy.py`
- **实现要点**：
  - `retrieve_similar(query_id, text, errors, corrects, top_k)`: 构造 query 双指纹 → 对所有候选案例打分 → 排序 → 去重多样性 → 返回 top-k
  - `build_problem_fingerprint(text, subfield, parsed)`: 调用 normalize 模块提取关键词和结构
  - `build_error_fingerprint(error_case)`: 从 ErrorCase 字段直接构造
  - `compute_similarity(q_pf, q_ef, t_pf, t_ef)`: 优先级链打分（见 §7.4）
  - 多样性保证：同一聚类最多返回 2 条
- **依赖**：T01（schemas）、T03（ErrorCase）、T02（normalize）
- **优先级**：P0

#### T06: 候选规则挖掘模块

- **源文件**：`tools/problem_pipeline/rule_miner.py`
- **实现要点**：
  - `mine_rules(error_cases, clusters, correct_cases)`: 对每个 Cluster 执行挖掘流程
  - `generate_trigger(cluster, members)`: 从 common_features 提取高频关键词，生成自然语言 trigger 描述
  - `generate_proposed_action(failure_type, cluster)`: 根据 failure_type 映射到 target_file + target_component（见 §7.6）
  - `find_counterexamples(keywords, subfield, correct_cases)`: 在 correct_cases 中匹配 trigger 关键词，找到满足 trigger 条件但答案正确的题
  - `compute_rule_confidence(support, ce_count, quality)`: 启发式置信度（见 §7.5）
  - 门槛检查：support >= 3 AND trigger 可程序化 AND proposed_action 具体 AND counterexamples 可解释
  - 所有输出 RuleCandidate.status = "needs_review"
- **依赖**：T01（schemas）、T03（ErrorCase）、T04（Cluster）
- **优先级**：P0

#### T07: 汇总报告模块

- **源文件**：`tools/problem_pipeline/report.py`
- **实现要点**：
  - `generate_report(errors, clusters, rules, suspected)`: 生成 Markdown 报告
  - 报告章节：错误类型分布 → 各 subfield 错误率 → 高频聚类 Top-10 → 候选规则清单 → Next Actions
  - `generate_next_actions(rules)`: 按 confidence 降序列出可执行建议
- **依赖**：T01（schemas）、T03（ErrorCase）、T04（Cluster）、T06（RuleCandidate）
- **优先级**：P0

#### T08: CLI 入口与集成

- **源文件**：`tools/problem_pipeline/cli.py`
- **实现要点**：
  - argparse 四子命令：
    - `collect --input <jsonl> --output <jsonl>`
    - `analyze --problems <jsonl> --outputs <dir> --errors <jsonl> [--correct <jsonl>] [--suspected <jsonl>]`
    - `mine-rules --errors <jsonl> --output <jsonl> [--correct <jsonl>]`
    - `retrieve --problem-id <id> [--top-k 5] [--errors <jsonl>] [--correct <jsonl>] [--problems <jsonl>]`
  - 默认路径：errors → `data/knowledge/error_cases.jsonl`，correct → `data/knowledge/correct_cases.jsonl`，problems → `data/verified/dev.jsonl`
  - 支持 `python -m tools.problem_pipeline <command>` 调用
  - 每个子命令完成后打印统计摘要
- **依赖**：T01–T07 全部
- **优先级**：P0

#### T09: 单元测试与集成测试

- **源文件**：`tests/__init__.py`、`tests/conftest.py`、`tests/test_schemas.py`、`tests/test_normalize.py`、`tests/test_error_detector.py`、`tests/test_error_cluster.py`、`tests/test_analogy.py`、`tests/test_rule_miner.py`、`tests/test_cli.py`
- **实现要点**：
  - `conftest.py`: 构造样本题目（覆盖 12 种错误类型各至少 1 条）、样本 output+trace、临时输出目录
  - 各 test 文件覆盖对应模块的核心逻辑
  - `test_cli.py`: 端到端测试四命令，验证输出文件格式和内容
  - 使用 pytest 框架
- **依赖**：T01–T08 全部
- **优先级**：P1

---

## 6. 依赖包列表

problem_pipeline **新增依赖为 0**。全部使用 Python 标准库 + 复用现有仓库模块。

| 使用的标准库模块 | 用途 |
|-----------------|------|
| `argparse` | CLI 参数解析 |
| `json` | JSONL 读写 |
| `hashlib` | content_hash 计算 |
| `re` | 关键词正则提取 |
| `collections` | Counter / defaultdict 统计 |
| `dataclasses` | 数据结构定义 |
| `typing` | 类型注解 |
| `pathlib` | 路径操作 |
| `sys` | 模块路径修正 |

| 复用的现有模块 | 复用接口 |
|---------------|---------|
| `tools.evaluation.eval_sample` | `load_jsonl` / `load_output` |
| `tools.evaluation.build_ledger` | `trace_events` / `trace_content` / `trace_contents_prefix` / `infer_failure_type` / `build_row` / `summarize` |
| `agent_core.answer_check` | `answers_match` / `extract_answer` / `AnswerCheckResult` |
| `agent_core.rule_solvers` | `RULE_CATALOG` / `rule_priority_for_subject` |
| `agent_core.router_taxonomy` | `SUBFIELD_SPECS` / `SubfieldSpec` / `get_subfield_spec` / `normalize_problem_type` / `normalize_subfield` / `classify_subfield` / `rule_priority_for_subfield` / `subfields_for_subject` |

---

## 7. 共享知识（跨文件约定）

### 7.1 12 类错误判定逻辑（核心设计——落到 trace 字段）

#### 判定优先级链

按以下顺序逐一检查，**第一个命中的即为最终归因**（后面的不再检查）：

| 优先级 | failure_type | failure_stage | 判定条件（trace 字段级） | evidence 内容 |
|--------|-------------|---------------|----------------------|---------------|
| 1 | `runtime_error` | runtime | `output.get("status") == "error"` 且 `output` 含 `error` dict | `{"error_type": output["error"]["type"], "error_message": output["error"]["message"]}` |
| 2 | `data_error` | data | `item.get("answer")` 为 None/空 **或** `item.get("problem")` 为空 **或** `item.get("verification_status") != "verified"` | `{"missing_field": "answer"/"problem", "verification_status": item.get("verification_status")}` |
| 3 | `route_error` | route | `normalize_subject(item["subject"]) != trace_content(trace, "meta_route")["subject"]` | `{"trace_steps": ["meta_route"], "route_subject": meta_route.subject, "expected_subject": normalized, "matched_keywords": [...], "missing_keywords": [...]}` |
| 4 | `subfield_error` | route | subject 正确 **但** `meta_route["subfield"]` != 期望 subfield（期望来自 `item.get("subfield")` 或 `classify_subfield(problem, subject)`） | `{"route_subfield": meta_route.subfield, "expected_subfield": expected, "route_subject": meta_route.subject}` |
| 5 | `rule_missing` | rule | subfield 正确 **但** `meta_route["rule_priority"]` 为空列表 **或** `rule_priority_for_subfield(meta_route.subfield)` 中的规则名不在 `RULE_CATALOG` 中 | `{"route_rule_priority": meta_route.rule_priority, "expected_rules": expected, "missing_in_catalog": [...]}` |
| 6 | `rule_not_triggered` | rule | `rule_priority` 非空且 subfield 正确 **但** `trace_content(trace, "rule_solver")` 返回 `{}`（trace 中无 rule_solver step） | `{"rule_priority": meta_route.rule_priority, "rule_solver_present": False}` |
| 7 | `rule_error` | rule | `trace_content(trace, "rule_solver")` 非空（规则被触发）**但** `answers_match().gold_match == False` | `{"rule_name": rule_solver.rule, "rule_answer": rule_solver.answer, "expected": expected, "match_type": check.match_type}` |
| 8 | `parse_error` | model | 无 rule_solver step（走 LLM 路径）**且** `extract_agent["problem_type"]` 含 `"unknown"` 或为空列表 | `{"parsed_problem_type": extract_agent.problem_type, "parsed_target": extract_agent.target, "parsed_possible_methods": extract_agent.possible_methods}` |
| 9 | `extract_error` | extract | `check.gold_match == False` **且** gold 答案在 `final_response` 文本中（大小写不敏感搜索）**且** `check.match_type == "none"` | `{"final_response_preview": final_response[:200], "extracted_answer": check.extracted_answer, "expected": expected}` |
| 10 | `format_error` | format | `check.gold_match == False` **且** `check.match_type == "text"` **且** `check.failure_type == "text_mismatch"` **且** 额外格式归一化（去括号/统一分隔符）后可匹配 | `{"normalized_prediction": check.normalized_prediction, "normalized_gold": check.normalized_gold, "match_type": "text"}` |
| 11 | `verify_error` | verify | `verifier_calls` 非空 **且** (选中候选的 `verifier_call_*` 有 `valid=True` 但答案错误 **或** `verifier_issue_count > 0` 且答案错误 **或** verifier 否决了正确候选) | `{"verifier_verdicts": [v.verdict for v in verifier_calls], "verifier_issue_count": sum(len(v.issues) for v in verifier_calls), "selected_verifier_score": selected.verifier_score}` |
| 12 | `model_reasoning_error` | model | 以上均不匹配（兜底）：无 rule_solver，有 policy_call_*，selected answer 不匹配 gold | `{"selected_answer": selected.answer, "confidence_score": selected.confidence_score, "consensus_score": selected.consensus_score, "verifier_score": selected.verifier_score, "candidate_count": len(policy_calls)}` |

#### trace 字段提取对照表

| 判定步骤 | 使用的复用函数 | 提取的 trace step | 访问的字段 |
|---------|---------------|-------------------|-----------|
| 路由检查 | `trace_content(trace, "meta_route")` | `meta_route` | `subject`, `subfield`, `rule_priority`, `verifier_enabled` |
| 解析检查 | `trace_content(trace, "extract_agent")` | `extract_agent` | `problem_type` (list), `possible_methods` (list), `target`, `domain` |
| 规则检查 | `trace_content(trace, "rule_solver")` | `rule_solver` | `rule` (str), `answer` (str), `engine`, `route_subfield` |
| 候选检查 | `trace_contents_prefix(trace, "policy_call_")` | `policy_call_*` | `answer`, `route_subject`, `route_subfield`, `response_preview` |
| 验证检查 | `trace_contents_prefix(trace, "verifier_call_")` | `verifier_call_*` | `verdict`, `valid` (bool), `issues` (list), `repair_hint` |
| 选中检查 | `trace_content(trace, "select_final_response")` | `select_final_response` | `answer`, `confidence_score`, `verifier_score`, `consensus_score` |
| 终结检查 | `trace_content(trace, "finalize")` | `finalize` | `final_response`, `state_summary` (含 `attempt_count`, `error_count`) |
| 粗归因 | `infer_failure_type(row)` | — | row dict 中的 `status`, `rule_hit`, `route_subject`, `match_type` 等 |

### 7.2 suspected_error 检测逻辑（无标准答案场景）

当 `item.get("answer")` 为空或 None 时，不使用 `answers_match`，改为以下检测手段（全部触发则 confidence 更高）：

| 检测手段 | 实现方式 | evidence 字段 |
|---------|---------|--------------|
| 双求解器不一致 | `trace_content(trace, "rule_solver")["answer"]` vs `trace_content(trace, "select_final_response")["answer"]`，若不一致则触发 | `{"rule_answer": ..., "llm_answer": ...}` |
| verifier 约束未满足 | `trace_contents_prefix(trace, "verifier_call_")` 中存在 `valid=False` 或 `issues` 非空 | `{"verifier_issues": [...]}` |
| 多次采样不一致 | `trace_contents_prefix(trace, "policy_call_")` 中存在 ≥ 2 个不同的 `answer` | `{"sample_answers": [...], "unique_count": N}` |
| finalize 异常 | `trace_content(trace, "finalize")["final_response"]` 为空或 `"UNKNOWN"` | `{"final_response": "UNKNOWN"}` |

confidence 计算：`0.4 + 0.15 * 触发手段数`（最多 0.4 + 0.6 = 1.0）

### 7.3 指纹格式规范

#### 题目指纹（ProblemFingerprint）

| 字段 | 来源 | 构造规则 |
|------|------|---------|
| `subfield` | `meta_route.subfield` 或 `classify_subfield(problem, subject)` | 归一化英文 ID |
| `math_operations` | `extract_math_keywords(problem_text)` | 正则匹配的数学操作关键词列表，如 `["derivative", "eigenvalue"]` |
| `expression_structure` | `extract_expression_structure(parsed, problem_text)` | 从 `extract_agent.problem_type` + `possible_methods` + 关键词推断，如 `["matrix", "polynomial"]` |
| `target_format` | `SubfieldSpec.answer_format`（查 `get_subfield_spec(subfield)`） | 如 `"integer"` / `"number_or_expression"` / `"auto"` |
| `key_constraints` | `extract_agent.conditions` | 截取前 5 条 |
| `content_hash` | `compute_content_hash(problem_text)` | sha256[:16] |

#### 错误指纹（ErrorFingerprint）

| 字段 | 来源 | 构造规则 |
|------|------|---------|
| `failure_stage` | `ErrorCase.failure_stage` | 直接取值 |
| `failure_type` | `ErrorCase.failure_type` | 直接取值 |
| `route_subfield` | `ErrorCase.route_subfield` | 从 meta_route 取值 |
| `rule_name` | `ErrorCase.rule_name` | 从 rule_solver 取值，无则空串 |
| `error_signature` | runtime_error → `error.type`；model_error → `selected.confidence_score` 区间；其他 → `failure_type` | 标识错误模式 |
| `missing_knowledge` | `infer_missing_knowledge(failure_type, subfield, route_subfield)` | 见下表 |

#### missing_knowledge 推断表

| failure_type | 推断的 missing_knowledge |
|-------------|------------------------|
| `route_error` | `"{subject}_routing"` |
| `subfield_error` | `"{route_subfield}_to_{expected_subfield}_routing"` |
| `rule_missing` | `"{subfield}_rule_definition"` |
| `rule_not_triggered` | `"{rule_name}_pattern_matching"` |
| `rule_error` | `"{rule_name}_computation"` |
| `parse_error` | `"problem_type_classification"` |
| `model_reasoning_error` | `"{subfield}_llm_reasoning"` |
| `verify_error` | `"verifier_judgment"` |
| `extract_error` | `"answer_extraction"` |
| `format_error` | `"answer_format_normalization"` |
| 其他 | `"{failure_type}"` |

### 7.4 类比检索优先级链

```
对每个候选案例，按以下优先级计算 similarity score（取最高命中级别的分数 + 关键词 overlap 微调）：

L1 (1.0): 同 subfield AND 同 failure_type
         → similarity = 1.0

L2 (0.8): 同 subject AND 同 failure_type
         → similarity = 0.8

L3 (0.7): 同 subfield AND 不同 failure_type
         → similarity = 0.7

L4 (0.6): 指纹 hash 完全匹配（ProblemFingerprint.content_hash 相同）
         → similarity = 0.6

L5 (0.0~0.5): 关键词 Jaccard 相似度
         → jaccard = |交集| / |并集| (math_operations + expression_structure)
         → similarity = jaccard * 0.5

最终 similarity = max(L1, L2, L3, L4, L5) + 0.05 * (关键词交集数 >= 3)
                截断到 [0, 1]
```

多样性保证：同一 Cluster 的成员最多返回 2 条。

### 7.5 候选规则置信度计算

```python
def compute_rule_confidence(support: int, counterexample_count: int, trigger_quality: float) -> float:
    """
    base: 0.4
    + 0.15 * min(support / 10, 1.0)       # 支持案例越多越高
    + 0.15 * (1 if counterexample_count == 0 else 0)  # 无反例加分
    + 0.10 * trigger_quality               # trigger 可程序化程度 (0~1)
    + 0.10 * (1 if proposed_action 具体 else 0)  # action 有明确 target
    + 0.10 * (1 if common_features >= 3 else 0)    # 共同特征丰富
    截断到 [0, 0.95]
    """
```

### 7.6 proposed_action 映射表

| failure_type | target_file | target_component |
|-------------|-------------|-----------------|
| `route_error` | `agent_core/router_taxonomy.py` | `SubjectSpec.patterns` |
| `subfield_error` | `agent_core/router_taxonomy.py` | `SubfieldSpec.patterns` |
| `rule_missing` | `agent_core/rule_solvers.py` | `RULE_SOLVER_REGISTRY` |
| `rule_not_triggered` | `agent_core/rule_solvers.py` | `RULE_CATALOG[rule_name].conditions` |
| `rule_error` | `agent_core/rule_solvers.py` | 对应 solver 函数（如 `_linear_algebra_generalized`） |
| `parse_error` | `user_agent.py` | `EXTRACT_PROMPT` |
| `model_reasoning_error` | `user_agent.py` | `POLICY_PROMPT` |
| `verify_error` | `user_agent.py` | `VERIFIER_PROMPT` |
| `extract_error` | `agent_core/answer_check.py` | `extract_answer` |
| `format_error` | `agent_core/answer_check.py` | `normalize_text` |
| `data_error` | `data/` | 题目数据质量 |
| `runtime_error` | `main.py` | 运行时异常处理 |

### 7.7 JSONL IO 约定

- 编码：UTF-8
- 格式：每行一个 JSON 对象，行尾 `\n`
- 序列化：`json.dumps(obj, ensure_ascii=False)` — **不转义中文字符**
- 写文件约定：与 `build_ledger.write_jsonl` 保持一致
- 读取约定：复用 `eval_sample.load_jsonl`，自动补 `idx` 字段

### 7.8 content_hash 算法

```python
import hashlib
import re

def compute_content_hash(problem_text: str) -> str:
    """sha256(归一化题面)[:16]"""
    normalized = re.sub(r'\s+', '', problem_text.strip().lower())
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()[:16]
```

### 7.9 复用 build_ledger 的接口契约

| 复用函数 | 直接 import | 需要包装适配 | 说明 |
|---------|------------|------------|------|
| `trace_events(output)` | ✅ 直接调用 | — | 返回 trace list |
| `trace_content(trace, step)` | ✅ 直接调用 | — | 返回 content dict，无则 `{}` |
| `trace_contents_prefix(trace, prefix)` | ✅ 直接调用 | — | 返回 content list |
| `infer_failure_type(row)` | ✅ 直接调用 | — | 返回粗归因字符串，用作第一层过滤和交叉验证 |
| `build_row(item, output_dir)` | ✅ 可选调用 | — | 已做大量 trace 解析，可作为粗粒度行复用；但 subject 比较需自行归一化 |
| `load_jsonl(path)` | ✅ 直接调用 | — | 自动补 idx |
| `load_output(output_dir, idx)` | ✅ 直接调用 | — | 返回 dict 或 None |
| `answers_match(pred, gold, options)` | ✅ 直接调用 | — | 返回 AnswerCheckResult |
| `extract_answer(raw_output)` | ✅ 直接调用 | — | 返回 str |
| `RULE_CATALOG` | ✅ 直接 import | — | dict[str, dict[str, str]] |
| `rule_priority_for_subject(subject)` | ✅ 直接调用 | — | 返回 list[str] |
| `SUBFIELD_SPECS` | ✅ 直接 import | — | tuple[SubfieldSpec, ...] |
| `get_subfield_spec(subfield)` | ✅ 直接调用 | — | 返回 SubfieldSpec 或 None |
| `normalize_problem_type(value)` | ✅ 直接调用 | — | 中英文 subject → 英文 ID |
| `normalize_subfield(value, subject)` | ✅ 直接调用 | — | subfield 归一化 |
| `classify_subfield(text, subject)` | ✅ 直接调用 | — | 从题面推断 subfield |
| `rule_priority_for_subfield(subfield)` | ✅ 直接调用 | — | 返回 list[str] |

**重要发现**：`build_ledger.build_row` 在设置 `route_subject_expected` 时直接使用 `item.get("subject", "unknown")`，不进行归一化。当 item.subject 为中文（如"复分析"）而 meta_route.subject 为英文（如"complex_analysis"）时，`infer_failure_type` 会误报 `route_or_subject_mismatch`。error_detector **必须自行归一化后再比较**，不能依赖 `build_row` 的 route_subject_expected 字段。

### 7.10 错误类型常量定义位置

所有错误类型枚举、failure_stage 枚举、trace step 枚举、粗归因到细归因的映射表，统一定义在 `tools/problem_pipeline/schemas.py` 中。其他模块通过 `from tools.problem_pipeline.schemas import CONFIRMED_ERROR_TYPES, FAILURE_STAGES, ...` 引用。

### 7.11 data/ 目录三级流转约定

```
data/
├── candidates/          # collect 产出（导入但未确认）
│   └── imported.jsonl
├── verified/            # 人工确认后移入（analyze 的输入）
│   └── dev.jsonl
├── knowledge/           # 分析产出
│   ├── error_cases.jsonl      # analyze 产出
│   ├── correct_cases.jsonl    # analyze 产出（反例池）
│   ├── rule_candidates.jsonl  # mine-rules 产出
│   └── suspected_errors.jsonl # analyze 产出（物理分离）
├── raw/                 # 原始数据（已有）
├── schemas/             # schema 说明（已有）
└── problem_test/        # 测试题（已有）
```

---

## 8. 待明确事项

### 8.1 subject 中英文混用问题（已识别，设计方案中已处理）

**问题**：现有样本数据 `data/dev_extra.jsonl` 中 subject 使用中文（如"复分析"），而 `user_agent.py` 的 trace 中 `meta_route.subject` 使用英文 ID（如"complex_analysis"）。`build_ledger.build_row` 未做归一化，导致 `infer_failure_type` 可能误报。

**处理**：error_detector 使用 `router_taxonomy.normalize_problem_type()` 归一化 item.subject 后再与 trace 比较。已在 §7.9 中记录。

### 8.2 subfield 的"期望值"来源

**问题**：判定 `subfield_error` 需要知道"期望的 subfield"，但题目数据中不一定有 `subfield` 字段。现有 `dev_extra.jsonl` 只有 `subject`，没有 `subfield`。

**处理**：
1. 如果 item 有 `subfield` 字段 → 直接使用（归一化后比较）
2. 如果 item 有 `tags` 字段且 tags 包含已知 subfield → 使用 tag
3. 如果都没有 → 使用 `classify_subfield(problem_text, subject)` 推断"期望 subfield"，与 `meta_route.subfield` 比较
4. 如果推断出的期望 subfield 与 route subfield 一致 → 不报 subfield_error（说明路由正确）

### 8.3 correct_cases 的输出路径

**问题**：PRD 的 CLI 规范中 `mine-rules` 只接收 `--errors` 和 `--output`，没有 `--correct` 参数。但 rule_miner 需要正确案例作为反例池。

**处理**：`analyze` 命令同时输出 `error_cases.jsonl` 和 `correct_cases.jsonl`（默认在 `--errors` 同目录下）。`mine-rules` 的 `--correct` 参数可选，默认值为 `errors_path.parent / "correct_cases.jsonl"`。

### 8.4 retrieve 命令的默认路径

**问题**：PRD 的 `retrieve` 命令只接收 `--problem-id` 和 `--top-k`，但需要读取 error_cases 和 correct_cases。

**处理**：`retrieve` 命令增加可选参数 `--errors`（默认 `data/knowledge/error_cases.jsonl`）、`--correct`（默认 `data/knowledge/correct_cases.jsonl`）、`--problems`（默认 `data/verified/dev.jsonl`），用于查找 problem_id 对应的题面文本。

### 8.5 format_error 的检测精度

**问题**：`answers_match` 已经做了大量格式归一化（numeric / sympy_equivalent / numeric_sequence），真正落到 `text_mismatch` 的情况很少。format_error 的检测可能命中率很低。

**处理**：第一版实现简单的额外格式归一化（去括号、统一分隔符），如果检测不到 format_error 也不影响整体功能（该类型本来就不是高频错误）。P1 阶段可增强。

### 8.6 extract_error 的"答案在文本中"启发式

**问题**：判断"final_response 文本中包含正确答案"需要启发式搜索，可能误判（如答案"1"出现在文本中的概率很高）。

**处理**：
1. 对数值型答案，使用 `parse_number` 解析后比较
2. 对文本型答案，使用大小写不敏感的子串搜索
3. 同时要求 `check.match_type == "none"`（说明抽取完全失败）才判定为 extract_error
4. 如果答案长度 ≤ 2 字符（如"1"、"0"），不判定为 extract_error（误判概率太高）

### 8.7 build_row 复用策略

**问题**：`build_row` 内部已经调用了 `load_output`、`answers_match`、`trace_content` 等，如果 error_detector 也调用这些，会导致重复加载和重复计算。

**处理**：error_detector 优先调用 `build_row` 获取粗粒度行（含 `route_subject`、`rule_hit`、`rule_name`、`match_type`、`verifier_issue_count` 等），然后调用 `trace_events` + `trace_content` 获取细粒度 trace 内容。`load_output` 只调用一次（由 `build_row` 内部完成），trace 从 `build_row` 内部已加载的 output 获取——但 `build_row` 不返回 output 和 trace。

**最终方案**：error_detector 自行调用 `load_output`（获取 output）、`trace_events`（获取 trace），然后调用 `answers_match`（获取 AnswerCheckResult），再调用 `build_row`（获取粗粒度行用于交叉验证和 `infer_failure_type`）。虽然 `load_output` 被调用两次（一次在 error_detector，一次在 build_row 内部），但因为是离线工具且文件不大，性能可接受。`infer_failure_type` 的结果用于交叉验证我们的分类是否合理，不作为主判定。

---

*文档结束*
