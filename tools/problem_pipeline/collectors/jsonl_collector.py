"""最小 JSONL 导入：读取 → 归一化 → 去重 → 校验 → 写出。

collect 命令的核心实现，将外部 JSONL 转为标准 ProblemRecord 格式。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.problem_pipeline.deduplicate import deduplicate_by_hash
from tools.problem_pipeline.normalize import (
    compute_content_hash,
    normalize_problem_text,
    normalize_subfield,
    normalize_subject,
)
from tools.problem_pipeline.validate import validate_problem_record


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    """读取 JSONL 文件，返回 dict 列表。"""
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    """写出 JSONL 文件，UTF-8 编码，不转义中文。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _normalize_record(raw: dict[str, Any], seq: int) -> dict[str, Any]:
    """将原始 JSONL 行归一化为 ProblemRecord 格式的 dict。"""
    problem_text = normalize_problem_text(raw.get("problem", ""))
    content_hash = compute_content_hash(problem_text)

    subject_raw = raw.get("subject", "unknown")
    subject = normalize_subject(subject_raw)

    subfield_raw = raw.get("subfield", "")
    if subfield_raw:
        subfield = normalize_subfield(subfield_raw, subject)
    else:
        subfield = "general"

    answer = raw.get("answer", "")
    source = raw.get("source", {})
    if not isinstance(source, dict):
        source = {"name": str(source)}

    # 答案缺失或来源不明 → unverified
    verification_status = raw.get("verification_status", "")
    if not verification_status:
        verification_status = "verified" if answer and source.get("name") else "unverified"

    source_id = raw.get("id", f"imported:{seq}")

    return {
        "id": source_id,
        "problem": problem_text,
        "answer": answer,
        "subject": subject,
        "subfield": subfield,
        "difficulty": raw.get("difficulty", "medium"),
        "tags": list(raw.get("tags", [])),
        "source": {
            "name": source.get("name", ""),
            "url": source.get("url", ""),
            "license": source.get("license", ""),
            "collected_at": source.get("collected_at", ""),
        },
        "content_hash": content_hash,
        "verification_status": verification_status,
    }


def collect_jsonl(input_path: Path, output_path: Path) -> dict[str, Any]:
    """读取外部 JSONL → 归一化 → 去重 → 校验 → 写出 imported.jsonl。

    参数:
        input_path: 输入 JSONL 文件路径
        output_path: 输出 JSONL 文件路径

    返回:
        统计摘要 dict，包含 total/unique/duplicates/valid/invalid 计数
    """
    raw_records = _read_jsonl(input_path)

    normalized: list[dict[str, Any]] = []
    for seq, raw in enumerate(raw_records):
        normalized.append(_normalize_record(raw, seq))

    unique_records, duplicate_records = deduplicate_by_hash(normalized)

    valid_records: list[dict[str, Any]] = []
    invalid_records: list[dict[str, Any]] = []
    for record in unique_records:
        is_valid, _ = validate_problem_record(record)
        if is_valid:
            valid_records.append(record)
        else:
            invalid_records.append(record)

    _write_jsonl(output_path, valid_records)

    return {
        "input_path": str(input_path),
        "output_path": str(output_path),
        "total": len(raw_records),
        "unique": len(unique_records),
        "duplicates": len(duplicate_records),
        "valid": len(valid_records),
        "invalid": len(invalid_records),
    }
