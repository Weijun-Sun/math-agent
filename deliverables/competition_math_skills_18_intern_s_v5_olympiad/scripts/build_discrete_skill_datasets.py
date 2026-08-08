"""Build deterministic, original evaluation data for the discrete-math skill.

The generated questions are parameterized checks of undergraduate concepts.
They are not copied from any upstream textbook.  Regeneration is deterministic
and validates the requested topic, language, difficulty, and split quotas.
"""

from __future__ import annotations

from fractions import Fraction
from math import comb, factorial, gcd
import json
from pathlib import Path
from typing import Any, Callable


REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT = REPO_ROOT / "data" / "eval_datasets" / "discrete_mathematics_course_coverage.jsonl"
NEGATIVE_OUTPUT = REPO_ROOT / "data" / "eval_datasets" / "discrete_mathematics_adjacent_negatives.jsonl"
AB_MANIFEST_OUTPUT = REPO_ROOT / "data" / "eval_datasets" / "discrete_mathematics_ab_manifest.jsonl"

ENGLISH_INDICES = {2, 5, 8, 11, 14, 17, 20, 23, 26, 29, 34, 38}
IMPLICIT_INDICES = {25, 26, 27, 28, 29}
ADVERSARIAL_INDICES = {35, 36, 37, 38, 39}
AB_INDICES = {0, 1, 2, 3, 4, 10, 11, 12, 13, 14, 15, 16, 17, 18, 28, 29, 30, 31, 34, 35}

TopicBuilder = Callable[[int], tuple[str, str, str, str, str, str, list[str]]]


def difficulty(index: int) -> str:
    if index < 10:
        return "easy"
    if index < 28:
        return "medium"
    return "hard"


def make_row(
    *,
    prefix: str,
    subfield: str,
    index: int,
    payload: tuple[str, str, str, str, str, str, list[str]],
) -> dict[str, Any]:
    zh_problem, en_problem, answer, zh_solution, en_solution, problem_type, tags = payload
    language = "en" if index in ENGLISH_INDICES else "zh"
    row_tags = list(dict.fromkeys(tags))
    if index in IMPLICIT_INDICES:
        row_tags.append("implicit_route")
    if index in ADVERSARIAL_INDICES:
        row_tags.append("adversarial")
    return {
        "idx": f"{prefix}-{index + 1:03d}",
        "problem": en_problem if language == "en" else zh_problem,
        "answer": str(answer),
        "solution": en_solution if language == "en" else zh_solution,
        "subject": "离散数学",
        "subfield": subfield,
        "source": "original_discrete_skill_v1",
        "language": language,
        "problem_type": problem_type,
        "difficulty": difficulty(index),
        "split": "dev" if index < 30 else "holdout",
        "tags": row_tags,
    }


def logic_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 2 + index % 5
    if level == "easy":
        answer = 2**n
        return (
            f"含有 {n} 个命题变量的真值表共有多少行？",
            f"How many rows are in a truth table with {n} propositional variables?",
            str(answer),
            f"每个变量有真、假两种取值，乘法原理给出 2^{n}={answer} 行。",
            f"Each variable has two truth values, so the product rule gives 2^{n}={answer} rows.",
            "short_answer",
            ["truth_table"],
        )
    if level == "medium":
        relation = f"R_{index}"
        return (
            f"写出命题“对每个 x，都存在 y 使 {relation}(x,y) 成立”的否定。",
            f"Negate the statement: for every x there exists y such that {relation}(x,y) holds.",
            f"存在 x，使对每个 y，¬{relation}(x,y)",
            "否定全称量词得到存在量词，再否定存在量词得到全称量词，同时否定谓词。",
            "Swap each quantifier and negate the predicate: there exists x such that for every y, the relation fails.",
            "short_answer",
            ["predicate_logic", "quantifiers"],
        )
    k = 2 + index % 7
    return (
        f"证明：若整数 n 的平方能被 {2*k} 整除，则 n 为偶数。给出最短证明路线。",
        f"Prove: if n squared is divisible by {2*k}, then integer n is even. Name the shortest proof route.",
        "逆否证明：n 为奇数时 n² 为奇数，不可能被偶数整除",
        "证明逆否命题。若 n 为奇数，则 n² 仍为奇数；而 2k 为偶数，所以 2k 不可能整除 n²。",
        "Use contraposition. If n is odd, n squared is odd, so it cannot be divisible by the even number 2k.",
        "proof",
        ["contrapositive", "adversarial_condition"],
    )


def sets_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 3 + index % 6
    if level == "easy":
        answer = 2**n
        return (
            f"一个含 {n} 个元素的有限集合有多少个子集？",
            f"How many subsets does a finite set with {n} elements have?",
            str(answer),
            f"每个元素独立选择属于或不属于子集，因此有 2^{n}={answer} 个子集。",
            f"Each element is independently included or excluded, giving 2^{n}={answer} subsets.",
            "short_answer",
            ["power_set"],
        )
    if level == "medium":
        m = 2 + index % 4
        answer = n**m
        return (
            f"从含 {m} 个元素的集合 A 到含 {n} 个元素的集合 B 共有多少个函数？",
            f"How many functions are there from an {m}-element set A to an {n}-element set B?",
            str(answer),
            f"A 的每个元素有 {n} 个像，彼此独立，共 {n}^{m}={answer} 个函数。",
            f"Each domain element has {n} choices independently, so there are {n}^{m}={answer} functions.",
            "short_answer",
            ["functions", "counting"],
        )
    modulus = 2 + index % 5
    return (
        f"在整数集合上定义 aRb 当且仅当 a≡b (mod {modulus})。R 是否为等价关系？等价类有多少种？",
        f"On the integers define aRb iff a is congruent to b modulo {modulus}. Is R an equivalence relation, and how many classes are there?",
        f"是；{modulus} 个等价类",
        f"同余关系满足自反、对称、传递；每个整数唯一落入 {modulus} 个标准剩余类之一。",
        f"Congruence is reflexive, symmetric, and transitive; the {modulus} residue classes partition the integers.",
        "proof",
        ["equivalence_relation", "modular_classes"],
    )


def counting_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 7 + index % 8
    k = 2 + index % 4
    if level == "easy":
        answer = comb(n, k)
        return (
            f"从 {n} 个不同元素中无序选出 {k} 个，共有多少种选法？",
            f"How many unordered selections of {k} objects can be made from {n} distinct objects?",
            str(answer),
            f"无序且不重复，使用组合数 C({n},{k})={answer}。",
            f"The selection is unordered without repetition, so C({n},{k})={answer}.",
            "short_answer",
            ["combination"],
        )
    if level == "medium":
        a = 12 + index
        b = 9 + index % 7
        intersection = 3 + index % 4
        answer = a + b - intersection
        return (
            f"集合 A、B 分别有 {a}、{b} 个元素，且 |A∩B|={intersection}。求 |A∪B|。",
            f"Sets A and B have {a} and {b} elements, with intersection size {intersection}. Find the union size.",
            str(answer),
            f"二集合容斥：{a}+{b}-{intersection}={answer}。",
            f"By inclusion-exclusion: {a}+{b}-{intersection}={answer}.",
            "short_answer",
            ["inclusion_exclusion"],
        )
    people = 6 + index % 5
    answer = factorial(people - 1)
    return (
        f"{people} 个不同的人围圆桌就座，只把旋转视为相同、镜像视为不同。共有多少种相对座次？",
        f"{people} distinct people sit around a round table. Rotations are identical but reflections are different. How many seatings are there?",
        str(answer),
        f"固定一人消去旋转对称，其余 {people-1} 人排列，得到 ({people}-1)!={answer}。",
        f"Fix one person to quotient rotations, then arrange the remaining {people-1}: ({people}-1)!={answer}.",
        "short_answer",
        ["circular_permutation", "symmetry"],
    )


def recurrence_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 5 + index % 8
    if level == "easy":
        answer = n * (n + 1) // 2
        return (
            f"计算求和 1+2+...+{n}。",
            f"Evaluate the sum 1+2+...+{n}.",
            str(answer),
            f"等差数列求和为 {n}({n}+1)/2={answer}。",
            f"The arithmetic-series formula gives {n}({n}+1)/2={answer}.",
            "short_answer",
            ["finite_sum"],
        )
    if level == "medium":
        a0 = 1 + index % 4
        c = 2 + index % 3
        d = 1 + index % 5
        value = a0
        for _ in range(n):
            value = c * value + d
        return (
            f"递推 a_0={a0}, a_t={c}a_(t-1)+{d}。求 a_{n}。",
            f"Let a_0={a0} and a_t={c}a_(t-1)+{d}. Find a_{n}.",
            str(value),
            f"逐次迭代或使用一阶线性递推闭式，代入 n={n} 得 {value}。",
            f"Iterating, or using the affine first-order closed form, gives a_{n}={value}.",
            "short_answer",
            ["first_order_recurrence"],
        )
    p = 2 + index % 4
    n_hard = 6 + index % 5
    value = p**n_hard
    return (
        f"序列满足 a_n={p}a_(n-1)，a_0=1。给出生成函数 A(x) 并求 a_{n_hard}。",
        f"A sequence satisfies a_n={p}a_(n-1), a_0=1. Give A(x) and find a_{n_hard}.",
        f"A(x)=1/(1-{p}x)，a_{n_hard}={value}",
        f"乘 x^n 求和得 A(x)-1={p}xA(x)，故 A(x)=1/(1-{p}x)，系数为 {p}^n。",
        f"Summing after multiplication by x^n gives A(x)-1={p}xA(x), so A(x)=1/(1-{p}x) and a_n={p}^n.",
        "derivation",
        ["generating_function", "recurrence"],
    )


def graph_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 5 + index % 8
    if level == "easy":
        answer = n * (n - 1) // 2
        return (
            f"完全图 K_{n} 有多少条边？",
            f"How many edges does the complete graph K_{n} have?",
            str(answer),
            f"每条边对应一对不同顶点，所以边数 C({n},2)={answer}。",
            f"Each edge is an unordered vertex pair, so C({n},2)={answer}.",
            "short_answer",
            ["complete_graph", "degree_sum"],
        )
    if level == "medium":
        cycle = 4 + index % 7
        answer = "是" if cycle % 2 == 0 else "否"
        en_answer = "yes" if cycle % 2 == 0 else "no"
        return (
            f"圈图 C_{cycle} 是否为二分图？",
            f"Is the cycle graph C_{cycle} bipartite?",
            en_answer if index in ENGLISH_INDICES else answer,
            f"圈图二分当且仅当圈长为偶数；{cycle} {'为偶数' if cycle % 2 == 0 else '为奇数'}。",
            f"A cycle is bipartite iff its length is even; {cycle} is {'even' if cycle % 2 == 0 else 'odd'}.",
            "true_false",
            ["bipartite", "odd_cycle"],
        )
    vertices = 6 + index % 7
    bound = 3 * vertices - 6
    edges = bound + 1
    return (
        f"一个简单连通图有 {vertices} 个顶点和 {edges} 条边。它能否为平面图？",
        f"A simple connected graph has {vertices} vertices and {edges} edges. Can it be planar?",
        "不能" if index not in ENGLISH_INDICES else "no",
        f"若平面则应满足 e≤3v-6={bound}，但 {edges}>{bound}，矛盾。",
        f"Planarity would require e<=3v-6={bound}, but {edges}>{bound}.",
        "proof",
        ["planar_bound", "necessary_condition"],
    )


def tree_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 4 + index % 8
    if level == "easy":
        answer = n - 1
        return (
            f"一棵有 {n} 个顶点的有限树有多少条边？",
            f"How many edges does a finite tree with {n} vertices have?",
            str(answer),
            f"有限树满足 |E|=|V|-1，所以有 {answer} 条边。",
            f"A finite tree has |E|=|V|-1, hence {answer} edges.",
            "short_answer",
            ["tree_invariant"],
        )
    if level == "medium":
        answer = n ** (n - 2)
        return (
            f"在 {n} 个标号顶点上共有多少棵不同的树？",
            f"How many labeled trees are there on {n} vertices?",
            str(answer),
            f"由 Cayley 公式，数量为 {n}^({n}-2)={answer}。",
            f"Cayley's formula gives {n}^({n}-2)={answer}.",
            "short_answer",
            ["Cayley", "labeled_tree"],
        )
    internal = 3 + index % 7
    leaves = internal + 1
    return (
        f"一棵每个内部顶点恰有两个孩子的有限根树有 {internal} 个内部顶点。叶子数是多少？",
        f"A finite rooted full binary tree has {internal} internal vertices. How many leaves does it have?",
        str(leaves),
        f"满二叉树中边数既为 2i，又为 i+l-1，故 l=i+1={leaves}。",
        f"In a full binary tree, 2i=i+l-1, hence l=i+1={leaves}.",
        "derivation",
        ["full_binary_tree", "degree_count"],
    )


def number_theory_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    a = 24 + index
    b = 36 + 2 * index
    if level == "easy":
        answer = gcd(a, b)
        return (
            f"求 gcd({a},{b})。",
            f"Compute gcd({a},{b}).",
            str(answer),
            f"使用欧几里得算法得到最大公约数 {answer}。",
            f"The Euclidean algorithm gives gcd={answer}.",
            "short_answer",
            ["gcd", "Euclidean_algorithm"],
        )
    if level == "medium":
        primes = [11, 13, 17, 19, 23, 29, 31]
        modulus = primes[index % len(primes)]
        base = 2 + index % 7
        while gcd(base, modulus) != 1:
            base += 1
        inverse = pow(base, -1, modulus)
        return (
            f"求 {base} 在模 {modulus} 下的乘法逆元，取最小非负剩余。",
            f"Find the least nonnegative inverse of {base} modulo {modulus}.",
            str(inverse),
            f"扩展 Euclid 给出 {base}·{inverse}≡1 (mod {modulus})。",
            f"Extended Euclid gives {base}*{inverse} congruent to 1 modulo {modulus}.",
            "short_answer",
            ["modular_inverse"],
        )
    r3 = index % 3
    r5 = (index + 2) % 5
    solution = next(x for x in range(15) if x % 3 == r3 and x % 5 == r5)
    return (
        f"求同余组 x≡{r3} (mod 3), x≡{r5} (mod 5) 的最小非负解。",
        f"Find the least nonnegative solution of x={r3} mod 3 and x={r5} mod 5.",
        str(solution),
        f"模数互素，CRT 给出模15唯一解；代回可得 x={solution}。",
        f"The coprime CRT gives one class modulo 15; substitution gives x={solution}.",
        "short_answer",
        ["CRT", "substitution_check"],
    )


def boolean_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 2 + index % 6
    if level == "easy":
        answer = 2**n
        return (
            f"含 {n} 个原子的幂集布尔代数有多少个元素？",
            f"How many elements are in the power-set Boolean algebra on {n} atoms?",
            str(answer),
            f"每个元素是原子集合的一个子集，所以共有 2^{n}={answer} 个。",
            f"Each element is a subset of the atoms, so there are 2^{n}={answer}.",
            "short_answer",
            ["Boolean_algebra", "power_set"],
        )
    if level == "medium":
        a = 2 + index % 5
        b = 3 + index % 7
        meet = gcd(a, b)
        join = a * b // meet
        return (
            f"在正整数按整除关系构成的偏序中，求 {a} 与 {b} 的 meet 和 join。",
            f"In the divisibility order on positive integers, find the meet and join of {a} and {b}.",
            f"meet={meet}, join={join}",
            f"整除格中的 meet 为 gcd={meet}，join 为 lcm={join}。",
            f"In the divisibility lattice, meet is gcd={meet} and join is lcm={join}.",
            "short_answer",
            ["lattice", "meet_join"],
        )
    return (
        f"判断布尔恒等式 x∨(x∧y)=x 是否对所有 x,y 成立，并说明依据。",
        "Does the Boolean identity x OR (x AND y)=x hold for all x,y? Justify.",
        "成立" if index not in ENGLISH_INDICES else "yes",
        "这是吸收律；也可对 x,y 的四种赋值逐行验证。",
        "This is the absorption law and can also be verified on all four truth assignments.",
        "proof",
        ["Boolean_identity", "absorption"],
    )


def algebra_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 3 + index % 7
    if level == "easy":
        return (
            f"集合 Z_{n} 配模 {n} 加法是否构成 Abel 群？",
            f"Does Z_{n} under addition modulo {n} form an abelian group?",
            "是" if index not in ENGLISH_INDICES else "yes",
            "模加法封闭且结合，0为单位元，每个 a 的逆元是 -a，且交换。",
            "Modular addition is closed and associative, has identity 0, inverse -a for every a, and is commutative.",
            "proof",
            ["finite_group", "modular_addition"],
        )
    if level == "medium":
        return (
            f"在含 {n} 个元素的全序集上定义 a*b=max(a,b)。该代数系统是否为幺半群？",
            f"On a totally ordered {n}-element set define a*b=max(a,b). Is this a monoid?",
            "是" if index not in ENGLISH_INDICES else "yes",
            "max 运算封闭且结合，最小元素是双侧单位元，因此为交换幺半群；除单位元外通常不可逆。",
            "The max operation is closed and associative, and the least element is a two-sided identity, so it is a commutative monoid.",
            "proof",
            ["monoid", "max_operation"],
        )
    return (
        f"在至少含两个元素的集合 S 上定义 a*b=a。它是半群、幺半群还是群？",
        "On a set S with at least two elements define a*b=a. Is it a semigroup, monoid, or group?",
        "半群，但不是幺半群或群",
        "(a*b)*c=a=a*(b*c)，故结合；若有双侧单位元 e，则 a*e=a 但 e*a=e 必须等于 a，对所有 a 不可能。",
        "Associativity holds because both bracketings equal a. A two-sided identity would require e*a=a, but e*a=e for all a, impossible when S has at least two elements.",
        "proof",
        ["semigroup", "counterexample_identity"],
    )


def automata_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 4 + index % 8
    if level == "easy":
        ones = index % (n + 1)
        string = "1" * ones + "0" * (n - ones)
        accepted = ones % 2 == 0
        return (
            f"一个 DFA 用两个状态记录二进制串中 1 的奇偶性，偶数态为接受态。字符串 {string} 是否接受？",
            f"A two-state DFA tracks parity of 1s and accepts the even state. Is {string} accepted?",
            ("是" if accepted else "否") if index not in ENGLISH_INDICES else ("yes" if accepted else "no"),
            f"该串含 {ones} 个1，数量为{'偶数' if accepted else '奇数'}。",
            f"The string has {ones} ones, which is {'even' if accepted else 'odd'}.",
            "true_false",
            ["DFA", "state_invariant"],
        )
    if level == "medium":
        modulus = 2 + index % 5
        return (
            f"识别一元字母表上长度能被 {modulus} 整除的语言，最少需要多少个 DFA 状态？",
            f"Over a unary alphabet, how many DFA states are minimally needed to recognize lengths divisible by {modulus}?",
            str(modulus),
            f"状态记录长度模 {modulus} 的剩余，共 {modulus} 种且两两可区分。",
            f"States record length modulo {modulus}; all {modulus} residues are pairwise distinguishable.",
            "proof",
            ["DFA_minimization", "Myhill_Nerode"],
        )
    return (
        "语言 L={0^n1^n:n>=0} 是否为正则语言？",
        "Is L={0^n1^n:n>=0} a regular language?",
        "否" if index not in ENGLISH_INDICES else "no",
        "用泵引理：任取泵长度 p，选 0^p1^p；前 p 个字符中的非空泵段全为0，泵后0与1数量不同。",
        "By the pumping lemma, choose 0^p1^p. Any nonempty pumped segment in the first p symbols contains only 0s, so pumping breaks equality.",
        "proof",
        ["nonregular", "pumping_lemma"],
    )


def probability_problem(index: int) -> tuple[str, str, str, str, str, str, list[str]]:
    level = difficulty(index)
    n = 3 + index % 7
    if level == "easy":
        favorable = 1 + index % 6
        probability = Fraction(favorable, 6)
        return (
            f"掷一枚公平六面骰子，点数不超过 {favorable} 的概率是多少？",
            f"Roll a fair six-sided die. What is the probability of a result at most {favorable}?",
            str(probability),
            f"六个结果等可能，其中 {favorable} 个有利，概率为 {probability}。",
            f"There are {favorable} favorable outcomes among six equally likely outcomes, so the probability is {probability}.",
            "short_answer",
            ["finite_sample_space"],
        )
    if level == "medium":
        k = index % (n + 1)
        probability = Fraction(comb(n, k), 2**n)
        return (
            f"独立抛 {n} 次公平硬币，恰有 {k} 次正面的概率是多少？",
            f"Flip a fair coin independently {n} times. What is the probability of exactly {k} heads?",
            str(probability),
            f"共有 2^{n} 个等可能序列，有利序列 C({n},{k}) 个，概率为 {probability}。",
            f"There are 2^{n} equiprobable strings and C({n},{k}) favorable strings, giving {probability}.",
            "short_answer",
            ["binomial_counting", "exact_fraction"],
        )
    p = Fraction(1 + index % 4, 5)
    trials = 5 + index % 8
    expectation = trials * p
    return (
        f"进行 {trials} 次成功概率为 {p} 的独立试验，令 X 为成功次数。求 E[X]。",
        f"Run {trials} independent trials with success probability {p}; let X be the number of successes. Find E[X].",
        str(expectation),
        f"写 X 为 {trials} 个指示变量之和，线性期望给出 E[X]={trials}·{p}={expectation}。",
        f"Write X as a sum of {trials} indicators; linearity gives E[X]={trials}*{p}={expectation}.",
        "derivation",
        ["indicator_variables", "expectation"],
    )


TOPICS: list[tuple[str, str, str, TopicBuilder]] = [
    ("DM-LOGIC", "discrete_logic_proof", "logic", logic_problem),
    ("DM-SETS", "discrete_sets_relations_functions", "sets", sets_problem),
    ("DM-COUNT", "discrete_combinatorial_counting", "counting", counting_problem),
    ("DM-REC", "discrete_recurrence_generating_asymptotics", "recurrence", recurrence_problem),
    ("DM-GRAPH", "discrete_graphs_networks", "graph", graph_problem),
    ("DM-TREE", "discrete_trees_spanning_structures", "tree", tree_problem),
    ("DM-NT", "discrete_number_theory_crypto", "number_theory", number_theory_problem),
    ("DM-BOOL", "discrete_boolean_lattices", "boolean", boolean_problem),
    ("DM-ALG", "discrete_algebraic_structures", "algebraic_structures", algebra_problem),
    ("DM-AUTO", "discrete_automata_computation", "automata", automata_problem),
    ("DM-PROB", "discrete_probability", "probability", probability_problem),
]


def build_course_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for prefix, subfield, _, builder in TOPICS:
        for index in range(40):
            rows.append(
                make_row(
                    prefix=prefix,
                    subfield=subfield,
                    index=index,
                    payload=builder(index),
                )
            )
    return rows


def build_negative_rows() -> list[dict[str, Any]]:
    domains = [
        (
            "probability_statistics",
            "概率论",
            lambda i: f"连续随机变量 X 服从参数为 {i + 1} 的指数分布，求其密度积分与分位数。",
            lambda i: f"A continuous random variable X is exponential with rate {i + 1}; compute a density integral and quantile.",
        ),
        (
            "probability_statistics",
            "随机过程",
            lambda i: f"设 N(t) 为强度 {i + 1} 的 Poisson 过程，求首次到达时间分布。",
            lambda i: f"Let N(t) be a Poisson process of rate {i + 1}; find the first-arrival distribution.",
        ),
        (
            "abstract_algebra",
            "抽象代数",
            lambda i: f"研究阶为 {2 * (i + 2)} 的群的正规子群、商群与 Sylow 子群结构。",
            lambda i: f"Study normal subgroups, quotient groups, and Sylow subgroups of a group of order {2 * (i + 2)}.",
        ),
        (
            "calculus",
            "数学分析",
            lambda i: f"求函数 f(x)=x^{i % 5 + 2}e^x 的导数与不定积分。",
            lambda i: f"Differentiate and integrate f(x)=x^{i % 5 + 2}e^x.",
        ),
        (
            "linear_algebra",
            "高等代数",
            lambda i: f"求一个 {2 + i % 4} 阶实矩阵的特征值、Jordan 标准形与相似变换矩阵。",
            lambda i: f"Find eigenvalues, Jordan form, and a similarity transform for a real matrix of order {2 + i % 4}.",
        ),
        (
            "general",
            "程序设计",
            lambda i: f"用 Python 实现文件排序程序并分析第 {i + 1} 个测试用例中的运行时异常。",
            lambda i: f"Implement file sorting in Python and debug the runtime error in test case {i + 1}.",
        ),
    ]
    rows: list[dict[str, Any]] = []
    for index in range(220):
        expected_subject, category, zh_builder, en_builder = domains[index % len(domains)]
        language = "en" if index % 4 == 0 else "zh"
        rows.append(
            {
                "idx": f"DM-NEG-{index + 1:03d}",
                "problem": en_builder(index) if language == "en" else zh_builder(index),
                "subject": category,
                "expected_subject": expected_subject,
                "is_discrete_target": False,
                "language": language,
                "source": "original_discrete_skill_negative_v1",
                "tags": ["adjacent_negative", expected_subject],
            }
        )
    return rows


def build_ab_manifest(course_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Select 20 fixed rows per topic without exposing gold answers."""

    selected: list[dict[str, Any]] = []
    for row in course_rows:
        topic_index = int(str(row["idx"]).rsplit("-", 1)[1]) - 1
        if topic_index not in AB_INDICES:
            continue
        selected.append(
            {
                key: row[key]
                for key in (
                    "idx",
                    "problem",
                    "subject",
                    "subfield",
                    "language",
                    "difficulty",
                    "split",
                    "problem_type",
                    "tags",
                )
            }
        )
    return selected


def validate_course_rows(rows: list[dict[str, Any]]) -> None:
    assert len(rows) == 440
    ids = [row["idx"] for row in rows]
    assert len(ids) == len(set(ids))
    for _, subfield, _, _ in TOPICS:
        topic_rows = [row for row in rows if row["subfield"] == subfield]
        assert len(topic_rows) == 40
        assert sum(row["split"] == "dev" for row in topic_rows) == 30
        assert sum(row["split"] == "holdout" for row in topic_rows) == 10
        assert sum(row["language"] == "en" for row in topic_rows) == 12
        assert sum(row["difficulty"] == "easy" for row in topic_rows) == 10
        assert sum(row["difficulty"] == "medium" for row in topic_rows) == 18
        assert sum(row["difficulty"] == "hard" for row in topic_rows) == 12
        assert sum("implicit_route" in row["tags"] for row in topic_rows) >= 5
        assert sum("adversarial" in row["tags"] for row in topic_rows) >= 5
        assert all(row["problem"].strip() and row["answer"].strip() and row["solution"].strip() for row in topic_rows)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows) + "\n"
    path.write_text(content, encoding="utf-8")


def main() -> None:
    rows = build_course_rows()
    negative_rows = build_negative_rows()
    ab_manifest = build_ab_manifest(rows)
    validate_course_rows(rows)
    assert len(negative_rows) == 220
    assert len({row["idx"] for row in negative_rows}) == 220
    assert len(ab_manifest) == 220
    assert len({row["idx"] for row in ab_manifest}) == 220
    assert all(
        sum(row["subfield"] == subfield for row in ab_manifest) == 20
        for _, subfield, _, _ in TOPICS
    )
    assert all("answer" not in row and "solution" not in row for row in ab_manifest)
    write_jsonl(OUTPUT, rows)
    write_jsonl(NEGATIVE_OUTPUT, negative_rows)
    write_jsonl(AB_MANIFEST_OUTPUT, ab_manifest)
    print(f"wrote {len(rows)} rows to {OUTPUT}")
    print(f"wrote {len(negative_rows)} rows to {NEGATIVE_OUTPUT}")
    print(f"wrote {len(ab_manifest)} rows to {AB_MANIFEST_OUTPUT}")


if __name__ == "__main__":
    main()
