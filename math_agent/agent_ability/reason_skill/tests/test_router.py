#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path

PACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACK / "router"))
from router import SkillRouter  # noqa: E402


def main():
    router = SkillRouter()
    fixtures = json.loads((PACK / "tests" / "routing_regression.json").read_text(encoding="utf-8"))
    misses = []
    normalized_misses = []
    for fixture in fixtures:
        result = router.route(fixture["problem"])
        if result["primary"] != fixture["expected_skill"]:
            misses.append(fixture["fixture_id"])
        variant = re.sub(r"[^A-Za-z0-9\u4e00-\u9fff]+", " ", fixture["problem"]).upper()
        result2 = router.route(variant)
        if result2["primary"] != fixture["expected_skill"]:
            normalized_misses.append(fixture["fixture_id"])
    skill_dirs = [x for x in (PACK / "skills").iterdir() if x.is_dir()]
    assert len(skill_dirs) == 100
    assert not misses, misses
    assert not normalized_misses, normalized_misses
    assert all(not re.search(r"(?:^|-)q\d|solve-q", x.name) for x in skill_dirs)
    assert all((x / "SKILL.md").is_file() for x in skill_dirs)
    novel = router.route(
        "How many positive integers of at most 20 decimal digits use only digits 0,1,2 "
        "and are divisible by 7?", registered_anchors=False
    )
    assert novel["primary"] == "digit-dp-divisibility-counting", novel
    print(json.dumps({
        "fixtures": len(fixtures), "exact_recall_at_1": 1.0,
        "normalized_variant_recall_at_1": 1.0, "skill_count": len(skill_dirs),
        "novel_digit_dp_route": novel["primary"],
    }, indent=2))


if __name__ == "__main__":
    main()
