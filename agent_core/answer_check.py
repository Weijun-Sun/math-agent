from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from math_tools import sympy_tools



#[agent_core/answer_check.py](E:/tiaozhanbei/Challenge-Cup-2026/agent_core/answer_check.py) 的作用是：本地评测时，判断智能体输出的答案和标准答案是否一致。
#它不是正式平台 judger，但它是我们本地开发时的“答案裁判”。
# answer_check.py 是本地评测裁判。
# 它负责：
# 从智能体输出里抽答案
# 清理 LaTeX/Markdown/中文标点
# 统一数字和分数格式
# 处理选择题和数字序列
# 判断预测答案和标准答案是否一致
# 给出匹配类型和错误类型
ANSWER_PATTERNS = [
    re.compile(r"FINAL_ANSWER\s*[:：]\s*([^\n]+)", re.IGNORECASE),
    re.compile(r"FINAL ANSWER\s*[:：]\s*([^\n]+)", re.IGNORECASE),
    re.compile(r"####\s*([^\n]+)", re.IGNORECASE),
    re.compile(r"最终答案\s*[:：为是]?\s*([^\n]+)", re.IGNORECASE),
    re.compile(r"答案\s*[:：为是]?\s*([^\n]+)", re.IGNORECASE),
    re.compile(r"answer\s*[:：]\s*([^\n]+)", re.IGNORECASE),
]


@dataclass(frozen=True)
class AnswerCheckResult:
    gold_match: bool
    extracted_answer: str
    normalized_prediction: str
    normalized_gold: str
    match_type: str
    failure_type: str


def strip_latex(text: Any) -> str:
    value = str(text)
    value = value.replace("\\\\frac", "\\frac")
    value = value.replace("\\\\sqrt", "\\sqrt")
    value = value.replace("\\\\boxed", "\\boxed")
    value = re.sub(r"\\text\{([^{}]*)\}", r"\1", value)
    value = re.sub(r"\\mathrm\{([^{}]*)\}", r"\1", value)
    value = re.sub(r"\\left|\\right", "", value)
    value = re.sub(r"\\,", "", value)
    value = latex_frac_to_plain(value)
    value = latex_sqrt_to_plain(value)
    value = re.sub(r"\$+", "", value)
    value = re.sub(r"^\\\(|\\\)$", "", value.strip())
    value = re.sub(r"^\\\[|\\\]$", "", value.strip())
    return value.strip()


def latex_frac_to_plain(value: str) -> str:
    def replace(match: re.Match) -> str:
        numerator = match.group(1).strip()
        denominator = match.group(2).strip()
        return f"{numerator}/{denominator}"

    return re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", replace, value)


def latex_sqrt_to_plain(value: str) -> str:
    return re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"sqrt(\1)", value)


def normalize_text(value: Any) -> str:
    text = strip_latex(value)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"__(.*?)__", r"\1", text)
    text = text.strip("`*_：:，,。.;；!！?？ ")
    text = text.replace(",", "")
    text = text.replace("，", "")
    text = text.replace("−", "-")
    text = re.sub(r"^(final answer|answer|最终答案|答案)\s*[:：为是]?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_numeric_sequence(value: Any) -> str | None:
    text = strip_latex(value)
    text = text.strip("`*_：:，。.;；!！?？ ")
    text = re.sub(r"^[\{\[\(]\s*|\s*[\}\]\)]$", "", text)
    if not re.search(r"[,，]", text):
        return None
    parts = [part.strip() for part in re.split(r"[,，]", text) if part.strip()]
    if len(parts) < 2:
        return None

    normalized_parts = []
    for part in parts:
        number = parse_number(part)
        if number is None:
            return None
        normalized_parts.append(str(number))
    return ",".join(normalized_parts)


def boxed_contents(text: str) -> list[str]:
    values = []
    for command in ("boxed", "fbox"):
        pattern = "\\" + command + "{"
        start = 0
        while True:
            pos = text.find(pattern, start)
            if pos == -1:
                break
            content_start = pos + len(pattern)
            depth = 1
            i = content_start
            while i < len(text) and depth:
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                i += 1
            if depth == 0:
                values.append(text[content_start : i - 1])
            start = content_start
    return values


def numeric_fragments(text: Any) -> list[str]:
    value = normalize_text(text)
    return re.findall(
        r"[+\-]?\d+(?:\.\d+)?\s*/\s*[+\-]?\d+(?:\.\d+)?|[+\-]?\d+(?:\.\d+)?%?",
        value,
    )


def extract_answer(raw_output: Any) -> str:
    text = str(raw_output)
    candidates: list[str] = []
    candidates.extend(boxed_contents(text))
    for pattern in ANSWER_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            candidates.append(matches[-1])
    non_empty = [line.strip() for line in text.splitlines() if line.strip()]
    numbered_parts = [
        line for line in non_empty if re.match(r"^\d+\s*[.)、:]\s*\S", line)
    ]
    if len(numbered_parts) >= 2:
        candidates.append("\n".join(numbered_parts))
    if non_empty:
        candidates.append(non_empty[-1])
    numbers = numeric_fragments(text)
    if numbers:
        candidates.append(numbers[-1])

    for candidate in candidates:
        numeric_sequence = normalize_numeric_sequence(candidate)
        if numeric_sequence:
            return numeric_sequence
        normalized = normalize_text(candidate)
        if normalized:
            return normalized
    return normalize_text(text)


def parse_number(value: Any) -> Fraction | None:
    text = normalize_text(value)
    if not text:
        return None
    text = re.sub(
        r"(?i)\b(usd|dollars?|euros?|yuan|rmb|cm|m|km|kg|g|mg|ml|l|hours?|minutes?|seconds?|feet|ft|items?|cups?|元|米|千米|克|千克|小时|分钟|秒)\b",
        "",
        text,
    )
    text = text.strip()
    percent = text.endswith("%")
    if percent:
        text = text[:-1].strip()

    mixed = re.fullmatch(r"(-?\d+)\s+(\d+)\s*/\s*(\d+)", text)
    if mixed:
        whole = Fraction(int(mixed.group(1)), 1)
        frac = Fraction(int(mixed.group(2)), int(mixed.group(3)))
        number = whole - frac if whole < 0 else whole + frac
        return number / 100 if percent else number

    fraction = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*/\s*(-?\d+(?:\.\d+)?)", text)
    if fraction:
        number = Fraction(fraction.group(1)) / Fraction(fraction.group(2))
        return number / 100 if percent else number

    numeric = re.fullmatch(r"-?\d+(?:\.\d+)?", text)
    if numeric:
        number = Fraction(numeric.group(0))
        return number / 100 if percent else number
    return None


def parse_options(options: list[str] | None) -> dict[str, str]:
    parsed = {}
    for option in options or []:
        text = normalize_text(option)
        match = re.match(r"^\(?([A-Da-d1-9])\)?\s*[\).:：-]?\s*(.+)$", text)
        if match:
            parsed[match.group(1).upper()] = match.group(2).strip()
    return parsed


def normalized_choice(value: Any, labels: set[str] | None = None) -> str | None:
    text = normalize_text(value)
    label_pattern = "|".join(re.escape(label) for label in sorted(labels or {"A", "B", "C", "D"}, key=len, reverse=True))
    match = re.match(rf"^\(?({label_pattern})\)?(?:\s*[\).:：-]\s*.*)?$", text, flags=re.IGNORECASE)
    return match.group(1).upper() if match else None


def answers_match(
    prediction: Any,
    gold: Any,
    tolerance: float = 1e-9,
    options: list[str] | None = None,
) -> AnswerCheckResult:
    extracted = extract_answer(prediction)
    norm_pred = normalize_text(extracted)
    norm_gold = normalize_text(gold)
    if not norm_pred:
        return AnswerCheckResult(False, extracted, norm_pred, norm_gold, "none", "empty_prediction")

    option_map = parse_options(options)
    if option_map:
        labels = set(option_map)
        gold_choice = normalized_choice(norm_gold, labels)
        pred_choice = normalized_choice(norm_pred, labels)
        if gold_choice is not None:
            if pred_choice is not None:
                ok = pred_choice == gold_choice
                return AnswerCheckResult(ok, extracted, pred_choice, gold_choice, "choice", "" if ok else "choice_mismatch")
            value_result = answers_match(norm_pred, option_map[gold_choice], tolerance=tolerance)
            return AnswerCheckResult(
                value_result.gold_match,
                extracted,
                value_result.normalized_prediction,
                value_result.normalized_gold,
                "choice_value",
                "" if value_result.gold_match else "choice_value_mismatch",
            )

    pred_choice = normalized_choice(norm_pred)
    gold_choice = normalized_choice(norm_gold)
    if pred_choice is not None and gold_choice is not None:
        ok = pred_choice == gold_choice
        return AnswerCheckResult(ok, extracted, pred_choice, gold_choice, "choice", "" if ok else "choice_mismatch")

    pred_sequence = normalize_numeric_sequence(extracted)
    gold_sequence = normalize_numeric_sequence(gold)
    if pred_sequence is not None and gold_sequence is not None:
        ok = pred_sequence == gold_sequence
        return AnswerCheckResult(ok, extracted, pred_sequence, gold_sequence, "numeric_sequence", "" if ok else "numeric_sequence_mismatch")

    pred_num = parse_number(norm_pred)
    gold_num = parse_number(norm_gold)
    if pred_num is not None and gold_num is not None:
        ok = abs(float(pred_num - gold_num)) <= tolerance
        return AnswerCheckResult(ok, extracted, str(pred_num), str(gold_num), "numeric", "" if ok else "numeric_mismatch")

    ok = norm_pred.casefold() == norm_gold.casefold()
    if ok:
        return AnswerCheckResult(ok, extracted, norm_pred, norm_gold, "text", "")
    # --- SymPy equivalence check (new) ---
    equip = sympy_tools.sympy_equivalent(norm_pred, norm_gold)
    if equip is True:
        return AnswerCheckResult(True, extracted, norm_pred, norm_gold, "sympy_equivalent", "")
    if equip is False:
        return AnswerCheckResult(False, extracted, norm_pred, norm_gold, "sympy_equivalent", "sympy_text_mismatch")
    # equip is None → undecidable, keep original text result
    return AnswerCheckResult(False, extracted, norm_pred, norm_gold, "text", "text_mismatch")
