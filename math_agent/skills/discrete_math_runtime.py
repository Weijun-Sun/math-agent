"""Deterministic routing bridge for the discrete mathematics skill."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


SKILL_NAME = "discrete-mathematics"
SKILL_DIR = Path(__file__).resolve().parent / "cards" / "discrete_mathematics"
REFERENCE_DIR = SKILL_DIR / "references"
DISCRETE_SUBJECTS = frozenset(
    {"discrete_math", "combinatorics", "number_theory", "probability_statistics", "abstract_algebra"}
)


@dataclass(frozen=True)
class DiscreteSpec:
    subtype: str
    reference: str
    patterns: tuple[str, ...]
    methods: tuple[str, ...]
    fallback: tuple[str, ...]
    tools: tuple[str, ...] = ()
    verifier: str = "code"

    @property
    def subject(self) -> str:
        if self.subtype == "combinatorial_counting":
            return "combinatorics"
        if self.subtype == "discrete_number_theory":
            return "number_theory"
        if self.subtype == "discrete_probability":
            return "probability_statistics"
        return "discrete_math"

    @property
    def subfield(self) -> str:
        return self.subtype

    @property
    def rule_priority(self) -> tuple[str, ...]:
        return ()


@dataclass(frozen=True)
class DiscreteClassification:
    subtype: str
    task_type: str
    reference_files: tuple[str, ...]
    methods: tuple[str, ...]
    fallback_methods: tuple[str, ...]
    tools: tuple[str, ...]
    verifier_profile: str
    answer_format: str
    confidence: float
    secondary_domains: tuple[str, ...] = ()
    ambiguous: bool = False

    @property
    def rule_priority(self) -> tuple[str, ...]:
        mapping = {
            "discrete_number_theory": ("number_theory_arithmetic",),
            "combinatorial_counting": ("combinatorics_counting",),
            "discrete_probability": ("combinatorics_counting",),
        }
        return mapping.get(self.subtype, ())


_SPECS = (
    DiscreteSpec("matching_flow", "matching-flow.md", ("matching", "bipartite", "perfect matching"), ("hall", "augmenting_path"), ("counterexample_search",), ("bipartite_matching",)),
    DiscreteSpec("finite_state_process", "proof-methods.md", ("finite state", "state transition", "configuration", "heads", "tails", "flip", "terminate", "termination"), ("well_founded_order", "potential_function", "state_transition"), ("small_case_check", "counterexample_search"), ("finite_state_search",)),
    DiscreteSpec("combinatorial_counting", "combinatorial_counting.md", ("count", "subset", "inclusion-exclusion", "how many"), ("bijection", "inclusion_exclusion", "dp"), ("enumeration",), ("combination_count",)),
    DiscreteSpec("discrete_sets_relations", "sets_relations_functions.md", ("equivalence relation", "relation", "equivalence class"), ("definition_check", "partition"), ("finite_check",), ("relation_properties",)),
    DiscreteSpec("recurrence_generating_functions", "recurrence_generating_asymptotics.md", ("recurrence", "generating function", "a_n"), ("characteristic_root", "generating_function"), ("small_case_check",), ("linear_recurrence_term",)),
    DiscreteSpec("discrete_logic", "logic_proof.md", ("tautology", "propositional", "boolean formula"), ("truth_table", "normal_form"), ("counterexample_search",), ("truth_table",)),
    DiscreteSpec("discrete_number_theory", "number_theory_crypto.md", ("modulo", "congruent", "divisibility", "prime"), ("modular_arithmetic", "gcd"), ("small_case_check",), ("chinese_remainder",)),
    DiscreteSpec("boolean_lattice", "boolean_lattices.md", ("hasse", "lattice", "distributive", "boolean"), ("poset_check", "lattice_identity"), ("finite_enumeration",), ("relation_properties",)),
    DiscreteSpec("trees", "trees_spanning_structures.md", ("spanning tree", "cayley", "tree"), ("tree_invariant", "matrix_tree"), ("enumeration",), ("cayley_tree_count",)),
    DiscreteSpec("graph_basic", "graphs_networks.md", ("graph", "shortest path", "connected", "euler"), ("bfs_dfs", "invariant"), ("counterexample_search",), ("is_bipartite",)),
    DiscreteSpec("discrete_probability", "discrete_probability.md", ("probability", "expectation", "random"), ("linearity_of_expectation", "state_dp"), ("enumeration",), ("exact_discrete_expectation",)),
    DiscreteSpec("algebraic_structures", "algebraic_structures.md", ("group", "ring", "field", "operation table"), ("closure_check", "homomorphism"), ("finite_check",), ("check_operation_table",)),
    DiscreteSpec("automata_computation", "automata_computation.md", ("automaton", "dfa", "regular language"), ("state_transition", "minimization"), ("state_search",), ("dfa_accepts",)),
)


def get_spec(subtype: str) -> DiscreteSpec | None:
    return next((spec for spec in _SPECS if spec.subtype == subtype), None)


def is_discrete_subject(subject: str) -> bool:
    return str(subject or "").strip().lower() in DISCRETE_SUBJECTS


def subject_for_subtype(subtype: str) -> str:
    spec = get_spec(subtype)
    return spec.subject if spec else "discrete_math"


def _task_type(problem: str) -> str:
    text = problem.lower()
    if re.search(r"\b(design|algorithm|complexity)\b", text):
        return "design_algorithm"
    if any(token in text for token in ("prove", "show", "demonstrate", "证明", "说明")):
        return "prove"
    if any(token in text for token in ("whether", "tautology", "determine if", "判断")):
        return "decide"
    if any(token in text for token in ("count", "how many", "number of", "多少", "计数")):
        return "count"
    return "compute"


def classify(problem: str, answer_type: str = "") -> DiscreteClassification:
    text = str(problem or "").strip()
    lowered = text.lower()
    if not text or lowered in {"please solve this problem", "solve this problem"}:
        return DiscreteClassification("general", "general", (), (), (), (), "code", "auto", 0.0)

    selected = None
    for spec in _SPECS:
        if any(signal.lower() in lowered or signal in text for signal in spec.patterns):
            selected = spec
            break
    if selected is None:
        return DiscreteClassification("general", _task_type(text), (), (), (), (), "code", answer_type or "auto", 0.0)

    refs = [selected.reference]
    if selected.subtype == "finite_state_process":
        refs.append("recurrence_generating_asymptotics.md")
    if selected.subtype in {"matching_flow", "graph_basic"}:
        refs.append("verification.md")
    return DiscreteClassification(
        selected.subtype,
        _task_type(text),
        tuple(refs[:2]),
        selected.methods,
        selected.fallback,
        selected.tools,
        selected.verifier,
        answer_type or "auto",
        0.85,
        ("graph_basic", "combinatorial_counting") if selected.subtype == "matching_flow" else (),
    )


def load_references(names: tuple[str, ...] | list[str], max_chars: int = 6500) -> str:
    parts: list[str] = []
    remaining = max(0, int(max_chars))
    for name in names:
        path = (REFERENCE_DIR / str(name)).resolve()
        if REFERENCE_DIR.resolve() not in path.parents or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        chunk = f"Reference: {name}\n{text}"[:remaining]
        parts.append(chunk)
        remaining -= len(chunk)
        if remaining <= 0:
            break
    return "\n\n".join(parts)


__all__ = ["SKILL_NAME", "DiscreteClassification", "DiscreteSpec", "classify", "get_spec", "is_discrete_subject", "load_references", "subject_for_subtype"]
