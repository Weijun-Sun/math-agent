from __future__ import annotations

import json
import re
from typing import Any, Callable


ANSWER_PATTERNS = [
    re.compile(r"FINAL_ANSWER\s*[:：]?\s*([^\n]+)", re.IGNORECASE),
    re.compile(r"FINAL ANSWER\s*[:：]?\s*([^\n]+)", re.IGNORECASE),
    re.compile(r"ANSWER\s*[:：]?\s*([^\n]+)", re.IGNORECASE),
    re.compile(r"答案\s*[:：]?\s*([^\n]+)", re.IGNORECASE),
    re.compile(r"最终答案\s*[:：]?\s*([^\n]+)", re.IGNORECASE),
]


def structured_extract(text: Any, route: Any = None) -> tuple[str, str]:
    raw = answer_protocol_block(str(text))
    if not raw:
        return "", ""
    parts = parse_answer_protocol_parts(raw)
    if not parts:
        return raw.strip(), sanitize(raw)
    expected_count = _route_part_count(route, max(parts))
    formatted_parts = []
    for part_id in range(1, expected_count + 1):
        value = sanitize(parts.get(part_id, ""))
        if not value:
            value = "UNKNOWN"
        formatted_parts.append((part_id, value))
    if _route_is_multi_part(route) or expected_count > 1:
        answer = "\n".join(f"{part_id}. {value}" for part_id, value in formatted_parts)
    else:
        answer = formatted_parts[0][1]
    return raw.strip(), sanitize(answer)


def json_repair(text: Any) -> dict[str, Any] | None:
    candidate = extract_json_object(str(text))
    return candidate if isinstance(candidate, dict) else None


def explicit_marker_extract(text: Any, route: Any = None) -> tuple[str, str]:
    response = str(text)

    json_payload = json_repair(response)
    if json_payload:
        extracted = _answer_from_json_payload(json_payload, route)
        if extracted:
            return response.strip(), extracted

    conclusions = _extract_marked_conclusions(response, route)
    if conclusions:
        if _route_is_multi_part(route):
            answer = "\n".join(f"{item['part_id']}. {item['conclusion']}" for item in conclusions)
        else:
            answer = conclusions[0]["conclusion"]
        return response.strip(), sanitize(answer)

    raw_lines = [line.strip() for line in response.splitlines() if line.strip()]
    if not raw_lines:
        return "", ""
    best = _best_fragment(response)
    if best:
        return response.strip(), sanitize(best)
    return "", ""


def llm_recovery(
    problem: str,
    raw_text: str,
    route: Any = None,
    recover_fn: Callable[[str], str] | None = None,
) -> tuple[str, str]:
    if recover_fn is None:
        return "", ""
    prompt = (
        "你是答案恢复器。请只输出结构化后的最终答案，不要解释。\n\n"
        f"题目:\n{problem}\n\n"
        f"原始文本:\n{raw_text}\n\n"
        f"答案格式: {getattr(route, 'answer_format', 'auto') if route is not None else 'auto'}\n"
        "如果是多小问，请按 1. / 2. / 3. 编号输出；如果是单问，只输出最终答案本身。"
    )
    recovered = recover_fn(prompt)
    if not recovered:
        return "", ""
    raw, answer = structured_extract(recovered, route)
    if answer:
        return raw or recovered.strip(), answer
    _, answer = explicit_marker_extract(recovered, route)
    if answer:
        return recovered.strip(), answer
    return recovered.strip(), sanitize(recovered)


def extract_final_answer_details(
    text: Any,
    route: Any = None,
    *,
    problem: str = "",
    recover_fn: Callable[[str], str] | None = None,
) -> tuple[str, str]:
    raw, answer = structured_extract(text, route)
    if answer:
        return raw, answer
    json_payload = json_repair(text)
    if json_payload:
        extracted = _answer_from_json_payload(json_payload, route)
        if extracted:
            return str(text).strip(), extracted
    raw, answer = explicit_marker_extract(text, route)
    if answer:
        return raw, answer
    if recover_fn is not None:
        raw, answer = llm_recovery(problem, str(text), route, recover_fn)
        if answer:
            return raw, answer
    return "", ""


def answer_protocol_block(text: str) -> str:
    match = re.search(r"\[\[ANSWER_BEGIN\]\](.*?)\[\[ANSWER_END\]\]", text, flags=re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else ""


def parse_answer_protocol_parts(block: str) -> dict[int, str]:
    pattern = re.compile(r"\[\[PART_(\d+)\]\]", flags=re.IGNORECASE)
    matches = list(pattern.finditer(block))
    if not matches:
        cleaned = sanitize(block)
        return {1: cleaned} if cleaned else {}
    parts: dict[int, str] = {}
    for index, match in enumerate(matches):
        part_id = _safe_int(match.group(1), index + 1)
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(block)
        value = sanitize(block[start:end].strip())
        if part_id > 0:
            parts[part_id] = value
    return parts


def extract_json_object(text: str) -> Any:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)
    candidates = [stripped]
    for match in re.finditer(r"```(?:json)?\s*(.*?)```", stripped, flags=re.IGNORECASE | re.DOTALL):
        block = match.group(1).strip()
        if block:
            candidates.append(block)

    balanced_candidates = []
    depth = 0
    start_idx = None
    in_string = False
    escape = False
    for index, char in enumerate(stripped):
        if escape:
            escape = False
            continue
        if char == "\\":
            escape = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == "{":
            if depth == 0:
                start_idx = index
            depth += 1
        elif char == "}" and depth > 0:
            depth -= 1
            if depth == 0 and start_idx is not None:
                balanced_candidates.append(stripped[start_idx : index + 1])
                start_idx = None

    candidate_scores: list[tuple[int, int, str, Any]] = []
    preferred_keys = {
        "action",
        "decision_summary",
        "plan",
        "current_step",
        "status",
        "method",
        "confidence",
        "derived_conclusions",
        "open_questions",
        "notes",
        "tool_requests",
        "final_answer",
        "answer",
        "candidate_answer",
        "result",
        "conclusion",
    }
    for candidate in candidates + [item for item in balanced_candidates if item not in candidates]:
        try:
            parsed = json.loads(candidate)
        except Exception:
            continue
        if isinstance(parsed, dict):
            keys = set(parsed.keys())
            score = len(keys) * 2
            score += sum(8 for key in preferred_keys if key in keys)
            score += 6 if {"action", "tool_requests"} <= keys else 0
            score += 6 if {"final_answer", "answer"} & keys else 0
            score += 4 if "derived_conclusions" in keys else 0
            score += 1 if len(candidate) > 0 else 0
            candidate_scores.append((score, len(candidate), candidate, parsed))
        else:
            candidate_scores.append((0, len(candidate), candidate, parsed))
    if candidate_scores:
        candidate_scores.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return candidate_scores[0][3]
    return None


def sanitize(value: Any) -> str:
    text = str(value or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return ""
    if _is_placeholder(text):
        return ""
    if text.startswith("```"):
        text = re.sub(r"^```(?:[a-zA-Z0-9_-]+)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    text = text.replace("\\,", "")
    text = text.strip("`*_，,。;；")
    if text.startswith("$$") and text.endswith("$$") and len(text) >= 4:
        text = text[2:-2].strip()
    elif text.startswith("$") and text.endswith("$") and len(text) >= 2:
        text = text[1:-1].strip()
    text = re.sub(r"^\\\(|\\\)$", "", text).strip()
    text = re.sub(r"^\\\[|\\\]$", "", text).strip()
    if _looks_like_structured_answer(text):
        return text
    return text


def _answer_from_json_payload(payload: dict[str, Any], route: Any = None) -> str:
    for key in ("final_answer", "answer", "candidate_answer", "result", "conclusion"):
        value = payload.get(key)
        if isinstance(value, str):
            cleaned = sanitize(value)
            if cleaned:
                return cleaned
        elif value not in (None, [], {}):
            cleaned = sanitize(value)
            if cleaned:
                return cleaned

    derived = payload.get("derived_conclusions")
    if isinstance(derived, list) and derived:
        parts: dict[int, str] = {}
        for index, item in enumerate(derived, start=1):
            if not isinstance(item, dict):
                continue
            part_id = _safe_int(item.get("part_id"), index)
            conclusion = sanitize(item.get("conclusion"))
            if conclusion:
                parts[part_id] = conclusion
        if parts:
            if _route_is_multi_part(route) or len(parts) > 1:
                return "\n".join(f"{part_id}. {parts[part_id]}" for part_id in sorted(parts))
            return parts[min(parts)]
    return ""


def _extract_marked_conclusions(response: str, route: Any = None) -> list[dict[str, Any]]:
    conclusions: dict[int, dict[str, Any]] = {}

    def add_conclusion(part_id: int, conclusion: str, overwrite: bool = False) -> None:
        if part_id <= 0:
            return
        cleaned = _best_fragment(conclusion)
        if not cleaned:
            return
        score = _score_fragment(cleaned)
        current = conclusions.get(part_id)
        current_score = int(current.get("score", -10)) if current else -10
        current_text = str(current.get("conclusion", "")) if current else ""
        if part_id not in conclusions or score > current_score or (overwrite and score == current_score and len(cleaned) >= len(current_text)):
            conclusions[part_id] = {"part_id": part_id, "conclusion": cleaned, "score": score}

    line_patterns = [
        re.compile(r"(?im)^\s*(?:[\*\-]\s*)?(?:Part\s+(\d+)\s+)?(?:Result|Final Answer|Final answer|The answer|Answer|Conclusion)\s*[:：]\s*(.+?)\s*$"),
        re.compile(r"(?im)^\s*(?:[\*\-]\s*)?(?:So\s+)?Part\s+(\d+)'s?\s+answer\s+is\s+(.+?)\s*$"),
    ]
    for pattern in line_patterns:
        for match in pattern.finditer(response):
            part_id = _safe_int(match.group(1), 1)
            conclusion = next((group for group in match.groups()[1:] if group), "")
            if conclusion:
                add_conclusion(part_id, conclusion, overwrite=True)

    block_markers = ["The answer is", "Final Answer", "Final answer", "Answer", "Result", "Conclusion"]
    lines = response.splitlines()
    for idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line:
            continue
        line_lower = line.lower()
        marker = next((item for item in block_markers if item.lower() in line_lower), "")
        if not marker:
            continue
        after = line[line_lower.find(marker.lower()) + len(marker) :].lstrip()
        if after.startswith(":") or after.startswith("："):
            after = after[1:].lstrip()
        block = after
        if not block:
            collected = []
            for follower in lines[idx + 1 : idx + 4]:
                follower_text = follower.strip()
                if not follower_text:
                    if collected:
                        break
                    continue
                if re.match(r"(?i)^(?:part\s+\d+|result|final answer|answer|conclusion)\b", follower_text):
                    break
                collected.append(follower_text)
            block = " ".join(collected)
        if not block:
            continue
        if _route_is_multi_part(route) and "part" not in marker.lower() and len(conclusions) >= _route_part_count(route, len(conclusions)):
            continue
        part_id = 1 if not _route_is_multi_part(route) else min(len(conclusions) + 1, _route_part_count(route, len(conclusions) + 1))
        add_conclusion(part_id, block, overwrite=False)

    if not conclusions:
        return []
    ordered = []
    for part_id in sorted(conclusions):
        ordered.append({"part_id": part_id, "conclusion": conclusions[part_id]["conclusion"]})
    return ordered


def _best_fragment(text: str) -> str:
    cleaned = _strip_wrappers(text)
    if not cleaned:
        return ""
    fragments = [cleaned]
    if "->" in cleaned or "=>" in cleaned:
        fragments.extend(piece.strip() for piece in re.split(r"\s*(?:->|=>)\s*", cleaned) if piece.strip())
    if "=" in cleaned:
        fragments.extend(piece.strip() for piece in re.split(r"\s*=\s*", cleaned) if piece.strip())
    fragments.extend(piece.strip() for piece in re.split(r"[。\.\n;；]", cleaned) if piece.strip())
    best = ""
    best_score = -10**9
    for fragment in fragments:
        score = _score_fragment(fragment)
        if score > best_score or (score == best_score and len(fragment) < len(best)):
            best = fragment
            best_score = score
    return _strip_wrappers(best)


def _strip_wrappers(text: str) -> str:
    value = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    value = re.sub(r"^```(?:[a-zA-Z0-9_-]+)?\s*", "", value)
    value = re.sub(r"\s*```$", "", value).strip()
    value = value.replace("\\,", "")
    value = value.strip("`*_，,。;；")
    if value.startswith("$$") and value.endswith("$$") and len(value) >= 4:
        value = value[2:-2].strip()
    elif value.startswith("$") and value.endswith("$") and len(value) >= 2:
        value = value[1:-1].strip()
    value = re.sub(r"^\\\(|\\\)$", "", value).strip()
    value = re.sub(r"^\\\[|\\\]$", "", value).strip()
    return value


def _score_fragment(text: str) -> int:
    cleaned = re.sub(r"\s+", " ", text.strip())
    if not cleaned:
        return -10**9
    lowered = cleaned.lower()
    if _is_placeholder(cleaned):
        return -10**9
    score = 0
    math_tokens = ["\\frac", "\\sum", "\\ln", "\\sin", "\\cos", "\\tan", "\\cot", "^", "=", "sqrt", "/", "(", ")", "{", "}", "[", "]"]
    score += sum(1 for token in math_tokens if token in cleaned)
    if re.search(r"\d", cleaned):
        score += 1
    bad_phrases = [
        "let me check",
        "alternatively",
        "therefore",
        "final answer is",
        "the answer is",
        "answer is",
        "is better expressed as",
        "i think",
        "maybe",
        "perhaps",
        "we get",
        "thus",
        "however",
    ]
    for phrase in bad_phrases:
        if phrase in lowered:
            score -= 2
    if len(cleaned) > 220:
        score -= 1
    return score


def _looks_like_structured_answer(text: str) -> bool:
    return bool(
        re.fullmatch(
            r"[\{\[\(]?\s*[+\-]?\d+(?:\.\d+)?(?:\s*/\s*[+\-]?\d+(?:\.\d+)?)?(\s*[,，]\s*[+\-]?\d+(?:\.\d+)?(?:\s*/\s*[+\-]?\d+(?:\.\d+)?)?)+\s*[\}\]\)]?",
            text,
        )
        or re.fullmatch(r"[\[\(]\s*[+\-]?\d+(?:\.\d+)?\s*,\s*[+\-]?\d+(?:\.\d+)?\s*[\]\)]", text)
    )


def _is_placeholder(value: str) -> bool:
    lowered = value.lower()
    compact = re.sub(r"\s+", " ", lowered).strip()
    markers = [
        "<final answer>",
        "<final_answer>",
        "<answer>",
        "[answer]",
        "placeholder",
        "strictly formatted",
        "format strictly",
        "final answer line",
        "answer for sub-question",
        "answer for part",
        "sub-question",
        "sub-problem",
    ]
    if any(marker in lowered for marker in markers):
        return True
    if re.fullmatch(r"[\[\<]\s*answer(?:\s*\d+)?\s*[\]\>]", compact):
        return True
    if re.search(r"\[[^\]]*(?:answer|final answer|derivation|expression|value)[^\]]*\]", lowered):
        return True
    return False


def _safe_int(value: Any, default: int = 1) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _route_part_count(route: Any, default: int = 1) -> int:
    if route is None:
        return default
    value = getattr(route, "part_count", None)
    if value is None and isinstance(route, dict):
        value = route.get("part_count")
    try:
        count = int(value)
    except (TypeError, ValueError):
        count = default
    return max(1, count)


def _route_is_multi_part(route: Any) -> bool:
    if route is None:
        return False
    value = getattr(route, "is_multi_part", None)
    if value is None and isinstance(route, dict):
        value = route.get("is_multi_part")
    return bool(value)

