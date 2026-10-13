"""Interleaved, answer-blind ablations sharing one provider admission gate."""
from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
from dataclasses import asdict, fields
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiment.math_heuristic_solver_eval import file_hashes, sanitized_items, snapshot_sources
from llm_client import InternChatClient, configure_request_controller
from main import process_item, _client_event_callback
from math_agent.agent_algorithms.config import load_agent_config
from user_agent import ReasoningAgent

WORKFLOW_VERSION = "direct_reasoning_v1"

# Historical baseline/single_fast arms require their frozen old solver. They
# must not silently become identical configurations after understanding removal.
ARMS = {
    "direct_reasoning": {},
    "ensemble_four": {"ensemble_enabled": True},
    "direct_reasoning_compact": {"reasoner_compact_tool_call": True},
    "direct_reasoning_compute": {"compute_single_fast": True},
    "direct_reasoning_bounded": {"compute_single_fast": True, "compute_bounded_contract": True},
    "direct_reasoning_certificate": {"coverage_certificate_audit": True},
    "direct_reasoning_long": {"reasoner_max_tokens": 10000},
    "direct_reasoning_economy": {"proof_economy_enabled": True},
    "direct_reasoning_deadline": {"strict_action_deadline": True},
    "direct_reasoning_combined": {"proof_economy_enabled": True, "strict_action_deadline": True},
    "direct_reasoning_fast": {"fast_first_solve": True},
    "direct_reasoning_fast_economy": {"fast_first_solve": True, "proof_economy_enabled": True},
    "direct_reasoning_fast_control": {"fast_first_solve": True, "control_feedback_in_messages": True},
    "direct_reasoning_fast_compute": {"fast_first_solve": True, "compute_single_fast": True},
    "direct_reasoning_fast_all": {"fast_first_solve": True, "proof_economy_enabled": True,
                                  "control_feedback_in_messages": True, "compute_single_fast": True,
                                  "strict_action_deadline": True},
}


@contextmanager
def evaluation_lock(path):
    """Prevent separate evaluators from bypassing the shared admission gate."""
    with path.open("a+b") as handle:
        handle.seek(0, 2)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Another ablation evaluator is running. Put all arms in one invocation "
                               "so they share the provider admission gate.") from exc
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def apply_arm_overrides(config, arm):
    """Reject obsolete or misspelled fields instead of adding dead attributes."""
    allowed = {field.name for field in fields(config)}
    if arm not in ARMS:
        raise ValueError(f"Unknown current workflow arm: {arm}. Historical arms require frozen source.")
    config.ensemble_enabled = False
    for name, value in ARMS[arm].items():
        if name not in allowed or "key" in name.lower():
            raise ValueError(f"Invalid experiment configuration field: {arm}/{name}")
        setattr(config, name, value)
    return config


async def run(args):
    rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    items = sanitized_items(rows)
    if args.only_idx:
        items = [item for item in items if str(item["idx"]) in args.only_idx]
    hashes = file_hashes()
    # Freeze the runner as well as the solver so future resume uses the same
    # arm definitions and manifest validation, rather than a changed script.
    for name in ("competition_ablation.py", "math_heuristic_solver_eval.py", "build_math_heuristic_corpus_report.py"):
        path = ROOT / "experiment" / name
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    provider_concurrency = args.provider_concurrency or args.concurrency
    configure_request_controller(max_concurrency=provider_concurrency)
    configs, agents = {}, {}
    for arm in args.arms:
        config = apply_arm_overrides(load_agent_config(), arm)
        config.intern_max_concurrency = provider_concurrency
        configs[arm] = config
        directory = args.output_root / arm
        directory.mkdir(parents=True, exist_ok=True)
        manifest = {
            "corpus_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
            "code_sha256": hashes,
            "config": {k: v for k, v in asdict(config).items() if "key" not in k.lower()},
            "indices": [i["idx"] for i in items], "arm": arm,
            "workflow_version": WORKFLOW_VERSION, "arm_overrides": dict(ARMS[arm]),
            "concurrency": args.concurrency, "shared_provider_gate": True,
            "provider_concurrency": provider_concurrency,
            "seed": args.seed, "started_at": time.time(), "answer_keys_sent_to_solver": False,
        }
        path = directory / "manifest.json"
        if path.exists():
            previous = json.loads(path.read_text(encoding="utf-8"))
            for key in ("corpus_sha256", "code_sha256", "config", "indices", "concurrency", "seed",
                        "workflow_version", "arm_overrides", "provider_concurrency"):
                if previous.get(key) != manifest[key]:
                    raise ValueError(f"Cannot resume changed experiment: {arm}/{key}")
        else:
            path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        snapshot_sources(directory, manifest)
        client = InternChatClient(api_key=config.intern_api_key, base_url=config.intern_base_url,
                                  model=config.intern_model, timeout=config.api_timeout_seconds,
                                  max_retries=config.intern_max_retries, event_callback=_client_event_callback)
        agents[arm] = ReasoningAgent(client=client, config=config)
    # Rotate arm order per problem and shuffle problem order without inspecting
    # answers. All request roles use the same controller, including auxiliary calls.
    queue = asyncio.Queue()
    random.Random(args.seed).shuffle(items)
    for index, item in enumerate(items):
        order = args.arms[index % len(args.arms):] + args.arms[:index % len(args.arms)]
        for arm in order:
            queue.put_nowait((arm, item))
    async def worker():
        while not queue.empty():
            arm, item = queue.get_nowait()
            config = configs[arm]
            print(f"[ablation] arm={arm} idx={item['idx']}", flush=True)
            await process_item(agents[arm], item, args.output_root / arm, asyncio.Semaphore(1),
                               config.item_timeout_seconds, config.item_heartbeat_seconds,
                               config.item_timeout_grace_seconds)
            queue.task_done()
    await asyncio.gather(*(worker() for _ in range(args.concurrency)))
    print("[ablation] complete", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--concurrency", type=int, default=6)
    parser.add_argument("--provider-concurrency", type=int, help="Shared physical request limit; independent of concurrent problems.")
    parser.add_argument("--arms", nargs="+", choices=ARMS,
                        default=["direct_reasoning", "direct_reasoning_fast", "direct_reasoning_long"])
    parser.add_argument("--only-idx", action="append")
    parser.add_argument("--seed", type=int, default=20261013)
    args = parser.parse_args()
    if args.concurrency < 1:
        parser.error("concurrency must be positive")
    with evaluation_lock(ROOT / ".competition_ablation.lock"):
        asyncio.run(run(args))
