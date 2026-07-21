"""按 content_hash 去重。"""

from __future__ import annotations

from typing import Any


def deduplicate_by_hash(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """按 content_hash 字段去重。

    参数:
        records: 待去重的记录列表

    返回:
        (unique_records, duplicate_records) 元组
    """
    seen_hashes: set[str] = set()
    unique: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    for record in records:
        content_hash = record.get("content_hash", "")
        if content_hash and content_hash in seen_hashes:
            duplicates.append(record)
        else:
            if content_hash:
                seen_hashes.add(content_hash)
            unique.append(record)
    return unique, duplicates
