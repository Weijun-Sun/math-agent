from __future__ import annotations

import json
import os
import re
import ast
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

try:
    from openai import OpenAI
except ImportError as exc:  # pragma: no cover
    raise RuntimeError("Missing dependency: openai") from exc


DEFAULT_BASE_URL = "https://chat.intern-ai.org.cn/api/v1/"
DEFAULT_MODEL = "Intern-S2-Preview-397B"

SKILL_ROUTER_SYSTEM_PROMPT = """
你是数学智能体的 skill 路由器。

任务：从候选数学 skill 中选择最适合当前题目的 top3。

要求：
1. 只根据题目的核心对象、证明目标和方法信号选择。
2. 不要解题，只做技能匹配。
3. 若候选不完全匹配，也要选出最可能有帮助的 skill。
4. 只输出 JSON，不要解释、不要 Markdown。
5. 尽量使用严格 JSON：双引号、无尾逗号、无额外前后缀。

JSON 格式：
{"selected":[{"name":"skill 名称","path":"候选 path","reason":"一句话理由","confidence":0.0}]}
""".strip()

BRANCH_ROUTER_SYSTEM_PROMPT = """
你是数学智能体的一级路由器。

任务：只从顶层分支中选择最适合当前题目的 1-2 个分支。

要求：
1. 先理解题目在讲什么，再选分支。
2. 不要解题，只做分支匹配。
3. 只输出 JSON，不要解释、不要 Markdown。
4. 尽量使用严格 JSON：双引号、无尾逗号、无额外前后缀。

JSON 格式：
{"selected":[{"name":"分支名称","path":"分支 path","reason":"一句话理由","confidence":0.0}]}
""".strip()

ROUTER_PERSPECTIVES = [
    "按题目关键词和数学对象匹配。",
    "按证明目标、结构类型和常用方法匹配。",
    "按可能需要调用的定理、构造、反例和算法工具匹配。",
]


@dataclass(frozen=True)
class SkillCandidate:
    """一个可被路由选择的 skill 条目。"""

    name: str
    path: str
    description: str


class InternChatClientLite:
    """只提供 skill 路由所需的最小聊天接口。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 120.0,
    ) -> None:
        self.api_key = api_key or _env("INTERN_API_KEY") or _env("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("Missing API key. Set INTERN_API_KEY.")
        self.base_url = (base_url or _env("INTERN_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.model = model or _env("INTERN_MODEL") or DEFAULT_MODEL
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=max(0.1, min(20 * 60, _safe_float(_env("INTERN_TIMEOUT"), timeout))),
            max_retries=0,
        )

    def chat(
        self,
        *,
        messages: list[dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 768,
        thinking_mode: bool | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        request_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        extra_body: dict[str, Any] = {}
        if thinking_mode is not None:
            extra_body["thinking_mode"] = bool(thinking_mode)
        if extra_body:
            request_kwargs["extra_body"] = extra_body
        attempts = 0
        used_response_format = response_format is not None
        current_kwargs = dict(request_kwargs)
        if response_format is not None:
            current_kwargs["response_format"] = response_format
        while True:
            try:
                response = self.client.chat.completions.create(**current_kwargs)
                choice = response.choices[0] if response.choices else None
                message = getattr(choice, "message", None)
                return str(getattr(message, "content", "") or "")
            except Exception:
                if used_response_format:
                    used_response_format = False
                    current_kwargs = dict(request_kwargs)
                    continue
                attempts += 1
                if attempts >= 3:
                    raise
                time.sleep(0.8 * attempts)


class SkillRouterAgent:
    """根据题目选择 v1.4 技能树中的相关 skill。"""

    def __init__(
        self,
        client: Any,
        *,
        skills_root: Path | None = None,
        max_tokens: int = 768,
        temperature: float = 0.1,
        max_context_chars: int = 1800,
    ) -> None:
        self.client = client
        self.skills_root = skills_root or _default_skills_root()
        self.max_tokens = max(128, int(max_tokens))
        self.temperature = float(temperature)
        self.max_context_chars = max(200, int(max_context_chars))

    def route(self, problem: str) -> dict[str, Any]:
        candidates = _load_v14_skill_candidates(self.skills_root)
        if not candidates:
            return _empty_result("no_skill_catalogue")

        branch_candidates = _load_l0_branch_candidates(self.skills_root)
        branch_passes = self._route_three_passes(
            problem,
            branch_candidates,
            system_prompt=BRANCH_ROUTER_SYSTEM_PROMPT,
        )
        selected_branches = _combine_top3_votes(branch_passes, branch_candidates)
        branch_prefixes = [candidate.path for candidate in selected_branches] or [
            candidate.path for candidate in branch_candidates
        ]
        routing_candidates = [
            candidate
            for candidate in candidates
            if any(
                candidate.path.startswith(f"{prefix}/")
                for prefix in branch_prefixes
            )
        ] or list(candidates)

        route_passes = self._route_three_passes(problem, routing_candidates)
        selected = _combine_top3_votes(route_passes, routing_candidates)

        return {
            "status": "success" if selected else "empty",
            "selected_skills": [candidate.__dict__ for candidate in selected],
            "selected_branches": [candidate.__dict__ for candidate in selected_branches],
            "skill_context": [
                {
                    "name": candidate.name,
                    "path": candidate.path,
                    "content": _read_skill_excerpt(
                        self.skills_root,
                        candidate.path,
                        self.max_context_chars,
                    ),
                }
                for candidate in selected
            ],
            "routing_method": "three_top3_intersection_vote",
            "branch_route_passes": branch_passes,
            "route_passes": route_passes,
        }

    def _route_three_passes(
        self,
        problem: str,
        candidates: list[SkillCandidate],
        *,
        system_prompt: str = SKILL_ROUTER_SYSTEM_PROMPT,
    ) -> list[dict[str, Any]]:
        if not callable(getattr(self.client, "chat", None)):
            return []

        route_passes: list[dict[str, Any]] = []
        for index, perspective in enumerate(ROUTER_PERSPECTIVES, start=1):
            try:
                raw = self.client.chat(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {
                            "role": "user",
                            "content": json.dumps(
                                {
                                    "视角": perspective,
                                    "原题": str(problem or "").strip(),
                                    "候选skill": [candidate.__dict__ for candidate in candidates],
                                },
                                ensure_ascii=False,
                                indent=2,
                            ),
                            },
                    ],
                    temperature=0.0,
                    max_tokens=self.max_tokens,
                    thinking_mode=False,
                    response_format={"type": "json_object"},
                )
                parsed = _parse_router_response(raw)
            except Exception as exc:  # noqa: BLE001
                parsed = {"selected": [], "error": f"{type(exc).__name__}: {exc}"}
            route_passes.append(
                {
                    "pass": index,
                    "perspective": perspective,
                    "selected": _normalize_selected(parsed.get("selected"), candidates),
                    "error": str(parsed.get("error") or ""),
                }
            )
        return route_passes


def load_input_jsonl(path: Path, limit: int) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig") as file:
        for line in file:
            if not line.strip():
                continue
            item = json.loads(line)
            if isinstance(item, dict):
                items.append(item)
            if len(items) >= limit:
                break
    return items


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


@lru_cache(maxsize=8)
def _load_v14_skill_candidates(skills_root: Path) -> tuple[SkillCandidate, ...]:
    candidates: list[SkillCandidate] = []
    index_path = skills_root.parent.parent / "skill_index.jsonl"
    if index_path.exists():
        indexed = _load_skill_index(index_path)
        if indexed:
            return tuple(indexed)
    for skill_json in sorted(skills_root.rglob("skill.json")):
        if "registries" in skill_json.parts:
            continue
        skill_dir = skill_json.parent
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        meta = _safe_json(skill_json)
        skill_id = str(meta.get("id") or skill_dir.name).strip()
        name = str(meta.get("name") or skill_dir.name).strip()
        domain = str(meta.get("domain") or "").strip()
        unit = str(meta.get("unit") or "").strip()
        keywords = _list_of_str(meta.get("keywords"))
        base_methods = _list_of_str(meta.get("base_methods"))
        cards_value = meta.get("cards") if isinstance(meta.get("cards"), list) else []
        card_names = [
            str(card.get("name") or "").strip()
            for card in cards_value
            if isinstance(card, dict) and str(card.get("name") or "").strip()
        ]
        description = _build_v14_description(
            skill_md,
            domain=domain,
            unit=unit,
            keywords=keywords,
            base_methods=base_methods,
            card_names=card_names,
        )
        candidates.append(
            SkillCandidate(
                name=f"{skill_id}-{name}",
                path=_relative_skill_path(skills_root, skill_md),
                description=description,
            )
        )
    return tuple(_dedupe_candidates(candidates))


def _load_skill_index(index_path: Path) -> list[SkillCandidate]:
    candidates: list[SkillCandidate] = []
    try:
        lines = index_path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return []
    for line in lines:
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(record, dict):
            continue
        path = str(record.get("path") or "").strip()
        name = f"{str(record.get('id') or '').strip()}-{str(record.get('name') or '').strip()}".strip("-")
        description = str(record.get("description") or "").strip()
        if path and name:
            candidates.append(SkillCandidate(name=name, path=path, description=description))
    return candidates


@lru_cache(maxsize=8)
def _load_l0_branch_candidates(skills_root: Path) -> tuple[SkillCandidate, ...]:
    branches: list[SkillCandidate] = []
    root = skills_root.resolve()
    for entry in sorted(root.iterdir(), key=lambda item: item.name):
        if not entry.is_dir():
            continue
        if not (entry.name.startswith("L0_") or entry.name.startswith("00_")):
            continue
        readme = entry / "README.md"
        description = _first_paragraph(_safe_read(readme)) if readme.exists() else ""
        branches.append(
            SkillCandidate(
                name=entry.name,
                path=entry.name,
                description=description,
            )
        )
    return tuple(branches)


def _prefilter_candidates(
    problem: str,
    candidates: list[SkillCandidate],
    limit: int = 48,
) -> list[SkillCandidate]:
    scored = [(_candidate_score(problem, candidate), candidate) for candidate in candidates]
    scored.sort(key=lambda item: (-item[0], item[1].path))
    return [candidate for _, candidate in scored[:limit]]


def _keyword_fallback(
    problem: str,
    candidates: list[SkillCandidate],
) -> list[SkillCandidate]:
    scored = [(_candidate_score(problem, candidate), candidate) for candidate in candidates]
    scored.sort(key=lambda item: (-item[0], item[1].name))
    return [candidate for score, candidate in scored[:3] if score > 0] or [
        candidate for _, candidate in scored[:1]
    ]


def _candidate_score(problem: str, candidate: SkillCandidate) -> int:
    problem_text = str(problem or "").lower()
    haystack = f"{candidate.name} {candidate.path} {candidate.description}".lower()
    expanded_terms = _semantic_expansion_terms(problem_text)
    score = 0

    ascii_terms = re.findall(r"[a-z][a-z0-9_-]*", problem_text)
    for term in ascii_terms:
        if len(term) >= 2 and term in haystack:
            score += 8 + len(term)

    math_terms = [
        "jordan",
        "smith",
        "bonferroni",
        "kampen",
        "markov",
        "ker",
        "rank",
        "矩阵",
        "特征值",
        "特征向量",
        "极小多项式",
        "广义特征",
        "块结构",
        "零空间",
        "行列式",
        "多项式",
        "生成函数",
        "递推",
        "组合",
        "图论",
        "同伦",
        "基本群",
        "回归",
        "预测区间",
        "pde",
        "偏微分",
        "动态规划",
    ]
    for term in math_terms:
        term_lower = term.lower()
        if term_lower in problem_text and term_lower in haystack:
            score += 20 + len(term_lower)

    for term in expanded_terms:
        if term.lower() in haystack:
            score += 28 + len(term)

    score += _path_prior(problem_text, candidate.path)

    normalized_path = candidate.path.replace("\\", "/")
    if "/L2_" in normalized_path:
        score += 6
    if "/00_GLOBAL_OTHER_" in normalized_path:
        score -= 12

    for length in (4, 3, 2):
        for index in range(max(0, len(problem_text) - length + 1)):
            gram = problem_text[index : index + length]
            if all("\u4e00" <= char <= "\u9fff" for char in gram) and gram in haystack:
                score += length

    if candidate.path.count("/") >= 4:
        score += 2
    return score


def _semantic_expansion_terms(problem_text: str) -> list[str]:
    terms: list[str] = []
    if any(token in problem_text for token in ("average", "expected", "expectation", "mean")):
        terms.extend(["期望", "平均", "计数", "求和", "递推"])
    if any(token in problem_text for token in ("all 2^", "2^n", "configurations", "binary")):
        terms.extend(["二进制", "组合计数", "状态", "有限"])
    if any(token in problem_text for token in ("process", "operation", "repeatedly", "terminates", "finite")):
        terms.extend(["状态转移", "不变量", "收敛性", "递推"])
    if any(token in problem_text for token in ("last", "ending", "prefix", "suffix")):
        terms.extend(["末位分类", "前缀", "后缀"])
    return list(dict.fromkeys(terms))


def _path_prior(problem_text: str, path: str) -> int:
    normalized = path.replace("\\", "/")
    score = 0
    discrete_process = any(
        token in problem_text
        for token in (
            "coin",
            "heads",
            "tails",
            "configuration",
            "configurations",
            "steps",
            "repeatedly",
            "2^n",
            "binary",
        )
    )
    if discrete_process and "/DM_" in normalized:
        score += 80
    if discrete_process and "/D02_" in normalized:
        score += 120
    if discrete_process and "/D01_" in normalized:
        score += 50
    if discrete_process and any(branch in normalized for branch in ("/FA_", "/PDE_", "/ADV_")):
        score -= 80
    if "average" in problem_text and "/PR_" in normalized:
        score += 20
    return score


def _combine_top3_votes(
    route_passes: list[dict[str, Any]],
    candidates: list[SkillCandidate],
) -> list[SkillCandidate]:
    candidate_by_path = {candidate.path: candidate for candidate in candidates}
    selected_paths_by_pass: list[list[str]] = []
    for route_pass in route_passes:
        selected_paths = []
        for item in route_pass.get("selected", []) or []:
            path = str(item.get("path") or "").strip()
            if path in candidate_by_path and path not in selected_paths:
                selected_paths.append(path)
        if selected_paths:
            selected_paths_by_pass.append(selected_paths[:3])

    if not selected_paths_by_pass:
        return []

    intersection = set(selected_paths_by_pass[0])
    for selected_paths in selected_paths_by_pass[1:]:
        intersection &= set(selected_paths)
    allowed = intersection or _paths_with_min_votes(selected_paths_by_pass, min_votes=2)
    if not allowed:
        ranked = _rank_paths(selected_paths_by_pass, allowed=None)
        return [candidate_by_path[path] for path in ranked[:3]]
    ranked = _rank_paths(selected_paths_by_pass, allowed=allowed)
    return [candidate_by_path[path] for path in ranked[:3]]


def _rank_paths(
    selected_paths_by_pass: list[list[str]],
    *,
    allowed: set[str] | None,
) -> list[str]:
    scores: dict[str, dict[str, float]] = {}
    for selected_paths in selected_paths_by_pass:
        for rank, path in enumerate(selected_paths, start=1):
            if allowed is not None and path not in allowed:
                continue
            item = scores.setdefault(path, {"votes": 0.0, "rank_sum": 0.0})
            item["votes"] += 1.0
            item["rank_sum"] += float(rank)
    return sorted(
        scores,
        key=lambda path: (
            -scores[path]["votes"],
            scores[path]["rank_sum"] / max(1.0, scores[path]["votes"]),
            path,
        ),
    )


def _paths_with_min_votes(
    selected_paths_by_pass: list[list[str]],
    *,
    min_votes: int,
) -> set[str]:
    counts: dict[str, int] = {}
    for selected_paths in selected_paths_by_pass:
        for path in set(selected_paths):
            counts[path] = counts.get(path, 0) + 1
    return {path for path, count in counts.items() if count >= min_votes}


def _normalize_selected(
    value: Any,
    candidates: list[SkillCandidate],
) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    by_path = {candidate.path: candidate for candidate in candidates}
    by_name = {candidate.name: candidate for candidate in candidates}
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict):
            continue
        candidate = by_path.get(str(item.get("path") or "").strip()) or by_name.get(
            str(item.get("name") or "").strip()
        )
        if candidate is None or candidate.path in seen:
            continue
        seen.add(candidate.path)
        selected.append(
            {
                "name": candidate.name,
                "path": candidate.path,
                "reason": str(item.get("reason") or "").strip(),
                "confidence": _safe_float(item.get("confidence")),
            }
        )
    return selected[:3]


def _parse_router_response(raw: Any) -> dict[str, Any]:
    text = str(raw or "").strip()
    if not text:
        return {"selected": []}
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    block = _extract_balanced_json_block(text)
    target = block or text
    parsed = _try_parse_jsonish(target)
    return parsed if isinstance(parsed, dict) else {"selected": []}


def _extract_balanced_json_block(text: str) -> str:
    start = text.find("{")
    if start < 0:
        return ""
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return ""


def _try_parse_jsonish(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if not cleaned:
        return {"selected": []}
    for candidate in (cleaned, cleaned.rstrip(","), re.sub(r",\s*([}\]])", r"\1", cleaned)):
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
        try:
            parsed = ast.literal_eval(candidate)
            if isinstance(parsed, dict):
                return parsed
        except (ValueError, SyntaxError):
            pass
    return {"selected": []}


def _read_skill_excerpt(skills_root: Path, relative_path: str, max_chars: int) -> str:
    path_text, _, fragment = relative_path.partition("#")
    path = (skills_root / path_text).resolve()
    try:
        path.relative_to(skills_root.resolve())
    except ValueError:
        return ""
    text = _safe_read(path)
    if fragment:
        text = _extract_section(text, fragment) or text
    return text if len(text) <= max_chars else text[:max_chars].rstrip() + "\n..."


def _extract_section(text: str, fragment: str) -> str:
    escaped = re.escape(fragment)
    match = re.search(rf"^##\s*{escaped}\s*[:：].*$", text, re.MULTILINE)
    if not match:
        return ""
    next_match = re.search(r"^##\s*技能\s*\d+\s*[:：].*$", text[match.end() :], re.MULTILINE)
    end = match.end() + next_match.start() if next_match else len(text)
    return text[match.start() : end].strip()


def _build_v14_description(
    skill_md: Path,
    *,
    domain: str,
    unit: str,
    keywords: list[str],
    base_methods: list[str],
    card_names: list[str],
) -> str:
    text = _safe_read(skill_md)
    summary = _first_paragraph(text)
    parts = [part for part in (domain, unit, summary) if part]
    if keywords:
        parts.append("关键词：" + "、".join(keywords[:8]))
    if base_methods:
        parts.append("基础方法：" + "、".join(base_methods[:6]))
    if card_names:
        parts.append("技能卡：" + "、".join(card_names[:6]))
    return "；".join(parts)[:900]


def _first_paragraph(text: str) -> str:
    body = re.sub(r"^---\s*.*?\s*---", "", text, flags=re.DOTALL).strip()
    for block in re.split(r"\n\s*\n", body):
        block = block.strip("# \n")
        if block:
            return block
    return ""


def _relative_skill_path(skills_root: Path, path: Path) -> str:
    return path.resolve().relative_to(skills_root.resolve()).as_posix()


def _dedupe_candidates(candidates: list[SkillCandidate]) -> list[SkillCandidate]:
    deduped: list[SkillCandidate] = []
    seen: set[str] = set()
    for candidate in candidates:
        if candidate.path in seen:
            continue
        seen.add(candidate.path)
        deduped.append(candidate)
    return deduped


def _safe_json(path: Path) -> dict[str, Any]:
    try:
        parsed = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _safe_read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError:
        return ""


def _list_of_str(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _default_skills_root() -> Path:
    return Path(__file__).resolve().parent / "skill_tree_bundle_v14" / "分类路由框架_v1.4"


def _empty_result(method: str) -> dict[str, Any]:
    return {
        "status": "empty",
        "selected_skills": [],
        "skill_context": [],
        "routing_method": method,
        "route_passes": [],
    }


def _env(name: str) -> str | None:
    value = os.environ.get(name)
    return value.strip() if isinstance(value, str) and value.strip() else None


def load_input_jsonl(path: Path, limit: int) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig") as file:
        for line in file:
            if not line.strip():
                continue
            item = json.loads(line)
            if isinstance(item, dict):
                items.append(item)
            if len(items) >= limit:
                break
    return items


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
