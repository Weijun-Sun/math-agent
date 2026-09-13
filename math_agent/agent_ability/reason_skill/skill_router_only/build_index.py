from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from router import _build_v14_description, _first_paragraph, _list_of_str, _safe_json, _safe_read


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a local skill index file.")
    parser.add_argument(
        "--skills_root",
        type=Path,
        default=Path("skill_router_only") / "skill_tree_bundle_v14" / "分类路由框架_v1.4",
    )
    parser.add_argument(
        "--output_file",
        type=Path,
        default=Path("skill_router_only") / "skill_index.jsonl",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    records: list[dict[str, Any]] = []
    for skill_json in sorted(args.skills_root.rglob("skill.json")):
        if "registries" in skill_json.parts:
            continue
        skill_dir = skill_json.parent
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        meta = _safe_json(skill_json)
        skill_id = str(meta.get("id") or skill_dir.name).strip()
        name = str(meta.get("name") or skill_dir.name).strip()
        domain = str(meta.get("domain") or "").strip()
        unit = str(meta.get("unit") or "").strip()
        keywords = _list_of_str(meta.get("keywords"))
        base_methods = _list_of_str(meta.get("base_methods"))
        cards_value = meta.get("cards") if isinstance(meta.get("cards"), list) else []
        card_names = [
            str(card.get("name") or "").strip()
            for card in cards_value
            if isinstance(card, dict) and str(card.get("name") or "").strip()
        ]
        record = {
            "id": skill_id,
            "name": name,
            "path": skill_md.resolve().relative_to(args.skills_root.resolve()).as_posix(),
            "domain": domain,
            "unit": unit,
            "keywords": keywords,
            "base_methods": base_methods,
            "card_names": card_names,
            "description": _build_v14_description(
                skill_md,
                domain=domain,
                unit=unit,
                keywords=keywords,
                base_methods=base_methods,
                card_names=card_names,
            ),
        }
        records.append(record)

    args.output_file.parent.mkdir(parents=True, exist_ok=True)
    with args.output_file.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"saved={args.output_file} count={len(records)}")


if __name__ == "__main__":
    main()
