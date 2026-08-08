from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any, Dict, List


@dataclass
class SkillRegistry:
    skills: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def register(self, name: str, **metadata: Any) -> None:
        self.skills[name] = {"name": name, **metadata}

    def list_skills(self) -> List[str]:
        return sorted(self.skills)

    def get(self, name: str) -> Dict[str, Any] | None:
        card = self.skills.get(str(name or "").strip())
        return dict(card) if card is not None else None

    @staticmethod
    def _matches_subject(card: Dict[str, Any], subject: str) -> bool:
        candidates = {
            str(card.get("subject") or "").strip(),
            *(str(value).strip() for value in card.get("subject_aliases", []) or []),
        }
        return subject in candidates

    @staticmethod
    def _matches_subfield(card: Dict[str, Any], subfield: str) -> bool:
        return subfield in {
            str(value).strip()
            for value in card.get("subfields", []) or []
            if str(value).strip()
        }

    @staticmethod
    def _matches_competition_category(
        card: Dict[str, Any], competition_category: str
    ) -> bool:
        return competition_category in {
            str(value).strip()
            for value in card.get("competition_categories", []) or []
            if str(value).strip()
        }

    @classmethod
    def _compact(
        cls,
        card: Dict[str, Any],
        *,
        problem: str = "",
        subfield: str = "",
        prompt_budget_chars: int = 6500,
    ) -> Dict[str, Any]:
        """Compile one full card into an Intern-S friendly prompt slice.

        Full cards remain available through :meth:`get` for audit and human
        review.  Runtime injection keeps only the active topic plus the safety,
        verification, and answer contracts that can change the result.  This
        prevents a 7--11 KB knowledge card from being repeated on every model
        turn while preserving the complete source files on disk.
        """

        excluded = {
            "repository_references",
            "sources",
            "source_path",
            "upstream_provenance",
            "reference_routes",
            "tags",
        }
        source = {key: value for key, value in card.items() if key not in excluded}
        topics = source.pop("topic_router", [])
        selected_topics = cls._select_topics(
            topics,
            problem,
            limit=1,
            preferred_topic=subfield,
        )
        compact: Dict[str, Any] = {
            key: source[key]
            for key in (
                "name",
                "version",
                "description",
                "subject",
                "activation_level",
                "competition_categories",
                "subfields",
            )
            if key in source
        }
        compact.update(
            {
                "decision_protocol": list(source.get("decision_protocol", []) or [])[:6],
                "active_topics": selected_topics,
                "core_invariants": list(source.get("core_invariants", []) or [])[:7],
                "verification_checks": list(source.get("verification_checks", []) or [])[:7],
                "forbidden_steps": list(source.get("forbidden_steps", []) or [])[:8],
                "answer_contract": list(source.get("answer_contract", []) or [])[:6],
            }
        )
        if source.get("intern_s_profile"):
            compact["intern_s_profile"] = source["intern_s_profile"]
        return cls._fit_budget(compact, max(1800, int(prompt_budget_chars)))

    @staticmethod
    def _select_topics(
        topics: Any,
        problem: str,
        *,
        limit: int,
        preferred_topic: str = "",
    ) -> List[Dict[str, Any]]:
        candidates = [item for item in topics if isinstance(item, dict)] if isinstance(topics, list) else []
        if not candidates:
            return []
        preferred = re.sub(r"[^0-9a-zA-Z]+", "_", str(preferred_topic or "").lower()).strip("_")
        if preferred:
            for item in candidates:
                candidate = re.sub(
                    r"[^0-9a-zA-Z]+",
                    "_",
                    str(item.get("topic") or "").lower(),
                ).strip("_")
                if candidate and (candidate == preferred or preferred.endswith(f"_{candidate}")):
                    return [dict(item)]
        haystack = str(problem or "").lower()
        ranked: list[tuple[int, int, Dict[str, Any]]] = []
        for index, item in enumerate(candidates):
            signal_text = " ".join(
                str(item.get(key) or "") for key in ("topic", "signals")
            ).lower()
            tokens = [
                token
                for token in re.split(r"[^0-9a-zA-Z\u3400-\u9fff_+-]+", signal_text)
                if len(token) >= 2
            ]
            topic_fragments = [
                token
                for token in re.split(r"[_+-]+", str(item.get("topic") or "").lower())
                if len(token) >= 3 and token not in {"and", "the"}
            ]
            tokens.extend(topic_fragments)
            score = sum(3 if token == str(item.get("topic") or "").lower() else 1 for token in tokens if token in haystack)
            ranked.append((score, -index, item))
        ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
        selected = [dict(row[2]) for row in ranked[: max(1, int(limit))]]
        # A zero-score first turn still needs a method.  The first topic is the
        # card author's general/default route and is safer than an arbitrary
        # later topic selected only by stable sorting.
        if ranked and ranked[0][0] == 0:
            selected = [dict(candidates[0])]
        return selected

    @staticmethod
    def _fit_budget(card: Dict[str, Any], budget: int) -> Dict[str, Any]:
        """Deterministically shrink optional lists until the JSON fits."""

        result = dict(card)
        list_order = (
            "verification_checks",
            "core_invariants",
            "decision_protocol",
            "forbidden_steps",
            "answer_contract",
        )
        minimums = {
            "verification_checks": 3,
            "core_invariants": 3,
            "decision_protocol": 3,
            "forbidden_steps": 2,
            "answer_contract": 3,
        }
        while len(json.dumps(result, ensure_ascii=False, default=str)) > budget:
            changed = False
            for key in list_order:
                values = result.get(key)
                if isinstance(values, list) and len(values) > minimums[key]:
                    result[key] = values[:-1]
                    changed = True
                    break
            if changed:
                continue
            description = str(result.get("description") or "")
            if len(description) > 240:
                result["description"] = description[:237] + "..."
                continue
            break
        result["runtime_compaction"] = {
            "profile": "intern_s_single_topic_v1",
            "budget_chars": budget,
        }
        return result

    def resolve(
        self,
        subject: str,
        subfield: str,
        competition_category: str = "",
        problem: str = "",
        prompt_budget_chars: int = 6500,
    ) -> List[Dict[str, Any]]:
        subject = str(subject or "").strip()
        subfield = str(subfield or "").strip()
        competition_category = str(competition_category or "").strip()
        umbrella: list[Dict[str, Any]] = []
        category_cards: list[Dict[str, Any]] = []
        category_fallbacks: list[Dict[str, Any]] = []
        specialists: list[Dict[str, Any]] = []
        legacy: list[Dict[str, Any]] = []
        for card in self.skills.values():
            if not self._matches_subject(card, subject):
                continue
            level = str(card.get("activation_level") or "legacy").strip().lower()
            if level == "subject":
                umbrella.append(card)
            elif level == "competition_category":
                if self._matches_competition_category(card, competition_category):
                    category_cards.append(card)
                elif self._matches_subfield(card, subfield):
                    category_fallbacks.append(card)
            elif level == "subfield" and self._matches_subfield(card, subfield):
                specialists.append(card)
            elif level == "legacy" and self._matches_subfield(card, subfield):
                legacy.append(card)
        selected = sorted(umbrella, key=lambda card: str(card["name"]))
        selected.extend(sorted(category_cards, key=lambda card: str(card["name"])))
        if not category_cards:
            selected.extend(
                sorted(category_fallbacks, key=lambda card: str(card["name"]))
            )
        selected.extend(sorted(specialists, key=lambda card: str(card["name"])))
        selected.extend(sorted(legacy, key=lambda card: str(card["name"])))
        if not selected:
            return []
        per_card_budget = max(1800, int(prompt_budget_chars) // len(selected))
        return [
            self._compact(
                card,
                problem=problem,
                subfield=subfield,
                prompt_budget_chars=per_card_budget,
            )
            for card in selected
        ]
