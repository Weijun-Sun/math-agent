"""Independent bounded enumeration supporting method transfer checks offline."""

from __future__ import annotations

from functools import lru_cache
import hashlib
from itertools import permutations
import json
from pathlib import Path
import time


def generated_numbers(digits: str, max_length: int, *, allow_leading_reduction: bool) -> set[int]:
    levels = {length: set() for length in range(1, max_length+1)}
    levels[1].update(int(digit) for digit in digits if digit != "0")
    for length in range(1, max_length+1):
        for parent in sorted(levels[length]):
            encoded = str(parent)
            for digit in set(digits)-set(encoded):
                if length < max_length:
                    for position in range(length+1):
                        candidate = encoded[:position]+digit+encoded[position:]
                        if candidate[0] != "0" and int(candidate) % parent == 0:
                            levels[len(candidate)].add(int(candidate))
                if (allow_leading_reduction and length+2 <= max_length
                        and digit != "0" and "0" in digits and "0" not in encoded):
                    candidate = int(digit+"0"+encoded)
                    if candidate % parent == 0:
                        levels[length+2].add(candidate)
    return set().union(*levels.values())


def direct_numbers(digits: str, max_length: int, *, allow_leading_reduction: bool) -> set[int]:
    @lru_cache(maxsize=None)
    def valid(value: int) -> bool:
        encoded = str(value)
        if value <= 0 or len(set(encoded)) != len(encoded):
            return False
        if len(encoded) == 1:
            return True
        for position in range(len(encoded)):
            reduced = encoded[:position]+encoded[position+1:]
            if reduced[0] == "0" and not allow_leading_reduction:
                continue
            divisor = int(reduced)
            if divisor and value % divisor == 0 and valid(divisor):
                return True
        return False

    return {int("".join(item)) for length in range(1, max_length+1)
            for item in permutations(digits, length)
            if item[0] != "0" and valid(int("".join(item)))}


def check() -> dict:
    started = time.monotonic()
    records = []
    for digits in ("01234", "02468", "01234567", "0123456789"):
        max_length = min(6, len(digits))
        for reduction in (False, True):
            generated = generated_numbers(digits, max_length, allow_leading_reduction=reduction)
            direct = direct_numbers(digits, max_length, allow_leading_reduction=reduction)
            assert generated == direct
            records.append({"digits": digits, "max_length": max_length,
                            "leading_reduction": reduction, "count": len(direct),
                            "maximum": max(direct), "independent_match": True,
                            "coverage": "Every distinct-digit permutation up to max_length.",
                            "set_sha256": hashlib.sha256(json.dumps(sorted(direct)).encode()).hexdigest()})
    return {"scope": "Independent forward predicates and reverse generation on changed domains. This checks representations, not the competition solver or its 112-answer score.",
            "case_count": len(records), "independent_matches": len(records),
            "elapsed_seconds": round(time.monotonic()-started, 3), "records": records}


if __name__ == "__main__":
    report = check()
    path = Path(__file__).resolve().parents[1] / "output/math_heuristic_small_structure_checks.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
