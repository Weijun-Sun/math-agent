import argparse
import asyncio
import json
import re
import time
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List

from llm_client import InternChatClient, configure_request_controller
from user_agent import ReasoningAgent
from math_agent.agent_algorithms.config import DEFAULT_CONFIG, load_agent_config
from math_agent.agent_algorithms.state import (
    emit_runtime_event,
    render_trace,
    reset_runtime_event_sink,
    set_runtime_event_sink,
)

# Editable absolute paths for local batch tests. Command-line arguments still
# take precedence.
LOCAL_INPUT_FILE = Path(
    r"E:\揭榜挂帅候选版本\math_heuristics_candidate_v8\data\AIME2025_题目测试集_with_answers.jsonl"
)
LOCAL_OUTPUT_DIR = Path(
    r"E:\揭榜挂帅候选版本\math_heuristics_candidate_v8\output\10.13V2"
)


# 本地测试默认使用本机绝对路径；命令行参数仍可临时覆盖。
# 本地批测参数。
LOCAL_MAX_CONCURRENCY = int(DEFAULT_CONFIG.local_max_concurrency)
INTERN_MAX_CONCURRENCY = int(DEFAULT_CONFIG.intern_max_concurrency)
_OUTPUT_WRITE_LOCK = threading.Lock()
# Persist both workflow stages and low-level model-request diagnostics. The
# latter are needed to explain long waits, retries, cooldowns, and SDK stalls.
_RESULT_EVENTS_BY_STAGE = {
    "runner": (
        "solve_started", "solve_finished", "item_timeout", "item_failed",
    ),
    "reason": (
        "initial_reason_started", "initial_reason_finished", "initial_reason_failed",
        "reason_started", "reason_finished", "reason_failed",
        "reasoner_tool_call_requested",
        "reasoner_tool_request_rejected",
        "reasoner_tool_execution_started", "reasoner_tool_execution_completed",
        "reasoner_tool_execution_failed",
        "reasoner_tool_result_attached",
        "reasoning_context_snapshot",
        "reasoner_tool_result_reused",
        "reasoner_interaction_started", "reasoner_interaction_completed",
        "reasoner_interaction_failed",
        "reasoner_request_started", "reasoner_request_completed", "reasoner_request_failed",
        "reasoner_empty_response_retry",
        "reasoner_repeated_response_retry",
        "reason_empty_response_exhausted",
        "reasoner_request_failure_exhausted",
        "initial_modeling_extracted",
        "length_prefix_cleaned", "length_continuation_prepared",
        "deadline_reached_before_action", "deadline_reached_after_action",
        "deadline_reached_while_waiting", "deadline_reached_before_reason",
        "deadline_reached_before_coverage",
    ),
}
# Low-level transport diagnostics remain in ``*.events.jsonl`` but are not
# repeated in the human-facing result trace. The complete mathematical
# conversation is available once in ``reasoning_messages``.
_DIAGNOSTIC_EVENTS_BY_STAGE = {
    "request": (
        "request_started", "request_slot_wait_started", "request_slot_acquired",
        "request_attempt_started", "request_attempt_skipped",
        "request_finished", "request_failed",
        "request_cooldown_started", "request_cooldown_wait",
    ),
}
_RESULT_EVENTS_BY_STAGE.update({
    "ensemble": (
        "ensemble_started", "ensemble_lane_finished", "ensemble_vote_completed",
        "ensemble_review_started", "ensemble_review_completed", "ensemble_review_failed",
        "ensemble_finished",
    ),
    "history_compression": (
        "history_compression_started",
        "history_compression_completed",
        "history_compression_failed",
    ),
    "coverage_check": (
        "coverage_check_started", "coverage_check_completed", "coverage_check_failed",
    ),
    "macro_control": (
        "macro_control_started", "macro_control_updated", "macro_control_failed",
    ),
    "compute": (
        "compute_node_call_started", "compute_node_call_completed", "compute_node_skipped",
        "compute_modeling_started", "compute_modeling_completed",
        "compute_modeling_ambiguity_detected",
        "compute_modeling_exception", "compute_coding_exception",
        "compute_session_compacted",
        "compute_coding_started", "compute_code_generated",
        "compute_validation_started", "compute_validation_completed",
        "compute_code_repair_started", "compute_code_repaired",
        "compute_code_repair_exception",
        "compute_model_revision_started", "compute_model_revised",
        "compute_model_revision_exception", "compute_verification_started",
        "compute_verification_completed", "compute_verification_exception",
        "compute_tool_started", "compute_tool_completed",
        "compute_completed", "compute_unresolved", "compute_tool_failed",
    ),
    "format_answer": (
        "answer_formatted",
        "answer_formatter_failed",
        "answer_format_blocked",
    ),
    "finalize": (
        "answer_finalized",
        "final_submission_blocked",
        "finalization_blocked",
    ),
})
_RESULT_EVENT_STAGES = {
    event_type: stage
    for stage, event_types in _RESULT_EVENTS_BY_STAGE.items()
    for event_type in event_types
}
_RESULT_TRACE_EVENTS = frozenset(_RESULT_EVENT_STAGES)
_PERSISTED_DIAGNOSTIC_EVENTS = frozenset(
    event_type
    for event_types in _DIAGNOSTIC_EVENTS_BY_STAGE.values()
    for event_type in event_types
)
_PERSISTED_RUNTIME_EVENTS = _RESULT_TRACE_EVENTS | _PERSISTED_DIAGNOSTIC_EVENTS

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


##读取一个 jsonl 文件，把每一行转换成一个 Python 字典，最后返回一个列表。
def load_jsonl(path: Path) -> List[Dict]:
    """读取 JSONL 题目文件并补齐缺失的序号。"""

    items = []
    with path.open("r", encoding="utf-8-sig") as file:
        for line_number, line in enumerate(file):
            if not line.strip():
                continue
            item = json.loads(line)
            items.append(item)
    return normalize_input_items(items, path)


def load_json(path: Path) -> List[Dict]:
    """Load a JSON input file as one problem, a list of problems, or a wrapped list."""

    with path.open("r", encoding="utf-8-sig") as file:
        data = json.load(file)
    if isinstance(data, list):
        return normalize_input_items(data, path)
    if isinstance(data, dict):
        if is_problem_item(data):
            return normalize_input_items([data], path)
        for key in ("items", "problems", "questions", "data", "records"):
            value = data.get(key)
            if isinstance(value, list):
                return normalize_input_items(value, path)
        dict_values = list(data.values())
        if dict_values and all(isinstance(value, dict) for value in dict_values):
            return normalize_input_items(dict_values, path)
    raise ValueError(
        f"Unsupported JSON input format in {path}. Expected a problem object, "
        "a list of problem objects, or a dict containing items/problems/questions/data/records."
    )


def load_input_items(path: Path) -> List[Dict]:
    """Load problems from .jsonl or .json input files."""

    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        return load_jsonl(path)
    if suffix == ".json":
        return load_json(path)
    raise ValueError(f"Unsupported input file extension: {path.suffix}. Use .jsonl or .json.")


def is_problem_item(item: Dict) -> bool:
    """Return whether a dict looks like a single runnable problem item."""

    return any(key in item for key in ("problem", "question", "prompt"))


def normalize_input_items(records: List[Any], path: Path) -> List[Dict]:
    """Copy input records, add idx values, and normalize common problem field names."""

    items: List[Dict] = []
    for line_number, raw_item in enumerate(records):
        if not isinstance(raw_item, dict):
            raise ValueError(f"Input item #{line_number} in {path} must be a JSON object.")
        item = dict(raw_item)
        item.setdefault("idx", line_number)
        if "problem" not in item:
            for key in ("question", "prompt"):
                if key in item:
                    item["problem"] = item[key]
                    break
        if "problem" not in item:
            raise ValueError(
                f"Input item idx={item.get('idx')} in {path} is missing a problem/question/prompt field."
            )
        items.append(item)
    return items


##根据题目的 idx，生成这道题对应的输出文件路径。
def result_path(output_dir: Path, item: Dict) -> Path:
    """返回一道题对应的本地结果文件路径。"""

    return output_dir / f"{item['idx']}.json"


##判断某道题是不是已经处理过了。
def is_processed(path: Path, item: Dict | None = None) -> bool:
    """判断结果文件是否已包含可用答案。"""

    if not path.exists() or path.stat().st_size <= 0:
        return False
    try:
        with path.open("r", encoding="utf-8") as file:
            record = json.load(file)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return False
    if not isinstance(record, dict):
        return False
    answer = str(record.get("final_response") or "").strip().upper()
    status = str(record.get("status") or "").strip().lower()
    reason = str(record.get("completion_reason") or "").strip().upper()
    return bool(
        answer
        and answer not in {"UNKNOWN", "UNDETERMINED"}
        and status != "deferred"
        and reason != "ITEM_TIMEOUT"
    )


##把一道题的运行结果安全地写入 JSON 文件
def write_json(path: Path, record: Dict) -> None:
    """通过临时文件原子写入 JSON 结果。"""

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as file:
        json.dump(record, file, ensure_ascii=False, indent=2)
        file.write("\n")
    tmp_path.replace(path)


def write_event(output_dir: Path, item: Dict, event_type: str, **content: object) -> None:
    """并发安全地写入单题事件和批次汇总事件。"""

    output_dir.mkdir(parents=True, exist_ok=True)
    event = {
        "event_type": event_type,
        "idx": item.get("idx"),
        "timestamp": time.time(),
        "content": content,
    }
    paths = [
        output_dir / f"{item.get('idx')}.events.jsonl",
        output_dir / "requests.events.jsonl",
    ]
    serialized = json.dumps(event, ensure_ascii=False) + "\n"
    with _OUTPUT_WRITE_LOCK:
        for path in paths:
            with path.open("a", encoding="utf-8") as file:
                file.write(serialized)
                file.flush()


def write_unfinished_item(output_dir: Path, record: Dict) -> None:
    """并发安全地追加一条可恢复的超时记录。"""

    path = output_dir / "unfinished_items.jsonl"
    output_dir.mkdir(parents=True, exist_ok=True)
    with _OUTPUT_WRITE_LOCK:
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
            file.flush()


def load_progress_trace(output_dir: Path, item: Dict) -> list[Dict[str, Any]]:
    """从当前题目的事件日志重建精简的本地 trace。"""

    path = output_dir / f"{item.get('idx')}.events.jsonl"
    if not path.exists():
        return []
    events: list[Dict[str, Any]] = []
    try:
        with _OUTPUT_WRITE_LOCK:
            lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines:
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(raw, dict):
            continue
        event_type = str(raw.get("event_type") or "")
        if event_type not in _RESULT_TRACE_EVENTS:
            continue
        wrapped = raw.get("content", {})
        if not isinstance(wrapped, dict):
            wrapped = {"value": wrapped}
        if "content" in wrapped and ("node" in wrapped or "stage" in wrapped):
            content = wrapped.get("content", {})
            node = str(wrapped.get("node") or "")
            stage = str(wrapped.get("stage") or "")
        else:
            content = wrapped
            stage = _RESULT_EVENT_STAGES.get(event_type, "runner")
            node = stage
        if "lane_id" in wrapped and isinstance(content, dict):
            content = {**content, "lane_id": wrapped["lane_id"]}
        events.append(
            {
                "event_type": event_type,
                "node": node,
                "stage": stage,
                "content": content if isinstance(content, dict) else {"value": content},
            }
        )
    return render_trace(events)


##输出顺序固定为题目 idx、答案和 thinking 求解摘要。
def build_output_record(item: Dict, agent_result: Dict) -> Dict:
    """把 Agent 返回值整理为本地输出记录。"""

    agent_answer = str(agent_result.get("final_response") or "").strip()
    final_response = agent_answer or _best_effort_answer_from_trace(
        list(agent_result.get("trace") or [])
    ) or "UNDETERMINED"
    record = {
        "idx": item.get("idx"),
        "final_response": final_response,
        "status": str(agent_result.get("status") or "success"),
    }
    for key in (
        "rounds",
        "problem_modeling",
        "error",
        "latest_coverage_check",
        "coverage_check",
        "macro_state",
        "macro_metrics",
        "history_compression",
        "compute_integrity",
        "answer_finalization",
        "skill_route",
        "math_heuristics",
        "request_budget",
        "reasoning_messages",
        "reasoning_message_refs",
        "reasoning_message_count",
        "tool_trace",
        "trace",
        "ensemble",
    ):
        if key in agent_result:
            record[key] = agent_result[key]
    return record


def _best_effort_answer_from_trace(trace: list[Dict[str, Any]]) -> str:
    """Recover an explicit candidate from persisted progress after a watchdog event."""

    texts: list[str] = []
    for event in reversed(list(trace or [])):
        if not isinstance(event, dict):
            continue
        content = event.get("content")
        if isinstance(content, dict):
            for key in ("final_response", "answer", "output", "llm_response", "content"):
                value = content.get(key)
                if isinstance(value, str) and value.strip():
                    texts.append(value.strip())
        elif isinstance(content, str) and content.strip():
            texts.append(content.strip())
    for text in texts:
        matches = list(re.finditer(
            r"<answer\b[^>]*>(.*?)</answer\s*>|\\boxed\s*\{([^{}]*)\}|"
            r"^\s*(?:current\s+best\s+candidate\s+answer|final\s+answer|candidate\s+answer|answer|答案|最终答案|候选答案)"
            r"\s*(?:is|为|=|:|：)\s*([^\n]+)",
            text,
            flags=re.IGNORECASE | re.DOTALL | re.MULTILINE,
        ))
        if not matches:
            continue
        match = matches[-1]
        candidate = next((group for group in match.groups() if group), "").strip()
        candidate = candidate.strip("` ").strip("。.;；")
        if candidate and candidate.upper() not in {"UNKNOWN", "NONE", "UNDETERMINED"}:
            return candidate
    return ""

def add_local_run_diagnostics(
    record: Dict,
    *,
    elapsed_seconds: float,
    trace: list[Dict[str, Any]],
) -> Dict:
    """在本地结果末尾追加总耗时和可读事件轨迹。"""

    output = {
        key: value
        for key, value in record.items()
        if key not in {"elapsed_seconds", "trace"}
    }
    output["elapsed_seconds"] = round(max(0.0, elapsed_seconds), 3)
    output["trace"] = trace
    return output


##让 main.py 可以从命令行接收参数。
def parse_args() -> argparse.Namespace:
    """解析本地批量运行所需的命令行参数。"""

    parser = argparse.ArgumentParser(description="Competition sample reasoning agent.")
    parser.add_argument(
        "input_path",
        type=Path,
        nargs="?",
        default=None,
        help="Optional input .jsonl or .json path. Absolute Windows paths are supported.",
    )
    parser.add_argument(
        "output_path",
        type=Path,
        nargs="?",
        default=None,
        help="Optional output directory path. Absolute Windows paths are supported.",
    )
    parser.add_argument(
        "--only_idx",
        type=str,
        action="append",
        default=None,
        help="Run only the selected input idx values; repeat the option for multiple items.",
    )
    parser.add_argument(
        "--input-file",
        type=Path,
        default=None,
        help="Input .jsonl or .json path; kept for compatibility with older commands.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory. If omitted, defaults to output/<input-file-stem>.",
    )
    parser.add_argument(
        "--max-concurrency",
        type=int,
        default=None,
        help="Maximum concurrent problems; use 1 for a serial experiment.",
    )
    parser.add_argument(
        "--code-tool",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable or disable the compute code tool (default: enabled).",
    )
    return parser.parse_args()


def resolve_input_path(args: argparse.Namespace) -> Path:
    """Resolve the input path from positional input, --input-file, or the local default."""

    selected = args.input_file or args.input_path or LOCAL_INPUT_FILE
    path = selected.expanduser()
    if path.exists():
        return path
    repaired = Path(str(path).replace("\\_", "_")).expanduser()
    if repaired != path and repaired.exists():
        return repaired
    return path


def resolve_output_dir(args: argparse.Namespace, input_path: Path) -> Path:
    """Resolve the output directory from CLI arguments or the local default."""

    if args.output_dir is not None:
        return args.output_dir.expanduser()
    if args.output_path is not None:
        return args.output_path.expanduser()
    return LOCAL_OUTPUT_DIR.expanduser()


##让智能体解一道题，并把解题结果整理成标准输出格式。
def _client_event_callback(event_type: str, content: Dict) -> None:
    """Bridge low-level model requests into the current solve's event sink."""

    emit_runtime_event(event_type, content)


def solve_item(
    agent: ReasoningAgent,
    item: Dict,
    output_dir: Path,
    cancel_event: threading.Event | None = None,
    deadline: float | None = None,
) -> Dict:
    """同步调用 Agent 求解一道题并整理结果。"""

    def sink(event_type: str, **content: object) -> None:
        """只把核心工作流事件写入当前题目的实时日志。"""

        if event_type not in _PERSISTED_RUNTIME_EVENTS and event_type != "math_heuristic_routed":
            return
        write_event(output_dir, item, event_type, **content)

    sink_token = set_runtime_event_sink(sink)
    emit_runtime_event("solve_started", {"idx": item.get("idx")})
    client = getattr(agent, "client", None)
    set_guard = getattr(client, "set_runtime_guard", None)
    clear_guard = getattr(client, "clear_runtime_guard", None)
    if callable(set_guard):
        set_guard(cancel_event, deadline)
    try:
        result = agent.solve(
            problem=item["problem"],
            metadata={
                key: value
                for key, value in item.items()
                if key != "problem"
            },
        )
        emit_runtime_event(
            "solve_finished",
            {
                "idx": item.get("idx"),
                "final_response": result.get("final_response", "UNKNOWN"),
            },
        )
        return build_output_record(item, result)
    finally:
        if callable(clear_guard):
            clear_guard()
        reset_runtime_event_sink(sink_token)


##异步处理一道题：检查是否已经跑过，没跑过就调用智能体解题，然后把结果写成 JSON 文件。
async def process_item(
    agent: ReasoningAgent,
    item: Dict,
    output_dir: Path,
    semaphore: asyncio.Semaphore,
    item_timeout_seconds: float = DEFAULT_CONFIG.item_timeout_seconds,
    heartbeat_seconds: float = DEFAULT_CONFIG.item_heartbeat_seconds,
    timeout_grace_seconds: float = DEFAULT_CONFIG.item_timeout_grace_seconds,
) -> None:
    """在并发和超时控制下处理并保存一道题。"""

    path = result_path(output_dir, item)
    if is_processed(path, item):
        print(f"[runner] skip idx={item['idx']} because {path} already exists.", flush=True)
        return

    async with semaphore:
        # Start the item deadline only after this task owns an execution slot.
        # Tasks are created for the whole batch, so starting the clock before
        # the semaphore would time out queued items without ever solving them.
        started = time.monotonic()
        deadline = started + item_timeout_seconds
        cancel_event = threading.Event()
        write_event(output_dir, item, "item_started")
        print(f"[runner] started idx={item['idx']}", flush=True)
        solve_task = asyncio.create_task(
            asyncio.to_thread(
                solve_item,
                agent,
                item,
                output_dir,
                cancel_event,
                deadline,
            )
        )
        heartbeat_seconds = max(5.0, float(heartbeat_seconds))
        timed_out = False
        while not solve_task.done():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            done, _ = await asyncio.wait(
                {solve_task}, timeout=min(heartbeat_seconds, remaining)
            )
            if not done:
                elapsed = round(time.monotonic() - started, 1)
                write_event(
                    output_dir,
                    item,
                    "item_heartbeat",
                    elapsed_seconds=elapsed,
                )
                print(f"[runner] heartbeat idx={item['idx']} elapsed_seconds={elapsed}", flush=True)
            if time.monotonic() >= deadline and not solve_task.done():
                timed_out = True
                break

        if timed_out:
            cancel_event.set()
            elapsed = round(time.monotonic() - started, 1)
            write_event(
                output_dir,
                item,
                "item_timeout",
                elapsed_seconds=elapsed,
                timeout_seconds=item_timeout_seconds,
                reason="ITEM_TIMEOUT",
            )
            print(
                f"[runner] timeout idx={item['idx']} elapsed_seconds={elapsed}; "
                "moving to the next item",
                flush=True,
            )
            # The client receives the same cancellation event and a request
            # timeout bounded by the deadline. Give it a short cleanup window;
            # a Python thread cannot be force-killed safely.
            grace_seconds = max(1.0, min(30.0, float(timeout_grace_seconds)))
            try:
                record = await asyncio.wait_for(
                    asyncio.shield(solve_task), timeout=grace_seconds
                )
            except asyncio.TimeoutError:
                progress_trace = load_progress_trace(output_dir, item)
                record = {
                    "final_response": _best_effort_answer_from_trace(progress_trace) or "UNDETERMINED",
                    "idx": item.get("idx"),
                    "status": "deferred",
                    "trace": progress_trace or render_trace([
                        {
                            "stage": "runner",
                            "event_type": "item_timeout",
                            "content": {
                                "idx": item.get("idx"),
                                "timeout_seconds": item_timeout_seconds,
                                "cleanup_grace_seconds": grace_seconds,
                            },
                        }
                    ]),
                }
            except Exception as exc:  # noqa: BLE001 - keep the batch moving.
                progress_trace = load_progress_trace(output_dir, item)
                record = {
                    "final_response": _best_effort_answer_from_trace(progress_trace) or "UNDETERMINED",
                    "idx": item.get("idx"),
                    "status": "deferred",
                    "trace": progress_trace or render_trace([
                        {
                            "stage": "runner",
                            "event_type": "item_timeout_failed",
                            "content": {
                                "idx": item.get("idx"),
                                "error_type": type(exc).__name__,
                                "message": str(exc),
                            },
                        }
                    ]),
                }
            record["status"] = "deferred"
            record["completion_reason"] = "ITEM_TIMEOUT"
            elapsed_seconds = time.monotonic() - started
            progress_trace = load_progress_trace(output_dir, item)
            record = add_local_run_diagnostics(
                record,
                elapsed_seconds=elapsed_seconds,
                trace=progress_trace or list(record.get("trace") or []),
            )
            write_unfinished_item(
                output_dir,
                {
                    "idx": item.get("idx"),
                    "reason": "ITEM_TIMEOUT",
                    "elapsed_seconds": round(elapsed_seconds, 1),
                    "timeout_seconds": item_timeout_seconds,
                    "output_file": str(path),
                },
            )
            await asyncio.to_thread(write_json, path, record)
            print(f"[runner] output_written idx={item['idx']} path={path}", flush=True)
            return

        try:
            record = solve_task.result()
            write_event(
                output_dir,
                item,
                "item_finished",
                elapsed_seconds=round(time.monotonic() - started, 1),
                final_response=record.get("final_response", "UNKNOWN"),
            )
            print(
                f"[runner] finished idx={item['idx']} "
                f"elapsed_seconds={round(time.monotonic() - started, 1)} "
                f"final_response={record.get('final_response', 'UNKNOWN')}",
                flush=True,
            )
        except Exception as exc:  # noqa: BLE001 - keep one output file per input item.
            progress_trace = load_progress_trace(output_dir, item)
            record = {
                "final_response": _best_effort_answer_from_trace(progress_trace) or "UNDETERMINED",
                "idx": item.get("idx"),
                "status": "error",
                "trace": render_trace([
                    {
                        "stage": "runner",
                        "event_type": "runner_failed",
                        "content": {
                            "idx": item.get("idx"),
                            "error_type": type(exc).__name__,
                            "message": str(exc),
                        },
                    }
                ]),
            }
            write_event(
                output_dir,
                item,
                "item_failed",
                elapsed_seconds=round(time.monotonic() - started, 1),
                error_type=type(exc).__name__,
                message=str(exc),
            )
            print(
                f"[runner] failed idx={item['idx']} "
                f"error_type={type(exc).__name__} message={exc}",
                flush=True,
            )
        elapsed_seconds = time.monotonic() - started
        progress_trace = load_progress_trace(output_dir, item)
        record = add_local_run_diagnostics(
            record,
            elapsed_seconds=elapsed_seconds,
            trace=progress_trace or list(record.get("trace") or []),
        )
        await asyncio.to_thread(write_json, path, record)
        print(f"[runner] output_written idx={item['idx']} path={path}", flush=True)


##读取题目文件，创建模型 client，创建智能体，然后并发处理所有题目，最后把结果保存到输出目录。
##这是一个异步函数。
async def run(args: argparse.Namespace) -> None:##只负责执行
    """创建本地 Client 和 Agent 并批量执行题目。"""

    runtime_config = load_agent_config()
    if getattr(args, "code_tool", None) is not None:
        runtime_config.enable_compute_tool = args.code_tool
    input_path = resolve_input_path(args)
    output_dir = resolve_output_dir(args, input_path)

    items = load_input_items(input_path)
    if args.only_idx is not None:
        selected = {str(value) for value in args.only_idx}
        items = [item for item in items if str(item.get("idx")) in selected]

    item_timeout_seconds = float(runtime_config.item_timeout_seconds)
    api_timeout_seconds = float(runtime_config.api_timeout_seconds)
    agent_config = runtime_config
    max_concurrency = max(
        1,
        int(args.max_concurrency or agent_config.local_max_concurrency),
    )
    # Keep item-level parallelism independent from the process-wide provider
    # request gate. A single item may issue multiple sequential requests.
    request_concurrency = max(1, int(agent_config.intern_max_concurrency))
    configure_request_controller(
        max_concurrency=request_concurrency,
        breaker_threshold=agent_config.intern_rate_limit_breaker,
        base_delay=agent_config.intern_rate_limit_base_delay,
    )
    client = InternChatClient(
        api_key=agent_config.intern_api_key or None,
        base_url=agent_config.intern_base_url,
        model=agent_config.intern_model,
        timeout=api_timeout_seconds,
        max_retries=agent_config.intern_max_retries,
        event_callback=_client_event_callback,
    )
    agent = ReasoningAgent(client=client, config=agent_config)
    semaphore = asyncio.Semaphore(max_concurrency)

    print(
        f"[runner] input={input_path} output={output_dir}",
        flush=True,
    )
    print(
        f"[runner] loaded={len(items)} item_concurrency={max_concurrency} "
        f"request_concurrency={request_concurrency}",
        flush=True,
    )
    tasks = [
        process_item(
            agent,
            item,
            output_dir,
            semaphore,
            item_timeout_seconds,
            agent_config.item_heartbeat_seconds,
            agent_config.item_timeout_grace_seconds,
        )
        for item in items
    ]
    await asyncio.gather(*tasks)
    print(f"[runner] saved_outputs={output_dir}", flush=True)


def main() -> None:
    """启动本地异步批量运行器。"""

    asyncio.run(run(parse_args()))


if __name__ == "__main__":
    main()


# ##本地评测 runner，用来模拟官方平台调用我们的 ReasoningAgent.solve()，批量读取题目、调用智能体解题、把每道题的结果保存成 JSON 文件。
# 也就是说，main.py 本身不是智能体的核心算法，它更像是一个“执行器

# 1. 从命令行读取参数
# 2. 读取输入 JSONL 题目文件
# 3. 创建 InternChatClient
# 4. 创建 ReasoningAgent
# 5. 对每道题调用 agent.solve(problem, metadata)
# 6. 检查 final_response 是否合格
# 7. 把每道题结果保存到 output_dir/{idx}.json
# 8. 如果某题报错，就保存 error 记录，不让整个程序崩掉
# 9. 支持并发处理多道题
# 10. 已经处理过的题会跳过
