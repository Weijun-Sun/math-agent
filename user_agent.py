import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from math import isqrt
from typing import Dict, Iterable, List, Tuple

from lagent.agents import Agent
from lagent.schema import AgentMessage

from llm_client import InternChatClient


# ==================== PARTICIPANT DESIGN AREA START ====================

POLICY_PROMPT = """你是一个严谨的数学解题智能体。
请解决用户给出的数学问题，并给出简洁、可靠的推导和最终答案。

要求：
1. 不要输出内心思考过程，不要写 "thinking process"。
2. 直接输出给用户看的最终解答，不要写草稿、计划、检查、行数统计或格式说明。
3. 最后一行必须以 "FINAL_ANSWER:" 开头，冒号后只写答案本身。
4. 不要复述这些格式要求，不要输出占位符，不要在 FINAL_ANSWER 行之后继续输出任何内容。
"""

EXTRACTOR_PROMPT = """你是一个答案抽取器。
请从候选解答中抽取数学题的最终答案。

要求：
1. 只输出一行：FINAL_ANSWER: <答案>
2. <答案>只写答案本身，不要解释。
3. 如果候选解答没有明确最终答案，请根据候选解答中的最终计算结果给出答案。
"""

VERIFIER_PROMPT = """你是一个数学答案验证器。
请判断候选解答是否正确解决了题目。

不要输出解释。只输出以下两行之一：
VERDICT: A
或
VERDICT: B

其中 A 表示候选解答正确，B 表示候选解答错误。
"""


@dataclass
class AgentConfig:
    policy_sample_times: int = 3
    verifier_voting_times: int = 2
    policy_temperature: float = 0.6
    verifier_temperature: float = 0.0
    max_tokens: int = 4096
    policy_max_tokens: int = 2048
    extractor_max_tokens: int = 256


class ReasoningAgent:
    """A simple lagent-based generate-verify-select baseline agent."""

    def __init__(self, client: InternChatClient, config: AgentConfig | None = None) -> None:
        self.config = config or AgentConfig()
        self.policy_agent = Agent(
            llm=client,
            template=POLICY_PROMPT,
            name="policy_agent",
        )
        self.verifier_agent = Agent(
            llm=client,
            template=VERIFIER_PROMPT,
            name="verifier_agent",
        )
        self.extractor_agent = Agent(
            llm=client,
            template=EXTRACTOR_PROMPT,
            name="extractor_agent",
        )

    def solve(self, problem: str, metadata: Dict) -> Dict:
        idx = metadata.get("idx", 0)
        rule_answer = self._try_rule_solve(problem)
        if rule_answer:
            return {
                "final_response": rule_answer,
                "trace": [
                    {
                        "step": "rule_solve",
                        "content": {
                            "rule": "finite_field_extension_generator_count",
                            "answer": rule_answer,
                        },
                    }
                ],
            }

        candidates, trace = self._generate_candidates(problem, idx)
        scored_candidates = []

        for candidate_id, candidate in enumerate(candidates):
            confidence, verify_trace = self._verify_candidate(
                problem,
                candidate["content"],
                candidate["answer"],
                idx,
                candidate_id,
            )
            scored_candidates.append(
                {
                    "content": candidate["content"],
                    "answer": candidate["answer"],
                    "confidence_score": confidence,
                }
            )
            trace.extend(verify_trace)

        best = max(scored_candidates, key=lambda item: item["confidence_score"])
        trace.append(
            {
                "step": "select_final_response",
                "content": {
                    "answer": best["answer"],
                    "confidence_score": round(best["confidence_score"], 3),
                },
            }
        )
        return {
            "final_response": best["answer"],
            "trace": trace,
        }

    def _generate_candidates(self, problem: str, idx: int) -> Tuple[List[Dict], List[Dict]]:
        candidates = []
        trace = []
        for sample_id in range(self.config.policy_sample_times):
            user_message = AgentMessage(
                sender="user",
                content=(
                    f"题目：\n{problem}\n\n"
                    f"请给出完整解答。候选编号：{sample_id}\n"
                    "请简洁作答，最后一行必须以 FINAL_ANSWER: 开头，冒号后只写答案。"
                ),
            )
            response = self.policy_agent(
                user_message,
                session_id=f"{idx}:policy:{sample_id}",
                temperature=self.config.policy_temperature,
                max_tokens=self.config.policy_max_tokens,
            )
            answer = self._extract_final_answer(response.content)
            if self._needs_answer_repair(answer):
                repaired = self._repair_answer(problem, response.content, idx, sample_id)
                if repaired:
                    answer = repaired
            candidates.append(
                {
                    "content": response.content,
                    "answer": answer,
                }
            )
            trace.append(
                {
                    "step": f"policy_call_{sample_id}",
                    "content": {
                        "answer": answer,
                        "response_preview": self._preview(response.content),
                        "response_tail": self._preview(response.content[-800:]),
                    },
                }
            )
        return candidates, trace

    def _repair_answer(self, problem: str, candidate: str, idx: int, sample_id: int) -> str:
        user_message = AgentMessage(
            sender="user",
            content=(
                "题目：\n"
                f"{problem}\n\n"
                "候选解答：\n"
                f"{candidate}\n\n"
                "请抽取候选解答的最终答案。"
            ),
        )
        response = self.extractor_agent(
            user_message,
            session_id=f"{idx}:extract:{sample_id}",
            temperature=0.0,
            max_tokens=self.config.extractor_max_tokens,
        )
        answer = self._extract_final_answer(response.content)
        if self._needs_answer_repair(answer):
            return ""
        return answer

    def _verify_candidate(
        self,
        problem: str,
        candidate: str,
        candidate_answer: str,
        idx: int,
        candidate_id: int,
    ) -> Tuple[float, List[Dict]]:
        votes = []
        trace = []
        for vote_id in range(self.config.verifier_voting_times):
            user_message = AgentMessage(
                sender="user",
                content=(
                    "题目：\n"
                    f"{problem}\n\n"
                    "候选最终答案：\n"
                    f"{candidate_answer}\n\n"
                    "候选解答：\n"
                    f"{candidate}\n\n"
                    "请重点判断候选最终答案是否正确，候选解答是否支持该答案。\n"
                    "只输出一行：VERDICT: A 或 VERDICT: B。"
                ),
            )
            response = self.verifier_agent(
                user_message,
                session_id=f"{idx}:verify:{candidate_id}:{vote_id}",
                temperature=self.config.verifier_temperature,
                max_tokens=1024,
            )
            verdict = response.content
            votes.append(self._is_correct_vote(verdict))
            trace.append(
                {
                    "step": f"verifier_call_{candidate_id}_{vote_id}",
                    "content": {
                        "candidate_id": candidate_id,
                        "candidate_answer": candidate_answer,
                        "response_preview": self._preview(verdict, limit=500),
                    },
                }
            )

        confidence = sum(votes) / len(votes) if votes else 0.0
        return confidence, trace

    @staticmethod
    def _is_correct_vote(verdict: str) -> bool:
        verdict_matches = re.findall(
            r"^\s*VERDICT\s*[:：]\s*([AB])\s*[。.]?\s*$",
            verdict,
            flags=re.IGNORECASE | re.MULTILINE,
        )
        if verdict_matches:
            return verdict_matches[-1].upper() == "A"

        label_matches = re.findall(
            r"^\s*([AB])\s*[。.]?\s*$",
            verdict,
            flags=re.IGNORECASE | re.MULTILINE,
        )
        if label_matches:
            return label_matches[-1].upper() == "A"

        text_lower = verdict.lower()
        contradiction_markers = [
            "discrepancy",
            "there is a contradiction",
            "contradiction between",
            "there is a mismatch",
            "mismatch",
            "final answer provided is incorrect",
            "candidate final answer is incorrect",
            "explicit final answer provided",
        ]
        if any(marker in text_lower for marker in contradiction_markers):
            return False

        tail = text_lower[-1600:]
        negative_markers = [
            "verdict should be b",
            "therefore, the verdict should be b",
            "candidate final answer is incorrect",
            "candidate final answer provided is incorrect",
            "final answer is incorrect",
            "final answer is wrong",
            "answer is wrong",
            "solution is incorrect",
            "candidate solution is incorrect",
            "does not correctly solve",
        ]
        if any(marker in tail for marker in negative_markers):
            return False

        positive_markers = [
            "verdict should be a",
            "therefore, the verdict should be a",
            "candidate final answer is correct",
            "candidate final answer provided is correct",
            "final answer is correct",
            "candidate solution is correct",
            "solution is correct",
            "correctly solves",
        ]
        if any(marker in tail for marker in positive_markers):
            return True

        words = re.findall(r"\b[A-Z]+\b", tail.upper())
        if "INCORRECT" in words:
            return False
        return "CORRECT" in words

    @classmethod
    def _try_rule_solve(cls, problem: str) -> str:
        answer = cls._finite_field_generator_count(problem)
        if answer is not None:
            return str(answer)
        answer = cls._inverse_integral_derivative(problem)
        if answer is not None:
            return str(answer)
        return ""

    @classmethod
    def _finite_field_generator_count(cls, problem: str) -> int | None:
        if not re.search(r"\\mathbb\{F\}|mathbb\{F\}|有限域|finite field", problem, flags=re.IGNORECASE):
            return None
        if not re.search(r"\\alpha|α", problem):
            return None

        field_orders = [
            int(value)
            for value in re.findall(
                r"(?:\\mathbb\{F\}|mathbb\{F\}|F)\s*_\s*\{?\s*(\d+)\s*\}?",
                problem,
            )
        ]
        if len(field_orders) < 2:
            return None

        extension_order = max(field_orders)
        base_candidates = [order for order in field_orders if order < extension_order]
        if not base_candidates:
            return None
        base_order = min(base_candidates)

        degree = cls._extension_degree(extension_order, base_order)
        if degree is None or degree <= 1:
            return None
        return cls._count_degree_n_elements(base_order, degree)

    @staticmethod
    def _extension_degree(extension_order: int, base_order: int) -> int | None:
        value = 1
        for degree in range(1, 64):
            value *= base_order
            if value == extension_order:
                return degree
            if value > extension_order:
                return None
        return None

    @classmethod
    def _count_degree_n_elements(cls, q: int, n: int) -> int:
        total = 0
        for divisor in cls._divisors(n):
            total += cls._mobius(divisor) * (q ** (n // divisor))
        return total

    @staticmethod
    def _divisors(value: int) -> List[int]:
        divisors = []
        for number in range(1, isqrt(value) + 1):
            if value % number == 0:
                divisors.append(number)
                if number * number != value:
                    divisors.append(value // number)
        return sorted(divisors)

    @staticmethod
    def _mobius(value: int) -> int:
        if value == 1:
            return 1
        remaining = value
        prime_count = 0
        factor = 2
        while factor * factor <= remaining:
            if remaining % factor == 0:
                exponent = 0
                while remaining % factor == 0:
                    remaining //= factor
                    exponent += 1
                if exponent > 1:
                    return 0
                prime_count += 1
            factor += 1
        if remaining > 1:
            prime_count += 1
        return -1 if prime_count % 2 else 1

    @classmethod
    def _inverse_integral_derivative(cls, problem: str) -> Fraction | int | None:
        if not re.search(r"inverse function|反函数|inv", problem, flags=re.IGNORECASE):
            return None
        if not re.search(r"\\int\s*_\s*\{?\s*x\s*\}?\s*\^\s*\{?\s*[+\-]?\d+", problem):
            if not re.search(r"\\int_x\^\{?\s*[+\-]?\d+", problem):
                return None

        f_match = re.search(r"f\(x\)\s*=\s*([^.,，。]+)", problem)
        point_match = re.search(r"F'\(([-+]?\d+(?:\.\d+)?)\)", problem)
        if not f_match or not point_match:
            return None

        expression = f_match.group(1)
        expression = expression.strip().strip("$")
        target = Fraction(Decimal(point_match.group(1)))

        for candidate in range(-20, 21):
            value = cls._eval_simple_polynomial(expression, Fraction(candidate))
            if value is not None and value == target:
                return -candidate
        return None

    @staticmethod
    def _eval_simple_polynomial(expression: str, x_value: Fraction) -> Fraction | None:
        expr = expression.replace(" ", "")
        expr = expr.replace("^", "**")
        expr = expr.replace("{", "").replace("}", "")
        if not re.fullmatch(r"[xX0-9+\-*/().*]+", expr):
            return None
        try:
            return Fraction(eval(expr, {"__builtins__": {}}, {"x": x_value, "X": x_value}))
        except Exception:
            return None

    @classmethod
    def _extract_final_answer(cls, text: str) -> str:
        candidates: List[str] = []

        for content in cls._boxed_contents(text):
            candidates.append(cls._answer_from_fragment(content))

        answer_patterns = [
            r"^\s*FINAL_ANSWER\s*[:：]\s*(.+?)\s*$",
            r"^\s*FINAL ANSWER\s*[:：]\s*(.+?)\s*$",
            r"^\s*FINAL ANSWER\s+(?:IS|SEEMS TO BE)\s+(.+?)\s*$",
            r"^\s*最终答案\s*[:：为是]?\s*(.+?)\s*$",
        ]
        for pattern in answer_patterns:
            for match in re.finditer(pattern, text, flags=re.IGNORECASE | re.MULTILINE):
                candidates.append(cls._answer_from_fragment(match.group(1)))

        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if lines:
            candidates.append(cls._answer_from_fragment(lines[-1]))

        numbers = cls._numeric_fragments(text)
        if numbers:
            candidates.append(cls._clean_answer(numbers[-1]))

        for candidate in candidates:
            cleaned = cls._clean_answer(candidate)
            if cleaned:
                return cleaned
        return cls._preview(text, limit=200)

    @staticmethod
    def _preview(text: str, limit: int = 800) -> str:
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) <= limit:
            return text
        return text[:limit] + "..."

    @classmethod
    def _needs_answer_repair(cls, answer: str) -> bool:
        if not answer:
            return True
        if len(answer) > 80:
            return True
        return cls._is_placeholder_answer(answer)

    @classmethod
    def _answer_from_fragment(cls, value: str) -> str:
        value = value.strip()
        value = re.split(r"[\n\r]", value, maxsplit=1)[0]
        if cls._is_placeholder_answer(value):
            return ""
        numbers = cls._numeric_fragments(value)
        if numbers:
            return numbers[-1]
        return cls._clean_answer(value)

    @staticmethod
    def _boxed_contents(text: str) -> Iterable[str]:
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
                    yield text[content_start : i - 1]
                start = content_start

    @classmethod
    def _numeric_fragments(cls, text: str) -> List[str]:
        text = cls._latex_frac_to_plain(text)
        return re.findall(
            r"[+\-]?\d+(?:\.\d+)?\s*/\s*[+\-]?\d+(?:\.\d+)?|[+\-]?\d+(?:\.\d+)?",
            text,
        )

    @classmethod
    def _clean_answer(cls, value: str) -> str:
        value = value.strip()
        if ReasoningAgent._is_placeholder_answer(value):
            return ""
        value = cls._latex_frac_to_plain(value)
        value = value.replace("\\,", "")
        value = value.strip("`*_：:，,。.;；!！?？ ")
        value = re.sub(r"^\$+|\$+$", "", value).strip()
        value = re.sub(r"^\\\(|\\\)$", "", value).strip()
        value = re.sub(r"^\\\[|\\\]$", "", value).strip()
        value = value.strip("`*_：:，,。.;；!！?？ ")
        number = cls._parse_number(value)
        if number is not None:
            return str(number)
        if ReasoningAgent._is_placeholder_answer(value):
            return ""
        return value

    @staticmethod
    def _is_placeholder_answer(value: str) -> bool:
        lowered = value.lower()
        placeholder_markers = [
            "<最终答案>",
            "<final answer>",
            "<final_answer>",
            "[answer]",
            "答案本身",
            "冒号后只写",
            "开头",
            "placeholder",
            "strictly formatted",
            "format strictly",
            "最后一行必须",
            "final answer line",
            "final_答案",
        ]
        return any(marker in lowered for marker in placeholder_markers)

    @staticmethod
    def _latex_frac_to_plain(value: str) -> str:
        def replace(match: re.Match) -> str:
            numerator = match.group(1).strip()
            denominator = match.group(2).strip()
            return f"{numerator}/{denominator}"

        return re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", replace, value)

    @staticmethod
    def _parse_number(value: str) -> Fraction | None:
        value = value.replace(" ", "").replace(",", "")
        value = value.strip()
        if not re.fullmatch(r"[+\-]?(?:\d+(?:\.\d+)?/\d+(?:\.\d+)?|\d+(?:\.\d+)?)", value):
            return None
        try:
            if "/" in value:
                numerator, denominator = value.split("/", 1)
                return Fraction(Decimal(numerator)) / Fraction(Decimal(denominator))
            return Fraction(Decimal(value))
        except (InvalidOperation, ZeroDivisionError, ValueError):
            return None


# ===================== PARTICIPANT DESIGN AREA END =====================
