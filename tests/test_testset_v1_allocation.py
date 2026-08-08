import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ALLOCATION = ROOT / "data" / "eval_datasets" / "testset_v1" / "allocation.json"
PROFILE = ROOT / "data" / "eval_datasets" / "testset_v1" / "contest_distribution.json"


def load_allocation():
    return json.loads(ALLOCATION.read_text(encoding="utf-8"))


def test_frozen_profile_evidence_and_hash():
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    assert profile["status"] == "frozen"
    assert profile["total"] == 112
    assert profile["category_count"] == 18
    assert len(profile["evidence"]) == 2
    assert all(len(item["sha256"]) == 64 for item in profile["evidence"])


def test_allocation_is_exactly_reproducible():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "testset_v1" / "freeze_allocation.py"), "--check"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr or result.stdout


def test_contest_distribution_and_target_totals():
    payload = load_allocation()
    rows = payload["allocations"]
    assert len(rows) == 18
    assert sum(row["contest_count"] for row in rows) == 112
    assert sum(row["target_count"] for row in rows) == 2000


def test_module_names_and_slugs_are_unique():
    rows = load_allocation()["allocations"]
    assert len({row["module"] for row in rows}) == 18
    assert len({row["module_slug"] for row in rows}) == 18
    assert [row["order"] for row in rows] == list(range(1, 19))


def test_frozen_hamilton_allocation():
    payload = load_allocation()
    rows = payload["allocations"]
    expected = {
        "离散数学": 429,
        "数值分析": 232,
        "测度积分": 196,
        "微分几何": 161,
        "概率论": 143,
        "抽象代数": 143,
        "随机过程": 125,
        "复分析": 125,
        "常微分方程": 89,
        "统计推断": 71,
        "泛函分析": 71,
        "线性回归": 54,
        "偏微分方程": 53,
        "非基础及进阶课程": 36,
        "高等代数": 18,
        "运筹学": 18,
        "数学分析": 18,
        "拓扑学": 18,
    }
    assert {row["module"]: row["target_count"] for row in rows} == expected
    for row in rows:
        exact = Fraction(2000 * row["contest_count"], 112)
        assert abs(row["target_count"] - exact) < 1
