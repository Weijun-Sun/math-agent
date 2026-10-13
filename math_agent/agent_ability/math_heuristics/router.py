"""Retrieve optional method hints without changing the persistent conversation."""

from __future__ import annotations

from collections import Counter
from difflib import SequenceMatcher
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any, Mapping
import unicodedata


LIBRARY = Path(__file__).with_name("library.json")
_WEAK = {"sequence", "function", "matrix", "graph", "game", "count", "counting",
         "polynomial", "integer", "probability", "数列", "函数", "矩阵", "图", "博弈",
         "计数", "多项式", "整数", "概率", "最大值", "最小值", "求解", "计算",
         "problem", "object", "condition", "conditions", "current", "question",
         "questions", "target", "method", "structure", "information", "numbers",
         "values", "using", "given", "find", "determine", "possible", "positive",
         "domain", "finite", "real", "all", "any", "constraints", "integer",
         "sum", "remove", "ordered", "operations", "weights", "roots", "normal",
         "area", "pieces", "marbles", "pebbles", "optimal", "feasible",
         "pairs", "guarantee", "odd", "independent", "path", "subset", "same number",
         "for every", "satisfies", "holds", "for all", "for any", "ask"}
_STALL = re.compile(
    r"卡住|没有进展|尚未解决|搜索空间|复杂度过高|分支过多|无法完成|需要换|"
    r"\bstuck\b|no progress|still unresolved|too many cases|search space|"
    r"too (?:large|complex)|need (?:a |another |a different )?(?:approach|representation)", re.I,
)
_REFUTED = re.compile(
    r"反例推翻|原路线失效|假设错误|撤销.*结论|不变量.*不成立|"
    r"counterexample (?:refutes|disproves)|(?:route|assumption|invariant) (?:fails|is false|was wrong)", re.I,
)


def normalize(text: object) -> str:
    value = unicodedata.normalize("NFKC", str(text or "")).casefold()
    value = re.sub(r"\b(?:the )?title mentions\b[^.;\n]*?(?=\bbut\b|[.;\n]|$)", " ", value)
    value = re.sub(r"\b(?:it is|this is|that is) unrelated to\b[^.;\n]*", " ", value)
    return re.sub(r"\s+", " ", value.replace("\\n", " ")).strip()


def _terms(text: str) -> set[str]:
    terms = set(re.findall(r"[a-z][a-z-]{3,}", normalize(text)))
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        terms.update(run[i:i + 3] for i in range(max(0, len(run) - 2)))
    return terms - _WEAK - {"this", "that", "with", "from", "when", "whether", "可以考虑"}


def _pattern(term: str) -> re.Pattern:
    literal = re.escape(normalize(term))
    if re.fullmatch(r"[a-z0-9 .'-]+", normalize(term)):
        plural = "s?" if normalize(term)[-1:].isalpha() and not normalize(term).endswith("s") else ""
        return re.compile(r"(?<![a-z0-9])" + literal + plural + r"(?![a-z0-9])", re.I)
    return re.compile(literal)


def _strong(term: str) -> bool:
    return term not in _WEAK and (
        len(term.split()) >= 2 or len(re.findall(r"[\u4e00-\u9fff]", term)) >= 4
    )


def _positive_count(pattern: re.Pattern, query: str) -> int:
    total = 0
    for match in pattern.finditer(query):
        prefix = query[max(0, match.start() - 70):match.start()]
        prefix = re.split(r"[.,;!?，。；！？]|\bbut\b|\bhowever\b|而是|但是|然而", prefix)[-1]
        prefix = re.sub(r"\bno matter\b|\bnot necessarily\b|\bnot only\b|\bwithout loss of generality\b", "", prefix)
        negated = re.search(
            r"(?:不具备|不具有|并非|不是|没有|无须|无需|不需要|不能(?:假设|认为|使用)?|不得|不可|不存在)[^，。；]{0,18}$|"
            r"(?:\b(?:not|no|without|cannot|can't|never)\b|\brather than\b)[^.;!?]{0,40}$",
            prefix,
        )
        if not negated:
            total += 1
    return total


class KeywordIndex:
    """Index only names, descriptions and triggers; never answers or item IDs."""

    def __init__(self, skills: list[dict[str, Any]] | None = None):
        self.skills = skills if skills is not None else json.loads(LIBRARY.read_text(encoding="utf-8"))
        self.documents = {
            skill["name"]: _terms(" ".join([skill["name"].replace("-", " "),
                                           skill["description"], *skill["triggers"]]))
            for skill in self.skills
        }
        self.patterns = {
            normalize(term): _pattern(term)
            for skill in self.skills for term in skill["triggers"]
        }
        self.trigger_owners: dict[str, int] = {}
        for skill in self.skills:
            for term in set(map(normalize, skill["triggers"])):
                self.trigger_owners[term] = self.trigger_owners.get(term, 0) + 1
        frequency = Counter(term for skill in self.skills for term in set(map(normalize, skill["triggers"])))
        self.idf = {term: 1 + math.log((len(self.skills) + 1) / (count + 1))
                    for term, count in frequency.items()}

    def frequencies(self, text: str) -> dict[str, int]:
        query = normalize(text)
        counts = {term: _positive_count(pattern, query) for term, pattern in self.patterns.items()}
        return {term: count for term, count in counts.items() if count}

    def search(self, text: str, *, limit: int = 1, min_score: float = 5.0) -> dict[str, Any]:
        query = normalize(text)
        frequencies = self.frequencies(query)
        query_terms = _terms(query)
        candidates = []
        for skill in self.skills:
            hits = [term for term in map(normalize, skill["triggers"]) if frequencies.get(term)]
            required_groups = skill.get("requires", [])
            if required_groups and not all(
                any(_positive_count(_pattern(term), query) for term in group) for group in required_groups
            ):
                continue
            strong = [term for term in hits if _strong(term)]
            distinctive = [
                term for term in hits
                if term not in _WEAK and self.trigger_owners.get(term, 0) <= 2
            ]
            # One rare structural phrase is enough; repeated generic words are
            # never enough. This preserves abstention while covering objective
            # questions whose statement names one decisive object only once.
            if not strong and not distinctive and not required_groups:
                continue
            if any(_pattern(term).search(query) for term in skill.get("exclude_triggers", [])):
                continue
            score = sum(self.idf[term] * (0.5 if term in _WEAK else 1.0)
                        * (1 + math.log(min(3, frequencies[term]))) for term in hits)
            score += 0.35 * len(distinctive)
            score += float(skill.get("specificity_bonus", 0))
            document_hits = query_terms & self.documents[skill["name"]]
            score += 0.15 * min(8, len(document_hits))
            if not hits and len(document_hits) < 3:
                continue
            threshold = 3.0 if len(hits) <= 1 or len(required_groups) >= 2 else min_score
            if score < threshold:
                continue
            candidates.append({"name": skill["name"], "score": round(score, 3),
                               "matched_terms": hits, "term_counts": {term: frequencies[term] for term in hits}})
        candidates.sort(key=lambda item: (-item["score"], item["name"]))
        selected = candidates[:max(0, limit)]
        return {"decision": "INJECT" if selected else "NONE", "selected": selected,
                "candidates": candidates[:5], "frequencies": frequencies}

    def render(self, selected: list[dict[str, Any]], max_chars: int = 1600) -> str:
        by_name = {skill["name"]: skill for skill in self.skills}
        parts = []
        for candidate in selected:
            skill = by_name[candidate["name"]]
            block = (f"[{skill['name']}] {skill['description']}\n"
                     f"核心思想：{skill['idea']}\n"
                     f"可以考虑：{'；'.join(skill['questions'])}\n"
                     f"适用边界：{skill['caution']}")
            if sum(map(len, parts)) + len(block) > max_chars:
                break
            parts.append(block)
        if not parts:
            return ""
        return ("<math_heuristic_hint>\n继续求解原题。以下思想可供参考，请自行判断是否适用；"
                "不适用可忽略，不增加题面条件，也不把它当作已验证结论。\n"
                + "\n\n".join(parts) + "\n</math_heuristic_hint>")


@lru_cache(maxsize=1)
def index() -> KeywordIndex:
    return KeywordIndex()


def open_tool_transaction(messages: list[dict[str, Any]]) -> bool:
    pending: set[str] = set()
    for message in messages:
        if message.get("role") == "assistant" and message.get("tool_calls"):
            if pending:
                return True
            pending.update(str(call.get("id") or "") for call in message["tool_calls"])
        elif message.get("role") == "tool":
            pending.discard(str(message.get("tool_call_id") or ""))
        elif pending:
            return True
    return bool(pending)


def _fresh_compute_failure(messages: list[dict[str, Any]], error: str, history: Mapping[str, Any]) -> str:
    if error not in {"second_code_round_length", "sandbox_execution_timeout", "code_generation_timeout"} and not error.casefold().startswith(("timeout:", "deadline:")):
        return ""
    # A stored failure is not a fresh reason to change a productive route.
    for message in reversed(messages):
        if message.get("role") == "assistant" and not message.get("tool_calls"):
            return ""
        if message.get("role") == "tool":
            key = str(message.get("tool_call_id") or "") + ":" + error
            return key if key not in history.get("handled_failures", []) else ""
    return ""


def _same_stalled_bottleneck(turns: list[dict[str, Any]]) -> bool:
    if len(turns) < 2 or not all(_STALL.search(str(turn.get("text") or "")) for turn in turns[-2:]):
        return False
    left, right = turns[-2:]
    bottleneck = normalize(right.get("bottleneck"))
    if bottleneck and bottleneck not in {"none", "unknown", "无", "未确定"}:
        return bottleneck == normalize(left.get("bottleneck"))
    return SequenceMatcher(None, str(left.get("text") or ""), str(right.get("text") or "")).ratio() > 0.78


def _first_search(problem: str, modeling: str) -> dict[str, Any]:
    primary = index().search(problem, limit=5)
    support = index().search(modeling, limit=5)
    # Explanatory words such as "objective function" must not create a new
    # topic when the statement already supports a concrete method family.
    if primary["selected"]:
        scores = {item["name"]: item["score"] for item in support["candidates"]}
        ranked = [{**item, "score": round(item["score"] + .05 * min(20, scores.get(item["name"], 0)), 3)}
                  for item in primary["selected"]]
        ranked.sort(key=lambda item: (-item["score"], item["name"]))
        primary = {**primary, "selected": ranked, "candidates": ranked}
    else:
        primary = {**support, "decision": "INJECT" if support.get("selected") else "NONE",
                   "query_source": "modeling_only"}
    return {**primary, "support_frequencies": support["frequencies"]}


def _last_compute_task(messages: list[dict[str, Any]]) -> str:
    for message in reversed(messages):
        for call in reversed(message.get("tool_calls") or []):
            function = call.get("function") or {}
            if function.get("name") != "compute_agent":
                continue
            arguments = function.get("arguments") or {}
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except ValueError:
                    return ""
            if isinstance(arguments, Mapping):
                return "\n".join(str(arguments.get(field) or "") for field in ("problem", "task"))
    return ""


def prepare_hint(problem: str, state: Mapping[str, Any], config: Any) -> tuple[str, dict[str, Any]]:
    route: dict[str, Any] = {"decision": "NONE", "reason": "normal_progress", "selected": []}
    if not getattr(config, "math_heuristics_enabled", True):
        return "", {**route, "reason": "disabled"}
    rounds = int(state.get("used_reasoning_rounds", 0))
    if rounds == 0:
        return "", {**route, "reason": "initial_reasoning"}
    if state.get("force_answer_output") or (state.get("latest_coverage_check") or {}).get("coverage_status") == "sufficient":
        return "", {**route, "reason": "answer_ready"}
    messages = list(state.get("reasoning_messages") or [])
    if state.get("pending_tool_calls") or open_tool_transaction(messages):
        return "", {**route, "reason": "open_tool_transaction"}
    if state.get("reasoner_tool_route_recovery_pending"):
        return "", {**route, "reason": "protocol_recovery"}
    history = dict(state.get("math_heuristic_state") or {})
    turns = list(history.get("turns") or [])
    latest = str(turns[-1].get("text") or "") if turns else ""
    error = str(state.get("compute_last_error") or "")
    failure_key = _fresh_compute_failure(messages, error, history)
    if messages and messages[-1].get("role") == "tool" and not error:
        return "", {**route, "reason": "consume_tool_result"}
    if rounds == 1:
        trigger = "after_first_reasoning"
    elif failure_key:
        trigger = "compute_failure"
    elif _REFUTED.search(latest):
        trigger = "route_refuted"
    elif _same_stalled_bottleneck(turns) or (
        state.get("stagnation_recovery_requested") and len(turns) >= 2
        and normalize(turns[-1].get("bottleneck")) not in {"", "none", "unknown", "无", "未确定"}
        and normalize(turns[-1].get("bottleneck")) == normalize(turns[-2].get("bottleneck"))
    ):
        trigger = "repeated_bottleneck"
    else:
        return "", route
    # Use actual solving evidence rather than a separate problem rewrite.
    first_context = latest or str(state.get("problem_modeling") or "")
    query = (str(problem) + "\n" + first_context) if rounds == 1 else "\n".join(
        [str(turn.get("text") or "") for turn in turns[-2:]]
        + [str((state.get("macro_state") or {}).get("core_bottleneck") or "")]
    )
    if trigger == "compute_failure":
        query = "\n".join([str(problem), _last_compute_task(messages)])
    if rounds > 1 and rounds - int(history.get("last_injected_round", -100)) < 2:
        return "", {**route, "reason": "cooldown"}
    limit = min(2, max(0, int(getattr(config, "math_heuristics_max_hints", 1))))
    if rounds == 1:
        retrieved = _first_search(str(problem), first_context)
    elif trigger == "compute_failure":
        retrieved = _first_search(str(problem), _last_compute_task(messages))
    else:
        retrieved = index().search(query, limit=5)
    route = {**retrieved,
             "reason": trigger, "query_sha1": hashlib.sha1(query.encode("utf-8")).hexdigest()[:12]}
    if failure_key:
        route["failure_key"] = failure_key
    if rounds > 1:
        counts = history.get("injection_counts") or {
            name: 1 for name in history.get("injected_names", [])
        }
        route["selected"] = [item for item in route["selected"] if counts.get(item["name"], 0) < 2]
    route["selected"] = route["selected"][:limit]
    route["decision"] = "INJECT" if route["selected"] else "NONE"
    return index().render(route["selected"]), route


def record_turn(state: Mapping[str, Any], text: str, finish: str, route: dict[str, Any], *, tool_call: bool = False) -> dict[str, Any]:
    history = dict(state.get("math_heuristic_state") or {})
    turns = list(history.get("turns") or [])
    if not tool_call and text.strip():
        turns.append({"text": text[-7000:], "finish_reason": finish,
                      "bottleneck": str((state.get("macro_state") or {}).get("core_bottleneck") or "")})
    history["turns"] = turns[-3:]
    try:
        history["latest_frequencies"] = index().frequencies(text) if text else {}
    except (OSError, ValueError, KeyError, TypeError):
        history["latest_frequencies"] = {}
    cumulative = Counter(history.get("cumulative_frequencies") or {})
    cumulative.update(history["latest_frequencies"])
    history["cumulative_frequencies"] = dict(cumulative)
    names = [item["name"] for item in route.get("selected", [])]
    if names:
        counts = Counter(history.get("injection_counts") or {
            name: 1 for name in history.get("injected_names", [])
        })
        counts.update(names)
        history["injection_counts"] = dict(counts)
        history["injected_names"] = list(dict.fromkeys([*history.get("injected_names", []), *names]))
        history["last_injected_round"] = int(state.get("used_reasoning_rounds", 0))
    if route.get("failure_key"):
        history["handled_failures"] = list(dict.fromkeys([
            *history.get("handled_failures", []), route["failure_key"],
        ]))[-20:]
    history["routes"] = [*history.get("routes", []), {**route, "round": int(state.get("used_reasoning_rounds", 0)) + 1}][-20:]
    return history
