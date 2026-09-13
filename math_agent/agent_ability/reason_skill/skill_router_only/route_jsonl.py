from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any
from concurrent.futures import ThreadPoolExecutor, as_completed

from router import (
    InternChatClientLite,
    SkillRouterAgent,
    load_input_jsonl,
    write_jsonl,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Route math problems to skills only.")
    parser.add_argument(
        "--input_file",
        type=Path,
        required=True,
        help="Input JSONL file with idx/subject/problem fields.",
    )
    parser.add_argument(
        "--output_file",
        type=Path,
        required=True,
        help="Output JSONL file for routing results.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of items to route.",
    )
    parser.add_argument(
        "--skills_root",
        type=Path,
        default=Path("skill_router_only") / "skill_tree_bundle_v14" / "分类路由框架_v1.4",
        help="Root directory of the v1.4 skill tree.",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=4,
        help="Number of items to route in parallel.",
    )
    return parser.parse_args()


def _route_one(router: SkillRouterAgent, item: dict[str, Any]) -> dict[str, Any]:
    routed = router.route(str(item.get("problem") or ""))
    return {
        "idx": item.get("idx"),
        "subject": item.get("subject"),
        "routing_method": routed.get("routing_method", ""),
        "selected_skills": routed.get("selected_skills", []),
        "route_passes": routed.get("route_passes", []),
    }


def main() -> None:
    args = parse_args()
    items = load_input_jsonl(args.input_file, max(1, int(args.limit)))

    client = InternChatClientLite()
    router = SkillRouterAgent(client, skills_root=args.skills_root)

    max_workers = max(1, int(args.concurrency))
    args.output_file.parent.mkdir(parents=True, exist_ok=True)
    with args.output_file.open("w", encoding="utf-8") as output_file:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(_route_one, router, item): index
                for index, item in enumerate(items)
            }
            for future in as_completed(future_map):
                record = future.result()
                selected = [skill.get("name", "") for skill in record["selected_skills"]]
                output_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                output_file.flush()
                print(f"idx={record['idx']} -> {selected}", flush=True)

    print(f"saved={args.output_file}")


if __name__ == "__main__":
    main()
