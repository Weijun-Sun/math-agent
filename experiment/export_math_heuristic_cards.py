"""Create a readable offline card catalog with source provenance."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from math_agent.agent_ability.math_heuristics.router import index


def export(path: Path) -> None:
    annotations = json.loads((ROOT / "experiment/math_heuristic_annotations.json").read_text(encoding="utf-8"))
    parts = ["# 数学方法卡片与来源\n\n生产卡片不含题号和答案。下列来源仅用于离线复核方法适用性，不代表对应题目已完整求解。\n"]
    for skill in index().skills:
        sources = [str(row["idx"]) for row in annotations["problems"] if skill["name"] in row["methods"]]
        parts.extend([
            f"\n## {skill['name']}\n\n{skill['description']}\n",
            f"\n核心思想：{skill['idea']}\n",
            "\n思考启发：\n\n" + "\n".join("- " + question for question in skill["questions"]) + "\n",
            f"\n适用边界：{skill['caution']}\n",
            "\n触发词：" + "、".join(skill["triggers"]) + "\n",
            "\n离线来源题：" + ", ".join(sources) + "\n",
        ])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(parts), encoding="utf-8")


if __name__ == "__main__":
    path = ROOT / "output/math_heuristic_cards.md"
    export(path)
    print(path)
