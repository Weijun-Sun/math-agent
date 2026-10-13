"""Development stress cases using new wording, not corpus answer lookup."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from math_agent.agent_ability.math_heuristics.router import index, prepare_hint
from math_agent.agent_algorithms.config import AgentConfig

# Applicability labels describe mathematical structure, not a promised solver.
CASES = [
    ("modular-residue-frequency", "Two bounded variables enter a congruence only through their residue classes.", "多变量同余计数中，值相同的剩余类需要保留重数。"),
    ("digit-prefix-state", "A decimal representation has restricted digits and must be divisible by a fixed integer.", "数位计数包含前导零和数位和限制，前缀对后续有什么影响？"),
    ("transformation-orbit", "An invariant is preserved by each transformation; does it distinguish the orbit of a target?", "反复变换的轨道是否被同一个不变量完全区分？"),
    ("functional-equation-probes", "Find all functions satisfying a functional equation for all real inputs.", "函数方程没有连续性假设，合法特殊代入能揭示什么值域信息？"),
    ("polynomial-representation", "A polynomial of bounded degree has integer roots with prescribed multiplicities.", "多项式恒等式可用根的重数或系数比较来理解。"),
    ("boundary-connectivity-state", "Count Hamiltonian paths on a narrow directed strip with prescribed endpoints.", "网格路径的边界状态除了占用，还要保存全局连通性。"),
    ("tiling-color-balance", "A region is tiled by non-overlapping domino pieces with rotations permitted.", "覆盖棋盘时用染色观察每块的资源贡献。"),
    ("adversarial-pairing", "Two players take turns and play optimally; which strategy guarantees a payoff?", "轮流博弈中，对手抢占配对后是否仍有必胜策略？"),
    ("potential-accounting", "A potential function tracks local operations that add and remove resources.", "局部操作的加权资源变化怎样累计成势函数？"),
    ("extremal-bound-witness", "Find the largest constant valid for every legal configuration, not just one example.", "最优常数的极值是否能由合法边界配置达到？"),
    ("double-counting-averaging", "Sum the same local contribution across each permutation, then use double counting.", "对所有排列汇总平均贡献，再从贡献来源双重计数。"),
    ("divisibility-valuation", "Separate a divisibility condition by prime factorization and relatively prime factors.", "整除限制中哪些素因子的赋值真正有作用？"),
    ("reachable-semigroup", "Which target belongs to the closure of a generating collection after finitely many steps?", "有限步操作的生成集合中，可达集合与闭包有什么关系？"),
    ("monotone-order-representation", "A bijection must preserve an increasing order relation.", "双射与单调条件可否压缩成顺序保持的偏序信息？"),
    ("geometric-normalization", "A tangent to a circumcircle and an angle of a triangle determine a ratio.", "角平分线的几何归一化与坐标化是否保留目标比例？"),
    ("generating-function-compression", "A generating function counts weighted independent sets and obeys a recurrence.", "递推状态的带权计数能否通过生成函数合并分类？"),
    ("root-interval-audit", "Count distinct real roots in several intervals separated by critical points.", "根的个数统计必须在单调区间内检查增根和边界根。"),
    ("finite-algebra-action", "Compare a finite group's commutator subgroup, cosets and center.", "子群、陪集与交换子描述了哪些不同的信息？"),
    ("field-conjugate-representation", "Determine a splitting field using conjugates and rational coefficients.", "域扩张的分裂域中，共轭与有理系数给出哪些独立限制？"),
    ("measure-assumption-separation", "A Lebesgue integrable function changes on a measure zero set.", "可测、可积与几乎处处的区别会不会影响测度为零的例外集合？"),
    ("analytic-transform-structure", "A Fourier transform uses a specified normalization and translation.", "围道留数与积分变换的支路和方向约定必须保留。"),
    ("ambient-intrinsic-distinction", "Is the Laplacian applied before restriction or to a function on the circle?", "环境空间的拉普拉斯与圆周内蕴算子是否相同？"),
    ("markov-stage-decomposition", "For a random walk, compute the expected time to reach an absorbing state.", "随机游动的吸收状态及停时可以按已访状态分解吗？"),
    ("probability-event-first", "Under equally likely independent choices, is probability for one person or the whole population?", "尾部概率关注某个市民还是整体溢出事件？"),
    ("numerical-error-balance", "A finite difference with a fixed step size has truncation error.", "中心差分的步长、舍入误差和条件数不能混为一谈。"),
    ("operator-adjoint-boundary", "An adjoint is defined by an inner product on a specified operator domain.", "伴随算子的分部积分边界项与定义域如何相容？"),
    ("differential-equation-structure", "A separable differential equation has a specified initial value.", "微分方程的初值与可分离结构会不会遗漏特殊解？"),
    ("optimization-dual-certificate", "A linear programming dual gives a bound for a feasible primal solution.", "线性规划的对偶可行域与最优值界怎样对应？"),
    ("statistical-target-noise", "A time series estimator targets a seasonal component and has sampling variance.", "时间数列的时间序列成分与估计量的方差分别说明什么？"),
    ("regression-projection", "Least squares regression has heteroscedastic residuals.", "异方差的回归中，残差与最小二乘估计的不确定性如何区分？"),
    ("topology-ambient-hypotheses", "Does a Cauchy sequence converge in an arbitrary complete metric space?", "完备空间的紧集与有限子覆盖要注意环境假设。"),
    ("recursive-compression-parsing", "A Lempel-Ziv encoding uses a growing dictionary and variable phrases.", "递归编码的字典与词组分解依赖哪些初始约定？"),
    ("threshold-subset-crossing", "A subset sum of bounded terms lies close to a threshold.", "子集和的阈值逼近能观察跨越阈值的跳跃吗？"),
    ("equality-forcing", "A sum of squares reaches an extremal bound through equality conditions.", "平方和的界相同是否要求多个等号条件同时取等？"),
    ("finite-field-parity-encoding", "Parity is determined by a finite field vector recording an even number of occurrences.", "奇偶翻转能用二元域的异或向量表示吗？"),
    ("matching-saturation", "A tournament schedule requires a perfect matching rather than a maximal matching.", "轮次安排的匹配无法增加，是否就等于极大匹配达到了最大？"),
    ("information-distinguishability", "Adaptive queries must distinguish all configurations for any answer.", "查询识别的信息下界取决于哪些配置还不可区分？"),
    ("interval-activity-accounting", "Total cost counts each person's stay from first match to last match.", "开始结束时间决定的区间费用可否用活跃人数累计？"),
    ("packing-separation", "An infinite sequence in a bounded interval has index-dependent separation.", "有界区间里的无限序列能否满足指定间距而避免拥挤？"),
    ("iterated-relation-rigidity", "An iterated function evaluates itself at nested indices and restricts its range.", "嵌套索引的复合函数能否借迭代函数的值域约束降低自由度？"),
    ("incidence-signature", "Rows and columns have distinct colors with prescribed incidence signatures.", "行列约束中哪些颜色集合决定关联签名？"),
    ("symmetry-multiplicity", "Count equivalence classes under rotation while keeping symmetry multiplicities.", "旋转等价的等价类要保留重数，并检查额外对称性。"),
]
NEGATIVES = [
    "Compute 7+8.", "Determine whether 5 is larger than 3.",
    "An ordered pair contains two integer values. Add them.",
    "The word normal is mentioned without a distribution or event.",
    "The graph has two named objects. State their names.",
    "A function is given; repeat its notation.",
    "Consider a matrix. No mathematical calculation is specified.",
    "There are odd objects. What are their labels?",
    "The task is simple arithmetic: 4 times 5.",
    "计算一个整数与另一个整数的和。", "给出这道题的编号。",
    "图、函数、矩阵只是题目标题，没有结构和条件。",
    "The problem asks to name a value already printed above.",
    "A count is given. Repeat the given count.",
    "An independent object has a label. Identify the label.",
    "Pairs appear in a sentence without a constraint.",
    "A root word is defined in a dictionary, unrelated to mathematics.",
    "The smallest object is already identified. Report its label.",
    "这些整数的次序已给出，不需要推断。", "请返回题目已经给出的数字。",
]


def evaluate() -> dict:
    records = []
    router = index()
    for expected, english, chinese in CASES:
        for language, text in (("en", english), ("zh", chinese)):
            route = router.search(text)
            selected = [item["name"] for item in route["selected"]]
            records.append({"text": text, "language": language, "expected": [expected],
                            "selected": selected, "correct": selected == [expected]})
    for text in NEGATIVES:
        route = router.search((text + " ") * 8)
        records.append({"text": text, "expected": [], "selected": route["selected"],
                        "correct": not route["selected"]})
    config = AgentConfig()
    for expected, english, _ in CASES:
        turns = [{"text": "Stuck: too many cases. " + english, "bottleneck": expected}] * 2
        state = {"used_reasoning_rounds": 4, "math_heuristic_state": {"turns": turns}}
        _, route = prepare_hint("unrelated original representation", state, config)
        selected = [item["name"] for item in route["selected"]]
        records.append({"text": english, "phase": "repeated_bottleneck", "expected": [expected],
                        "selected": selected, "correct": selected == [expected]})
    correct = sum(row["correct"] for row in records)
    matched = [row for row in records if row["selected"]]
    precision = sum(row["correct"] for row in matched) / len(matched) if matched else 0
    return {"cases": len(records), "correct": correct, "accuracy": correct / len(records),
            "precision": precision, "passed_90_percent": correct / len(records) >= .9 and precision >= .9,
            "scope": "Authored development stress cases, not an independently blinded test and not solver correctness.",
            "records": records}


if __name__ == "__main__":
    report = evaluate()
    path = ROOT / "output/math_heuristics_generalization_eval.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "records"}, indent=2))
    print("mismatches:", [(r["text"], r["selected"]) for r in report["records"] if not r["correct"]])
