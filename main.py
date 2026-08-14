import argparse
import asyncio
import json
import os
import time
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List

from llm_client import InternChatClient
from user_agent import ReasoningAgent
from math_agent.agent_algorithms.state import (
    emit_runtime_event,
    render_trace,
    reset_runtime_event_sink,
    set_runtime_event_sink,
)


# The provider rate-limits shared API keys aggressively. Keep batch solving
# sequential by default; experiments may opt into concurrency explicitly.
LOCAL_MAX_CONCURRENCY = int(os.environ.get("LOCAL_MAX_CONCURRENCY", "3"))
MAX_PROBLEM_SECONDS = 20 * 60
MAX_API_REQUEST_SECONDS = 10 * 60
_UNFINISHED_WRITE_LOCK = threading.Lock()
_RESULT_TRACE_EVENTS = {
    "solve_started",
    "problem_received",
    "reason_round_completed",
    "reasoning_thought_compressed",
    "lemma_candidates_created",
    "lemma_counterexample_check_completed",
    "lemma_verification_completed",
    "coverage_sufficient",
    "coverage_insufficient",
    "answer_formatted",
    "reasoning_exhausted",
    "reason_failed",
    "reasoning_verification_failed",
    "answer_finalized",
    "answer_unavailable",
    "request_failed",
    "item_timeout",
    "item_timeout_failed",
    "solve_finished",
}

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
            item.setdefault("idx", line_number)
            items.append(item)
    return items


##根据题目的 idx，生成这道题对应的输出文件路径。
def result_path(output_dir: Path, item: Dict) -> Path:
    """返回一道题对应的本地结果文件路径。"""

    return output_dir / f"{item['idx']}.json"


##判断某道题是不是已经处理过了。
def is_processed(path: Path) -> bool:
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
    return bool(answer and answer != "UNKNOWN" and status != "deferred" and reason != "ITEM_TIMEOUT")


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
    """Append runner lifecycle events so long API calls remain observable."""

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
    for path in paths:
        with path.open("a", encoding="utf-8") as file:
            file.write(serialized)
            file.flush()


def write_unfinished_item(output_dir: Path, record: Dict) -> None:
    """Append one resumable timeout record without replacing prior runs."""

    path = output_dir / "unfinished_items.jsonl"
    output_dir.mkdir(parents=True, exist_ok=True)
    with _UNFINISHED_WRITE_LOCK:
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
            file.flush()


def load_progress_trace(output_dir: Path, item: Dict) -> list[Dict[str, Any]]:
    """Rebuild the human trace from runtime events when a solve times out."""

    path = output_dir / f"{item.get('idx')}.events.jsonl"
    if not path.exists():
        return []
    events: list[Dict[str, Any]] = []
    try:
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
            node = "runner"
            stage = "runner"
        events.append(
            {
                "event_type": event_type,
                "node": node,
                "stage": stage,
                "content": content if isinstance(content, dict) else {"value": content},
            }
        )
    return render_trace(events)


##输出顺序固定为答案、题目 idx 和 thinking 求解摘要。
def build_output_record(item: Dict, agent_result: Dict) -> Dict:
    """把 Agent 返回值整理为本地输出记录。"""

    final_response = str(agent_result.get("final_response") or "").strip() or "UNKNOWN"
    record = {
        "final_response": final_response,
        "idx": item.get("idx"),
        "status": str(agent_result.get("status") or "success"),
    }
    for key in (
        "rounds",
        "coverage_status",
        "candidate_lemmas",
        "verified_lemmas",
        "thought_history",
    ):
        if key in agent_result:
            record[key] = agent_result[key]
    return record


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
    parser.add_argument("--input_file", required=True, help="Path to input JSONL.")
    parser.add_argument("--output_dir", required=True, help="Directory for per-problem JSON outputs.")
    parser.add_argument(
        "--only_idx",
        type=int,
        action="append",
        default=None,
        help="Run only the selected input idx values; repeat the option for multiple items.",
    )
    parser.add_argument(
        "--item_timeout_seconds",
        type=float,
        default=MAX_PROBLEM_SECONDS,
        help="Maximum wall-clock time for one problem; capped at 20 minutes.",
    )
    parser.add_argument(
        "--api_timeout_seconds",
        type=float,
        default=MAX_API_REQUEST_SECONDS,
        help="Maximum wall-clock time for one model request; capped at 10 minutes.",
    )
    return parser.parse_args()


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
        """把当前题目的实时事件写入本地日志。"""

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
            metadata={"idx": item["idx"]},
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
    item_timeout_seconds: float = MAX_PROBLEM_SECONDS,
) -> None:
    """在并发和超时控制下处理并保存一道题。"""

    path = result_path(output_dir, item)
    if is_processed(path):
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
        heartbeat_seconds = max(5.0, float(os.environ.get("ITEM_HEARTBEAT_SECONDS", "30")))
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
            grace_seconds = max(
                1.0,
                min(30.0, float(os.environ.get("ITEM_TIMEOUT_GRACE_SECONDS", "10"))),
            )
            try:
                record = await asyncio.wait_for(
                    asyncio.shield(solve_task), timeout=grace_seconds
                )
            except asyncio.TimeoutError:
                progress_trace = load_progress_trace(output_dir, item)
                record = {
                    "final_response": "UNKNOWN",
                    "idx": item.get("idx"),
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
                    "final_response": "UNKNOWN",
                    "idx": item.get("idx"),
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
            record = {
                "final_response": "UNKNOWN",
                "idx": item.get("idx"),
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

    input_path = Path(args.input_file)
    output_dir = Path(args.output_dir)

    items = load_jsonl(input_path)
    if args.only_idx is not None:
        selected = set(args.only_idx)
        items = [item for item in items if item.get("idx") in selected]

    item_timeout_seconds = max(
        1.0, min(MAX_PROBLEM_SECONDS, float(args.item_timeout_seconds))
    )
    api_timeout_seconds = max(
        1.0, min(MAX_API_REQUEST_SECONDS, float(args.api_timeout_seconds))
    )
    client = InternChatClient(
        timeout=api_timeout_seconds,
        max_retries=4,
        event_callback=_client_event_callback,
    )
    agent = ReasoningAgent(client=client)
    semaphore = asyncio.Semaphore(LOCAL_MAX_CONCURRENCY)

    print(f"[runner] loaded={len(items)} max_concurrency={LOCAL_MAX_CONCURRENCY}", flush=True)
    tasks = [
        process_item(
            agent,
            item,
            output_dir,
            semaphore,
            item_timeout_seconds,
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
