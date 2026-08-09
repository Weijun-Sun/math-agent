"""Run extraction-only batches with durable per-item outputs.

This runner deliberately loads the project .env key before importing the local
client. That prevents a stale parent-shell INTERN_API_KEY from silently taking
precedence over the configured local key.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load_dotenv_values(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", action="append", required=True, type=Path)
    parser.add_argument("--output-dir", action="append", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--max-attempts", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=1200.0)
    parser.add_argument("--resume", action="store_true")
    return parser.parse_args()


def load_items(path: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle):
            if not line.strip():
                continue
            item = json.loads(line)
            item.setdefault("idx", line_number)
            items.append(item)
    return items


def is_finished(path: Path) -> bool:
    if not path.exists() or path.stat().st_size <= 0:
        return False
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return False
    return isinstance(record, dict) and "diagnostics" in record


class BatchWriter:
    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.events_path = self.output_dir / "requests.events.jsonl"
        self.lock = threading.Lock()

    def event(self, event_type: str, **payload: Any) -> None:
        record = {"event": event_type, "timestamp": time.time(), **payload}
        with self.lock:
            with self.events_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
                handle.flush()

    def result(self, idx: int, record: dict[str, Any]) -> None:
        path = self.output_dir / f"{idx}.json"
        with self.lock:
            path.write_text(
                json.dumps(record, ensure_ascii=False, indent=2, default=str) + "\n",
                encoding="utf-8",
            )


def run_batch(
    *,
    input_path: Path,
    output_dir: Path,
    workers: int,
    max_tokens: int,
    max_attempts: int,
    timeout: float,
    resume: bool,
) -> dict[str, Any]:
    # Imports happen after the caller has loaded the configured local key and
    # request concurrency into the process environment.
    from llm_client import InternChatClient
    from math_agent.agent_algorithms.openai_math.bootstrap import build_environment
    from math_agent.agent_algorithms.openai_math.config import AgentConfig
    from math_agent.agent_algorithms.openai_math.nodes.extract import extract_problem_node
    from math_agent.agent_algorithms.openai_math.state import initial_solve_state

    items = load_items(input_path)
    writer = BatchWriter(output_dir)
    started = time.time()

    def client_event(event_type: str, payload: dict[str, Any]) -> None:
        writer.event(event_type, payload=payload)

    client = InternChatClient(
        timeout=timeout,
        max_retries=1,
        event_callback=client_event,
    )
    env = build_environment(
        client,
        AgentConfig(
            extractor_max_tokens=max_tokens,
            extractor_max_attempts=max(1, min(max_attempts, 2)),
        ),
    )
    writer.event(
        "run_started",
        input=str(input_path),
        count=len(items),
        workers=workers,
        model=client.model,
    )

    def run_one(position_item: tuple[int, dict[str, Any]]) -> dict[str, Any]:
        position, item = position_item
        idx = int(item["idx"])
        path = output_dir / f"{idx}.json"
        if resume and is_finished(path):
            return {"idx": idx, "position": position, "status": "skipped"}
        item_started = time.time()
        writer.event("item_started", idx=idx, position=position)
        try:
            state = {
                "problem": str(item.get("problem") or ""),
                "metadata": item,
                "solve_state": initial_solve_state(
                    {"idx": idx}, session_id=f"extract-{output_dir.name}-{idx}"
                ),
            }
            result = extract_problem_node(env, state)
            trace = result.get("trace") or []
            diagnostics = (
                trace[-1].get("content", {})
                if trace and isinstance(trace[-1], dict)
                else {}
            )
            record = {
                "idx": idx,
                "position": position,
                "elapsed_seconds": round(time.time() - item_started, 3),
                "parsed": result.get("solve_state", {}).get("parsed", {}),
                "diagnostics": diagnostics,
                "trace": trace,
            }
            writer.result(idx, record)
            parse_ok = bool(diagnostics.get("parse_ok"))
            writer.event(
                "item_finished",
                idx=idx,
                position=position,
                parse_ok=parse_ok,
                elapsed_seconds=record["elapsed_seconds"],
            )
            return {"idx": idx, "parse_ok": parse_ok, "status": "finished"}
        except Exception as exc:  # Keep the batch moving after one bad item.
            error = f"{type(exc).__name__}: {exc}"
            record = {
                "idx": idx,
                "position": position,
                "elapsed_seconds": round(time.time() - item_started, 3),
                "error": error,
            }
            writer.result(idx, record)
            writer.event("item_failed", idx=idx, position=position, error=error)
            return {"idx": idx, "status": "failed", "error": error}

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        futures = [
            executor.submit(run_one, (position, item))
            for position, item in enumerate(items, start=1)
        ]
        for future in as_completed(futures):
            results.append(future.result())

    results.sort(key=lambda row: row["idx"])
    summary = {
        "input": str(input_path),
        "output_dir": str(output_dir),
        "count": len(items),
        "workers": workers,
        "model": client.model,
        "elapsed_seconds": round(time.time() - started, 3),
        "finished_count": sum(row["status"] == "finished" for row in results),
        "skipped_count": sum(row["status"] == "skipped" for row in results),
        "failed_count": sum(row["status"] == "failed" for row in results),
        "parse_ok_count": sum(bool(row.get("parse_ok")) for row in results),
        "results": results,
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    writer.event("run_finished", **{key: summary[key] for key in (
        "count", "finished_count", "skipped_count", "failed_count", "parse_ok_count",
    )})
    return summary


def main() -> None:
    args = parse_args()
    if len(args.input) != len(args.output_dir):
        raise SystemExit("--input and --output-dir must have the same number of values")

    dotenv = load_dotenv_values(ROOT / ".env")
    # Local experiment policy: use the repository-configured key explicitly.
    # The official competition entry does not use this script or this key.
    if dotenv.get("INTERN_API_KEY"):
        os.environ["INTERN_API_KEY"] = dotenv["INTERN_API_KEY"]
    if dotenv.get("INTERN_MODEL") and not os.environ.get("INTERN_MODEL"):
        os.environ["INTERN_MODEL"] = dotenv["INTERN_MODEL"]
    os.environ["LLM_MAX_CONCURRENCY"] = str(max(1, args.workers))

    for input_path, output_dir in zip(args.input, args.output_dir):
        summary = run_batch(
            input_path=input_path if input_path.is_absolute() else ROOT / input_path,
            output_dir=output_dir if output_dir.is_absolute() else ROOT / output_dir,
            workers=max(1, args.workers),
            max_tokens=args.max_tokens,
            max_attempts=args.max_attempts,
            timeout=args.timeout,
            resume=args.resume,
        )
        print(json.dumps({key: summary[key] for key in (
            "input", "count", "workers", "finished_count", "skipped_count",
            "failed_count", "parse_ok_count", "elapsed_seconds",
        )}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
