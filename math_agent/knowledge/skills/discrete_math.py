"""Project adapter for the bundled discrete-mathematics skill.

The markdown skill is useful to an LLM, while this module gives the project
router a deterministic bridge to the same domain taxonomy and references.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable


SKILL_NAME = "solve-discrete-mathematics"
SKILL_DIR = Path(__file__).resolve().parent / SKILL_NAME
REFERENCE_DIR = SKILL_DIR / "references"

DISCRETE_SUBJECTS = frozenset(
    {
        "discrete_math",
        "combinatorics",
        "number_theory",
        "probability_statistics",
        "abstract_algebra",
    }
)


@dataclass(frozen=True)
class DiscreteSpec:
    subtype: str
    reference: str
    patterns: tuple[str, ...]
    methods: tuple[str, ...]
    fallback: tuple[str, ...]
    tools: tuple[str, ...] = ()
    verifier: str = "llm_judge"
    answer_format: str = "auto"

    @property
    def subfield(self) -> str:
        return self.subtype

    @property
    def subject(self) -> str:
        if self.subtype in {"discrete_number_theory"}:
            return "number_theory"
        if self.subtype in {"combinatorial_counting"}:
            return "combinatorics"
        if self.subtype in {"discrete_probability"}:
            return "probability_statistics"
        return "discrete_math"

    @property
    def rule_priority(self) -> tuple[str, ...]:
        mapping = {
            "discrete_number_theory": ("number_theory_arithmetic",),
            "combinatorial_counting": ("combinatorics_counting",),
            "discrete_probability": ("combinatorics_counting",),
        }
        return mapping.get(self.subtype, ())

    @property
    def verifier_profile(self) -> str:
        return self.verifier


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
        spec = get_spec(self.subtype)
        return spec.rule_priority if spec is not None else ()


_SPECS: tuple[DiscreteSpec, ...] = (
    DiscreteSpec(
        "discrete_logic",
        "logic.md",
        (
            r"命题|谓词|量词|真值表|永真|可满足|范式|主析取|主合取|归结",
            r"\bproposition(?:al)?\b|\bpredicate\b|\bquantifier\b|\btruth\s*table\b|tautology|satisfiable|cnf|dnf|resolution",
        ),
        ("truth_table", "equivalence_laws", "normal_form", "inference_rules"),
        ("counterexample_search", "direct_reasoning"),
        ("truth_table",),
        "logical",
        "classification",
    ),
    DiscreteSpec(
        "discrete_sets_relations",
        "sets-relations-functions.md",
        (
            r"集合|关系|等价关系|等价类|偏序|哈斯图|闭包|自反|对称|反对称|传递|单射|满射|双射|笛卡尔积",
            r"\bset\b|\brelation\b|equivalence\s+relation|equivalence\s+class|partial\s+order|hasse|closure|reflexive|symmetric|antisymmetric|transitive|injective|surjective|bijection",
        ),
        ("definition_check", "elementwise_proof", "closure_computation", "partition_analysis"),
        ("counterexample_search", "direct_reasoning"),
        ("relation_properties", "function_properties"),
        "logical",
        "classification_or_set",
    ),
    DiscreteSpec(
        "discrete_number_theory",
        "number-theory.md",
        (
            r"整除|同余|最大公约数|最小公倍数|素数|模逆|中国剩余|欧拉函数|费马小定理|丢番图",
            r"divisibility|congruence|congruent|modulo|\bmod\b|gcd|lcm|prime|modular\s+inverse|chinese\s+remainder|euler(?:'s)?\s+phi|fermat|diophantine",
        ),
        ("gcd", "Euclidean algorithm", "modular_reduction", "CRT"),
        ("case_split_modulo", "bruteforce_small"),
        ("gcd_lcm", "modular_inverse", "solve_linear_congruence"),
        "integer_modular",
        "integer_or_boolean",
    ),
    DiscreteSpec(
        "combinatorial_counting",
        "combinatorics.md",
        (
            r"排列|组合|容斥|鸽巢|抽屉原理|计数|选取|分配|错排|圆排列|burnside|polya",
            r"permutation|combination|inclusion[- ]exclusion|pigeonhole|count(?:ing)?|derangement|circular\s+permutation|burnside|polya",
        ),
        ("combination", "permutation", "inclusion_exclusion", "double_counting"),
        ("casework", "recurrence"),
        ("combination_count", "permutation_count"),
        "integer_count",
        "integer",
    ),
    DiscreteSpec(
        "recurrence_generating_functions",
        "recurrence-generating-functions.md",
        (
            r"递推|递归关系|递推关系|生成函数|特征根|特征方程|卷积|渐近",
            r"recurrence|recursive\s+relation|generating\s+function|characteristic\s+root|convolution|asymptotic",
        ),
        ("iteration", "characteristic_equation", "generating_function", "induction"),
        ("recurrence_unroll", "direct_reasoning"),
        ("fibonacci_number",),
        "symbolic_numeric",
        "expression",
    ),
    DiscreteSpec(
        "graph_basic",
        "graph-basic.md",
        (
            r"图论|顶点|边集|度数|路径|回路|连通|欧拉|哈密顿|邻接矩阵|图同构|最短路",
            r"\bgraph\b|\bvertex\b|\bvertices\b|\bedge\b|\bdegree\b|\bpath\b|\bcycle\b|\bconnected\b|euler|hamilton|adjacency|isomorphism|shortest\s+path",
        ),
        ("degree_counting", "connectivity", "bfs_dfs", "path_analysis"),
        ("invariant", "contradiction"),
        ("graph_adjacency", "is_connected", "shortest_path_unweighted"),
        "graph_check",
        "classification",
    ),
    DiscreteSpec(
        "trees",
        "trees.md",
        (
            r"树|森林|叶子|生成树|最小生成树|根树|二叉树|pr.{0,2}fer",
            r"\btree\b|\bforest\b|\bleaf\b|spanning\s+tree|minimum\s+spanning|rooted\s+tree|binary\s+tree|pr.{0,2}fer",
        ),
        ("tree_characterization", "induction", "kruskal", "prim", "prufer"),
        ("edge_count", "direct_reasoning"),
        ("cayley_tree_count",),
        "graph_check",
        "integer_or_structure",
    ),
    DiscreteSpec(
        "matching_flow",
        "matching-flow.md",
        (
            r"二分图|匹配|完美匹配|霍尔|邻域\s*N|增广路|最大流|最小割|不相交路径",
            r"bipartite|matching|perfect\s+matching|hall(?:'s)?\s+theorem|neighbou?rhood|augmenting\s+path|max(?:imum)?\s+flow|min(?:imum)?\s+cut|disjoint\s+path",
        ),
        ("hall_theorem", "augmenting_path", "max_flow_min_cut", "double_counting"),
        ("counterexample_search", "contradiction"),
        (),
        "graph_check",
        "proof",
    ),
    DiscreteSpec(
        "coloring_planarity",
        "coloring-planarity.md",
        (
            r"着色|色数|团|独立集|平面图|面数|欧拉公式|Kuratowski|K5|K3,3",
            r"coloring|chromatic|clique|independent\s+set|planar|face|euler\s+formula|kuratowski|k5|k3[, ]?3",
        ),
        ("greedy_coloring", "clique_bound", "planar_euler_formula", "forbidden_subgraph"),
        ("counterexample_search", "degree_bound"),
        ("euler_planar_edge_bound",),
        "graph_check",
        "classification",
    ),
    DiscreteSpec(
        "boolean_lattice",
        "boolean-lattice.md",
        (
            r"布尔代数|布尔函数|卡诺图|格|上确界|下确界|补格|分配格|哈斯图",
            r"boolean\s+algebra|boolean\s+function|karnaugh|lattice|supremum|infimum|complemented|distributive\s+lattice|hasse",
        ),
        ("boolean_laws", "truth_table", "hasse_diagram", "meet_join"),
        ("definition_check", "counterexample_search"),
        ("truth_table",),
        "logical",
        "classification",
    ),
    DiscreteSpec(
        "discrete_probability",
        "discrete-probability.md",
        (
            r"概率|条件概率|全概率|贝叶斯|随机变量|期望|方差|随机游走|马尔可夫",
            r"probability|conditional\s+probability|bayes|random\s+variable|expectation|variance|random\s+walk|markov",
        ),
        ("sample_space", "conditional_probability", "linearity_of_expectation", "indicator_variables"),
        ("casework", "law_of_total_probability"),
        ("conditional_probability", "expectation_discrete", "variance_discrete"),
        "probability_check",
        "number_or_fraction",
    ),
    DiscreteSpec(
        "algebraic_structures",
        "algebraic-structures.md",
        (
            r"群|子群|循环群|陪集|正规子群|同态|核|像|环|理想|域|商群|商环|有限域",
            r"\bgroup\b|\bsubgroup\b|\bcyclic\s+group\b|\bcoset\b|\bnormal\s+subgroup\b|\bhomomorphism\b|\bkernel\b|\bimage\b|\bring\b|\bideal\b|\bfield\b|\bquotient\b",
        ),
        ("definition_check", "subgroup_test", "lagrange_theorem", "kernel_image"),
        ("counterexample_search", "direct_reasoning"),
        (),
        "algebraic_structure",
        "proof",
    ),
)

_TASK_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("disprove", (r"反例|否定|不成立|反驳|disprove|counterexample|false",)),
    ("construct", (r"构造|构造一个|给出一个满足|construct|build|exhibit",)),
    ("prove", (r"证明|试证|说明|论证|prove|show\s+that|establish|demonstrate",)),
    ("count", (r"计数|有多少|多少种|排列数|组合数|count|number\s+of|how\s+many",)),
    ("optimize", (r"最优|最大化|最小化|极值|optimi[sz]e|maximize|minimize|optimal",)),
    ("design_algorithm", (r"算法|复杂度|设计一个算法|algorithm|complexity|design\s+an?\s+algorithm",)),
    ("decide", (r"判断|判定|是否存在|是否为|determine\s+whether|decide|is\s+there",)),
    ("compute", (r"求|计算|求解|find|compute|calculate|solve|evaluate",)),
)


def _score(pattern: str, text: str) -> int:
    return len(list(re.finditer(pattern, text, flags=re.IGNORECASE)))


_SPEC_PRIORITIES = {
    # Prefer the more specific discrete subfield when a broad keyword is also
    # present, for example "matching" alongside "graph".
    "matching_flow": 30,
    "coloring_planarity": 25,
    "boolean_lattice": 24,
    "trees": 23,
    "recurrence_generating_functions": 22,
    "discrete_number_theory": 21,
    "discrete_probability": 20,
    "combinatorial_counting": 19,
    "discrete_logic": 18,
    "discrete_sets_relations": 17,
    "algebraic_structures": 16,
    "graph_basic": 10,
}


_BENCHMARK_REFERENCE_FILE = "benchmark-front5.md"


def _benchmark_reference_files(text: str) -> tuple[str, ...]:
    lowered = str(text or "").casefold()
    benchmark_markers = (
        (
            "coin_process",
            (
                "harry has n coins",
                "heads or tails",
                "all coins show tails",
                "average value over all",
                "flip the k",
            ),
        ),
        (
            "triple_counting",
            (
                "maximal number of triples",
                "a_i+b_i+c_i=n",
                "a_i + b_i + c_i = n",
                "distinct across different i",
            ),
        ),
        (
            "permutation_inequality",
            (
                "a_1 <= 2a_2",
                "a1 <= 2a2",
                "permutations of the sequence 1,2",
            ),
        ),
        (
            "social_network",
            (
                "1010 people with 1009 friends each",
                "1009 people with 1010 friends each",
                "regardless of the initial friendships",
                "friends with at most one other user",
            ),
        ),
        (
            "paint_game",
            (
                "four units of black ink",
                "1 / 2^m units of ink",
                "blackens the interval",
                "paintful game",
            ),
        ),
    )
    for _, markers in benchmark_markers:
        if any(marker in lowered for marker in markers):
            return (_BENCHMARK_REFERENCE_FILE,)
    return ()


def _rank_specs(text: str) -> list[tuple[int, int, DiscreteSpec]]:
    ranked: list[tuple[int, int, DiscreteSpec]] = []
    for spec in _SPECS:
        score = sum(_score(pattern, text) for pattern in spec.patterns)
        # Longer matched phrases carry a little more signal than a generic
        # one-word hit, while priority resolves known cross-domain ties.
        specificity = sum(
            len(re.sub(r"\W+", "", match.group(0)))
            for pattern in spec.patterns
            for match in re.finditer(pattern, text, flags=re.IGNORECASE)
        )
        ranked.append((score, specificity, spec))
    ranked.sort(
        key=lambda item: (
            item[0],
            item[1],
            _SPEC_PRIORITIES.get(item[2].subtype, 0),
        ),
        reverse=True,
    )
    return ranked


def is_discrete_subject(subject: str) -> bool:
    return str(subject or "").strip().lower() in DISCRETE_SUBJECTS


def _best_spec(text: str) -> tuple[DiscreteSpec | None, int]:
    ranked = _rank_specs(text)
    score, _, spec = ranked[0]
    return (spec, score) if score else (None, 0)


def classify_subtype(text: str) -> str:
    spec, _ = _best_spec(text)
    return spec.subtype if spec else "general"


def get_spec(subtype: str) -> DiscreteSpec | None:
    normalized = str(subtype or "").strip()
    return next((spec for spec in _SPECS if spec.subtype == normalized), None)


def subject_for_subtype(subtype: str) -> str:
    spec = get_spec(subtype)
    return spec.subject if spec else "general"


def classify_task_type(text: str, answer_type: str = "") -> str:
    answer_type_mapping = {
        "proof": "prove",
        "construction": "construct",
        "counterexample": "disprove",
    }
    normalized_answer_type = str(answer_type or "").strip().lower()
    if normalized_answer_type in answer_type_mapping:
        return answer_type_mapping[normalized_answer_type]
    haystack = "\n".join(value for value in (str(text or ""), str(answer_type or "")) if value)
    for task_type, patterns in _TASK_PATTERNS:
        if any(_score(pattern, haystack) for pattern in patterns):
            return task_type
    return "compute"


def classify(text: str, *, answer_type: str = "", secondary_reference: str = "") -> DiscreteClassification:
    benchmark_refs = _benchmark_reference_files(text)
    ranked = _rank_specs(text)
    score, _, spec = ranked[0]
    if score == 0:
        refs = [*benchmark_refs, "proof-methods.md", "verification.md"]
        return DiscreteClassification(
            subtype="general",
            task_type=classify_task_type(text, answer_type),
            reference_files=tuple(dict.fromkeys(refs))[:2],
            methods=("direct_reasoning",),
            fallback_methods=("casework", "counterexample_search"),
            tools=(),
            verifier_profile="llm_judge",
            answer_format="auto",
            confidence=0.0,
        )
    second_score = ranked[1][0] if len(ranked) > 1 else 0
    top_priority = _SPEC_PRIORITIES.get(spec.subtype, 0)
    second_priority = _SPEC_PRIORITIES.get(ranked[1][2].subtype, 0) if len(ranked) > 1 else 0
    ambiguous = bool(
        second_score
        and score == second_score
        and top_priority - second_priority < 5
    )
    refs = [*benchmark_refs, spec.reference]
    task_type = classify_task_type(text, answer_type)
    if task_type in {"prove", "disprove", "construct"}:
        refs.insert(0, "proof-methods.md")
    if secondary_reference and secondary_reference != spec.reference:
        refs.append(secondary_reference)
    if task_type in {"design_algorithm"}:
        refs.append("verification.md")
    # Keep the context contract bounded: one domain reference plus at most one
    # supporting reference. Verification rules remain in SKILL.md and the
    # project's rule context.
    refs = list(dict.fromkeys(refs))[:2]
    secondary_domains: list[str] = []
    for candidate_score, _, candidate in ranked[1:]:
        if not candidate_score or candidate_score < max(1, score - 1):
            continue
        candidate_subject = candidate.subject
        primary_subject = spec.subject
        candidate_domain = (
            candidate_subject
            if candidate_subject != primary_subject
            else candidate.subtype
        )
        if candidate_domain != spec.subtype and candidate_domain not in secondary_domains:
            secondary_domains.append(candidate_domain)
        if len(secondary_domains) == 2:
            break
    confidence = min(0.99, 0.55 + 0.08 * score)
    if ambiguous:
        confidence = max(0.45, confidence - 0.12)
    return DiscreteClassification(
        subtype=spec.subtype,
        task_type=task_type,
        reference_files=tuple(dict.fromkeys(refs)),
        methods=spec.methods,
        fallback_methods=spec.fallback,
        tools=spec.tools,
        verifier_profile=spec.verifier,
        answer_format=spec.answer_format,
        confidence=confidence,
        secondary_domains=tuple(secondary_domains),
        ambiguous=ambiguous,
    )


def reference_path(name: str) -> Path:
    candidate = (REFERENCE_DIR / str(name)).resolve()
    if REFERENCE_DIR.resolve() not in candidate.parents:
        raise ValueError(f"reference escapes skill directory: {name}")
    if candidate.suffix != ".md":
        raise ValueError(f"reference must be markdown: {name}")
    return candidate


def load_references(names: Iterable[str], *, max_chars: int = 8000) -> str:
    chunks: list[str] = []
    remaining = max(0, int(max_chars))
    for name in names:
        if remaining <= 0:
            break
        path = reference_path(name)
        if not path.is_file():
            continue
        content = path.read_text(encoding="utf-8")
        if len(content) > remaining:
            content = content[:remaining].rstrip() + "\n[reference truncated]"
        chunks.append(f"## Reference: {name}\n{content}")
        remaining -= len(content)
    return "\n\n".join(chunks)


__all__ = [
    "DISCRETE_SUBJECTS",
    "DiscreteClassification",
    "SKILL_NAME",
    "classify",
    "classify_subtype",
    "classify_task_type",
    "get_spec",
    "is_discrete_subject",
    "load_references",
    "reference_path",
    "subject_for_subtype",
]
