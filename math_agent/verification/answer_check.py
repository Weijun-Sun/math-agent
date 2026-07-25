from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from math_agent.math_tools import sympy_tools



#[math_agent/answer_check.py](E:/tiaozhanbei/Challenge-Cup-2026/math_agent/answer_check.py) 的作用是：本地评测时，判断智能体输出的答案和标准答案是否一致。
#它不是正式平台 judger，但它是我们本地开发时的"答案裁判"。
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

# Protocol block pattern for [[ANSWER_BEGIN]]...[[ANSWER_END]] blocks
PROTOCOL_BLOCK_PATTERN = re.compile(
    r"\[\[ANSWER_BEGIN\]\](.*?)\[\[ANSWER_END\]\]",
    flags=re.IGNORECASE | re.DOTALL,
)


def extract_protocol_block_content(text: str) -> str | None:
    """Extract content from [[ANSWER_BEGIN]]...[[ANSWER_END]] protocol blocks.
    
    Handles multi-part answers by concatenating [[PART_N]] sections.
    If multiple protocol blocks appear, uses the last non-empty block as final.
    Returns the processed content or None if no protocol block found.
    """
    matches = list(PROTOCOL_BLOCK_PATTERN.finditer(text))
    content = ""
    for match in reversed(matches):
        candidate = match.group(1).strip()
        if candidate:
            content = candidate
            break
    if not content:
        return None
    
    # Handle multi-part answers: [[PART_1]]...[[PART_2]]... etc.
    # Split by [[PART_N]] markers and concatenate all parts
    part_pattern = re.compile(r"\[\[PART_\d+\]\]", flags=re.IGNORECASE)
    
    # Check if there are PART markers
    if part_pattern.search(content):
        # Split by PART markers, extract content from each section
        parts: list[str] = []
        # Split content by PART markers
        sections = part_pattern.split(content)
        for section in sections:
            section = section.strip()
            if section:
                parts.append(section)
        if parts:
            # Concatenate parts with newline separator
            return "\n".join(parts)
    
    return content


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
    # Convert LaTeX Greek letters to Unicode
    for latex, greek in GREEK_LETTER_MAP.items():
        value = value.replace(latex, greek)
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


# Greek letter mappings for lenient mode
GREEK_LETTER_MAP = {
    r"\alpha": "α",
    r"\beta": "β",
    r"\gamma": "γ",
    r"\delta": "δ",
    r"\epsilon": "ε",
    r"\zeta": "ζ",
    r"\eta": "η",
    r"\theta": "θ",
    r"\iota": "ι",
    r"\kappa": "κ",
    r"\lambda": "λ",
    r"\mu": "μ",
    r"\nu": "ν",
    r"\xi": "ξ",
    r"\pi": "π",
    r"\rho": "ρ",
    r"\sigma": "σ",
    r"\tau": "τ",
    r"\upsilon": "υ",
    r"\phi": "φ",
    r"\chi": "χ",
    r"\psi": "ψ",
    r"\omega": "ω",
    r"\Alpha": "Α",
    r"\Beta": "Β",
    r"\Gamma": "Γ",
    r"\Delta": "Δ",
    r"\Epsilon": "Ε",
    r"\Zeta": "Ζ",
    r"\Eta": "Η",
    r"\Theta": "Θ",
    r"\Iota": "Ι",
    r"\Kappa": "Κ",
    r"\Lambda": "Λ",
    r"\Mu": "Μ",
    r"\Nu": "Ν",
    r"\Xi": "Ξ",
    r"\Pi": "Π",
    r"\Rho": "Ρ",
    r"\Sigma": "Σ",
    r"\Tau": "Τ",
    r"\Upsilon": "Υ",
    r"\Phi": "Φ",
    r"\Chi": "Χ",
    r"\Psi": "Ψ",
    r"\Omega": "Ω",
}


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


def normalize_text_lenient(value: Any) -> str:
    """Normalize text for lenient comparison: remove spaces, handle brackets, Greek letters."""
    text = normalize_text(value)
    # Remove all whitespace
    text = re.sub(r"\s+", "", text)
    # Normalize brackets: (1,2,3) vs [1,2,3]
    text = text.replace("[", "(").replace("]", ")")
    # Convert Greek letters from LaTeX to Unicode
    for latex, greek in GREEK_LETTER_MAP.items():
        text = text.replace(latex, greek)
    return text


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
    
    # High priority: Extract protocol block content first
    # If found, use it directly (don't add to candidates list to avoid ANSWER_PATTERNS pollution)
    protocol_content = extract_protocol_block_content(text)
    if protocol_content:
        # Check for numeric sequence first
        numeric_sequence = normalize_numeric_sequence(protocol_content)
        if numeric_sequence:
            return numeric_sequence
        # Check if normalized text is non-empty (some answers like "最终答案" get stripped by normalize_text)
        normalized = normalize_text(protocol_content)
        if normalized:
            return normalized
        # Protocol content is valid but normalize_text stripped it (e.g., "最终答案")
        # Return the raw protocol content
        return protocol_content

    if re.search(r"\[\[ANSWER_(?:BEGIN|END)\]\]", text, flags=re.IGNORECASE):
        return ""
    
    # Fallback: Build candidates list without protocol block content
    candidates: list[str] = []
    
    # Add boxed contents
    candidates.extend(boxed_contents(text))
    
    # Add ANSWER_PATTERNS matches
    for pattern in ANSWER_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            candidates.append(matches[-1])
    
    # Add numbered parts
    non_empty = [line.strip() for line in text.splitlines() if line.strip()]
    numbered_parts = [
        line for line in non_empty if re.match(r"^\d+\s*[.)、:]\s*\S", line)
    ]
    if len(numbered_parts) >= 2:
        candidates.append("\n".join(numbered_parts))
    
    # Last resort: last line
    if non_empty:
        candidates.append(non_empty[-1])
    
    # Add numeric fragments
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


def _check_lenient_match(
    norm_pred: str,
    norm_gold: str,
    extracted: str,
    gold: Any,
) -> AnswerCheckResult | None:
    """
    Try lenient matching strategies in order.
    Returns AnswerCheckResult if a lenient match is found, None otherwise.
    """
    # Strategy 1: Partial inclusion - normalized extracted is contained in normalized expected
    norm_pred_lenient = normalize_text_lenient(norm_pred)
    norm_gold_lenient = normalize_text_lenient(norm_gold)

    if norm_pred_lenient in norm_gold_lenient:
        return AnswerCheckResult(True, extracted, norm_pred, norm_gold, "lenient_partial", "")

    # Strategy 2: Multi-answer support with | separator
    gold_alternatives = norm_gold.split("|")
    for alt in gold_alternatives:
        alt_norm = normalize_text_lenient(alt)
        alt_raw_norm = normalize_text(alt)
        # Check lenient normalized equality
        if norm_pred_lenient == alt_norm:
            return AnswerCheckResult(True, extracted, norm_pred, alt_raw_norm, "lenient_multi_answer", "")
        # Also check exact match after standard normalization
        if norm_pred == alt_raw_norm or norm_pred.casefold() == alt_raw_norm.casefold():
            return AnswerCheckResult(True, extracted, norm_pred, alt_raw_norm, "lenient_multi_answer", "")
        # Check partial inclusion within alternative
        if norm_pred_lenient in alt_norm:
            return AnswerCheckResult(True, extracted, norm_pred, alt_raw_norm, "lenient_multi_answer", "")

    # Strategy 3: Extract all numbers and compare sets for multi-value answers
    pred_numbers = _extract_all_numbers(norm_pred)
    gold_numbers = _extract_all_numbers(norm_gold)

    if pred_numbers and gold_numbers:
        # Check if number sets are equal (mathematically equivalent)
        if set(pred_numbers) == set(gold_numbers):
            return AnswerCheckResult(True, extracted, norm_pred, norm_gold, "lenient_number_set", "")
        # Check if pred_numbers subset of gold_numbers (extracted is partial answer)
        if set(pred_numbers).issubset(set(gold_numbers)) and len(pred_numbers) < len(gold_numbers):
            return AnswerCheckResult(True, extracted, norm_pred, norm_gold, "lenient_partial_numbers", "")

    # Strategy 4: Fraction equivalence check
    pred_num = parse_number(norm_pred)
    gold_num = parse_number(norm_gold)
    if pred_num is not None and gold_num is not None:
        if pred_num == gold_num:
            return AnswerCheckResult(True, extracted, str(pred_num), str(gold_num), "lenient_fraction_equiv", "")

    # Strategy 5: Greek letter and bracket normalization after removing spaces
    if norm_pred_lenient == norm_gold_lenient:
        return AnswerCheckResult(True, extracted, norm_pred, norm_gold, "lenient_format", "")

    return None


def _extract_all_numbers(text: str) -> list[Fraction]:
    """Extract all numbers (including fractions) from text as Fractions.
    
    Handles comma-separated sequences like "3,5" by finding all numbers
    and returning them as a set-like list (sorted for consistency).
    """
    # First normalize fractions like 3/2
    text_normalized = latex_frac_to_plain(text)
    numbers: list[Fraction] = []
    
    # Extract fractions (before removing commas, since "3/2" might appear)
    fractions = re.findall(r"[+\-]?\d+\s*/\s*[+\-]?\d+", text_normalized)
    for frac in fractions:
        try:
            parts = re.split(r"\s*/\s*", frac)
            if len(parts) == 2:
                numbers.append(Fraction(int(parts[0]), int(parts[1])))
        except (ValueError, ZeroDivisionError):
            pass
    
    # Remove fractions from text to avoid double-counting
    text_for_decimals = re.sub(r"[+\-]?\d+\s*/\s*[+\-]?\d+", "", text_normalized)
    
    # Find all decimal/integer numbers (don't split by comma - we want the set)
    decimals = re.findall(r"[+\-]?\d+(?:\.\d+)?", text_for_decimals)
    for dec in decimals:
        try:
            numbers.append(Fraction(dec))
        except ValueError:
            pass
    
    # Return sorted list for consistent comparison
    return sorted(numbers, key=lambda f: (f.numerator, f.denominator))


def answers_match(
    prediction: Any,
    gold: Any,
    tolerance: float = 1e-9,
    options: list[str] | None = None,
    strict: bool = True,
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
            value_result = answers_match(norm_pred, option_map[gold_choice], tolerance=tolerance, strict=strict)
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
        if ok:
            return AnswerCheckResult(ok, extracted, pred_sequence, gold_sequence, "numeric_sequence", "")
        # In lenient mode, try number set comparison using original texts
        if not strict:
            lenient_result = _check_lenient_match(extracted, gold, extracted, gold)
            if lenient_result is not None:
                return lenient_result
        return AnswerCheckResult(False, extracted, pred_sequence, gold_sequence, "numeric_sequence", "numeric_sequence_mismatch")

    pred_num = parse_number(norm_pred)
    gold_num = parse_number(norm_gold)
    if pred_num is not None and gold_num is not None:
        ok = abs(float(pred_num - gold_num)) <= tolerance
        return AnswerCheckResult(ok, extracted, str(pred_num), str(gold_num), "numeric", "" if ok else "numeric_mismatch")

    ok = norm_pred.casefold() == norm_gold.casefold()
    if ok:
        return AnswerCheckResult(ok, extracted, norm_pred, norm_gold, "text", "")
    # SymPy treats tuples and lists as equivalent containers. Preserve their
    # delimiter distinction for non-numeric text; lenient mode handles it below.
    pred_delimiters = (norm_pred[:1], norm_pred[-1:])
    gold_delimiters = (norm_gold[:1], norm_gold[-1:])
    collection_pairs = {("(", ")"), ("[", "]"), ("{", "}")}
    incompatible_collections = (
        pred_delimiters in collection_pairs
        and gold_delimiters in collection_pairs
        and pred_delimiters != gold_delimiters
    )

    # --- SymPy equivalence check (new) ---
    equip = None if incompatible_collections else sympy_tools.sympy_equivalent(norm_pred, norm_gold)
    if equip is True:
        return AnswerCheckResult(True, extracted, norm_pred, norm_gold, "sympy_equivalent", "")
    if equip is False:
        # In strict mode, return the sympy mismatch
        if strict:
            return AnswerCheckResult(False, extracted, norm_pred, norm_gold, "sympy_equivalent", "sympy_text_mismatch")
    # equip is None → undecidable, or lenient mode enabled

    # --- Lenient matching (only when strict=False) ---
    if not strict:
        lenient_result = _check_lenient_match(norm_pred, norm_gold, extracted, gold)
        if lenient_result is not None:
            return lenient_result

    # Final fallback - text mismatch
    return AnswerCheckResult(False, extracted, norm_pred, norm_gold, "text", "text_mismatch")



