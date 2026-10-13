"""Freeze and run the real competition workflow on answer-free inputs."""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiment.build_math_heuristic_corpus_report import read_jsonl
from llm_client import InternChatClient, configure_request_controller
from main import process_item, _client_event_callback
from math_agent.agent_algorithms.config import load_agent_config
from user_agent import ReasoningAgent


def sanitized_items(rows: list[dict]) -> list[dict]:
    return [{"idx": row["idx"], "problem": row["problem"]} for row in rows]


def file_hashes() -> dict[str, str]:
    files = [ROOT / name for name in ("main.py", "user_agent.py", "llm_client.py", "request_budget.py")]
    files += list((ROOT / "math_agent").rglob("*.py"))
    files.append(ROOT / "math_agent/agent_ability/math_heuristics/library.json")
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(files)}


def snapshot_sources(output_dir: Path, manifest: dict) -> None:
    for relative, expected in manifest["code_sha256"].items():
        source = ROOT / relative
        target = output_dir / "source_snapshot" / relative
        if target.exists():
            if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Corrupt source snapshot: {relative}")
            continue
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Cannot snapshot a changed source: {relative}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


async def run(args: argparse.Namespace) -> None:
    config = load_agent_config()
    if args.config_file:
        overrides = json.loads(args.config_file.read_text(encoding="utf-8"))
        for key, value in overrides.items():
            if not hasattr(config, key) or "api_key" in key:
                raise ValueError(f"Invalid experiment configuration field: {key}")
            setattr(config, key, value)
    config.math_heuristics_enabled = not args.no_hints
    config.intern_max_concurrency = min(config.intern_max_concurrency, args.concurrency)
    rows = read_jsonl(args.input)
    items = sanitized_items(rows)
    if args.only_idx:
        items = [item for item in items if str(item["idx"]) in args.only_idx]
    public_config = {key: value for key, value in asdict(config).items() if "key" not in key.lower()}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"corpus_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
                "code_sha256": file_hashes(), "config": public_config, "indices": [item["idx"] for item in items],
                "concurrency": args.concurrency, "started_at": time.time(), "answer_keys_sent_to_solver": False}
    manifest_path = args.output_dir / "manifest.json"
    if manifest_path.exists():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        for key in ("corpus_sha256", "code_sha256", "config", "indices", "concurrency"):
            if previous.get(key) != manifest[key]:
                raise ValueError(f"Cannot mix versions in an evaluation directory: {key} changed.")
    else:
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    snapshot_sources(args.output_dir, manifest)
    configure_request_controller(max_concurrency=config.intern_max_concurrency,
                                 breaker_threshold=config.intern_rate_limit_breaker,
                                 base_delay=config.intern_rate_limit_base_delay)
    client = InternChatClient(api_key=config.intern_api_key or None, base_url=config.intern_base_url,
                             model=config.intern_model, timeout=config.api_timeout_seconds,
                             max_retries=config.intern_max_retries, event_callback=_client_event_callback)
    agent = ReasoningAgent(client=client, config=config)
    semaphore = asyncio.Semaphore(args.concurrency)
    print(f"[eval] problems={len(items)} hints={config.math_heuristics_enabled} concurrency={args.concurrency}", flush=True)
    await asyncio.gather(*(process_item(agent, item, args.output_dir, semaphore,
                                      config.item_timeout_seconds, config.item_heartbeat_seconds,
                                      config.item_timeout_grace_seconds) for item in items))
    print("[eval] solving finished; grade with math_heuristic_answer_eval.py", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("E:/挑战杯实验/problems_new.jsonl"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--no-hints", action="store_true")
    parser.add_argument("--only-idx", action="append", dest="only_idx")
    parser.add_argument("--config-file", type=Path, help="Explicit ablation overrides; saved in manifest.")
    args = parser.parse_args()
    if args.concurrency < 1:
        parser.error("concurrency must be positive")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
