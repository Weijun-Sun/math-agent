# 代码审查请求：数学解题 Meta-Agent SymPy 工具链引入

> 请独立验证以下代码变更的正确性。本文档包含所有关键代码片段和验证问题，无需访问原始仓库。

---

## 一、背景

数学解题 Meta-Agent 系统（挑战杯竞赛项目）新增了 `agent_core/sympy_tools.py` 模块，并修改了 `user_agent.py` 和 `agent_core/answer_check.py`，引入 SymPy 符号计算工具链替代6条手写正则规则求解器。

**核心设计原则**：
- 混合模式：6条符号规则用 SymPy 重写，3条纯整数规则保留原样
- Fallback 链：SymPy 失败 → 原正则规则 → 返回 `None` → 尝试下一条规则 → LLM
- 向下兼容：`_try_rule_solve` 返回格式不变，仅新增 `engine` 字段

---

## 二、请验证的核心代码

### 2.1 `agent_core/sympy_tools.py` — LaTeX 解析层（第1-211行）

```python
"""SymPy tool module for the math-solving Meta-Agent."""

from __future__ import annotations
import re
import signal
import sympy
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from fractions import Fraction
from typing import Any, Callable, Optional

SYMPY_TIMEOUT: float = 5.0
ANSWER_CHECK_TIMEOUT: float = 3.0


def extract_latex_fragments(text: str) -> list[str]:
    """Extract all $...$ or $$...$$ delimited LaTeX fragments from text."""
    fragments: list[str] = []
    pattern = re.compile(r"\$\$(.+?)\$\$|\$([^$]+?)\$", re.DOTALL)
    for match in pattern.finditer(text):
        frag = match.group(1) or match.group(2)
        if frag and frag.strip():
            fragments.append(frag.strip())
    return fragments


def _clean_latex(raw: str) -> str:
    """Remove LaTeX commands that interfere with parse_latex."""
    text = raw.strip()
    text = text.replace("\\left", "").replace("\\right", "")
    text = text.replace("\\,", "")
    text = re.sub(r"\\text\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\\mathrm\{([^{}]*)\}", r"\1", text)
    text = text.replace("\\displaystyle", "")
    return text.strip()


def _preprocess_for_parse_latex(latex: str) -> str:
    """Preprocess LaTeX string for parse_latex compatibility."""
    text = latex.strip()
    text = re.sub(r"^\$+|\$+$", "", text).strip()
    text = re.sub(r"^\\\(|\\\)$", "", text).strip()
    text = re.sub(r"^\\\[|\\\]$", "", text).strip()
    text = re.sub(r"^[fFgGyY]\s*\(\s*[a-zA-Z]\s*\)\s*=\s*", "", text).strip()
    text = _clean_latex(text)
    return text


def parse_latex_safe(latex_str: str) -> Optional[sympy.Expr]:
    """Safely call sympy.parsing.latex.parse_latex, catching all exceptions."""
    cleaned = _preprocess_for_parse_latex(latex_str)
    if not cleaned:
        return None
    try:
        from sympy.parsing.latex import parse_latex
        expr = parse_latex(cleaned)
        if expr is not None:
            return sympy.sympify(expr)
    except Exception:
        pass
    return None


def _normalize_expression_for_sympify(expr_str: str) -> str:
    """Convert common LaTeX notation to a form sympify can understand."""
    text = expr_str.strip()
    text = re.sub(r"^\$+|\$+$", "", text).strip()
    # \frac{a}{b} → (a)/(b)
    def _frac_replace(match: re.Match) -> str:
        num = match.group(1).strip()
        den = match.group(2).strip()
        return f"({num})/({den})"
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", _frac_replace, text)
    text = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"sqrt(\1)", text)
    for func in ("sin", "cos", "tan", "log", "ln", "exp", "sec", "csc", "cot"):
        text = text.replace(f"\\{func}", func)
    text = text.replace("ln", "log")  # SymPy uses log() for natural log
    text = text.replace("\\pi", "pi")
    text = text.replace("\\infty", "oo")
    text = re.sub(r"\^\{([^{}]+)\}", r"**(\1)", text)
    text = re.sub(r"\^(\d)", r"**\1", text)
    text = text.replace("\\left", "").replace("\\right", "").replace("\\,", "")
    text = re.sub(r"(?<=\d)(?=[a-zA-Z(])", "*", text)
    text = re.sub(r"(?<=[)])(?=\d|[a-zA-Z(])", "*", text)
    text = re.sub(r"\\[a-zA-Z]+", "", text)
    return text.strip()


def regex_extract_and_sympify(problem: str) -> Optional[sympy.Expr]:
    """Fallback parser: extract key math fragments via regex, then sympify."""
    fragments = extract_latex_fragments(problem)
    for frag in fragments:
        candidates: list[str] = []
        if "=" in frag:
            parts = frag.split("=", 1)
            rhs = parts[1].strip()
            candidates.append(rhs)
            candidates.append(frag)
        else:
            candidates.append(frag)
        for candidate in candidates:
            normalized = _normalize_expression_for_sympify(candidate)
            if not normalized:
                continue
            try:
                expr = sympy.sympify(normalized)
                if expr is not None:
                    return expr
            except Exception:
                continue
    return None


def latex_to_sympy(problem: str) -> Optional[sympy.Expr]:
    """Three-layer fallback main entry for LaTeX → SymPy conversion.

    Layer 1: extract_latex_fragments → parse_latex_safe
    Layer 2: regex_extract_and_sympify
    Layer 3: Return None
    """
    fragments = extract_latex_fragments(problem)
    for frag in fragments:
        candidates: list[str] = [frag]
        if "=" in frag:
            rhs = frag.split("=", 1)[1].strip()
            if rhs:
                candidates.insert(0, rhs)
        for candidate in candidates:
            expr = parse_latex_safe(candidate)
            if expr is not None:
                return expr
    expr = regex_extract_and_sympify(problem)
    if expr is not None:
        return expr
    return None
```

---

### 2.2 `agent_core/sympy_tools.py` — 超时控制（第287-333行）

```python
class _TimeoutError(Exception):
    """Internal timeout exception for signal-based timeout."""


def _timeout_handler(signum: int, frame: Any) -> None:
    raise _TimeoutError("SymPy computation timed out")


def run_with_timeout(
    func: Callable,
    args: tuple = (),
    kwargs: dict | None = None,
    timeout: float = SYMPY_TIMEOUT,
) -> Any:
    """Execute func within a time limit, returning None on timeout/error.

    Uses signal.alarm on Unix; falls back to ThreadPoolExecutor on Windows.
    """
    if kwargs is None:
        kwargs = {}

    if hasattr(signal, "SIGALRM"):  # Unix
        old_handler = signal.getsignal(signal.SIGALRM)
        try:
            signal.signal(signal.SIGALRM, _timeout_handler)
            signal.setitimer(signal.ITIMER_REAL, timeout)
            result = func(*args, **kwargs)
            signal.alarm(0)
            return result
        except (_TimeoutError, Exception):
            signal.alarm(0)
            return None
        finally:
            signal.signal(signal.SIGALRM, old_handler)
    else:  # Windows fallback
        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(func, *args, **kwargs)
                return future.result(timeout=timeout)
        except (FuturesTimeoutError, Exception):
            return None
```

**【验证问题 Q1】**：Unix 路径中，`signal.setitimer(signal.ITIMER_REAL, timeout)` 和 `signal.alarm(0)` 的使用是否正确？`finally` 块中只恢复了 `SIGALRM` handler 但没有调用 `signal.alarm(0)` 取消定时器，是否会有残留定时器问题？

---

### 2.3 `agent_core/sympy_tools.py` — 微积分规则求解器（第551-656行，节选）

```python
def elementary_calculus(problem: str) -> Optional[str]:
    """Solve elementary calculus problems using SymPy (derivative, integral, limit)."""
    is_derivative = bool(re.search(r"导数|derivative|f'\s*\(|f′\s*\(", problem, re.IGNORECASE))
    is_integral = bool(re.search(r"\\int", problem))
    is_limit = bool(re.search(r"\\lim", problem))

    if not any([is_derivative, is_integral, is_limit]):
        return None

    x = sympy.Symbol("x")

    # --- Derivative ---
    if is_derivative:
        point = _extract_derivative_point(problem)
        if point is None:
            return None
        f_match = re.search(r"(?:y|f\s*\(\s*x\s*\))\s*=\s*\$([^$]+)\$", problem)
        if not f_match:
            f_match = re.search(
                r"(?:y|f\s*\(\s*x\s*\))\s*=\s*([^，。,\n]+?)(?:\s*(?:在|的|处|at|point|value|，|,|。|\n|$))",
                problem,
            )
        if not f_match:
            return None
        expr_latex = f_match.group(1).strip().strip("$")
        expr = parse_latex_safe(expr_latex)
        if expr is None:
            normalized = _normalize_expression_for_sympify(expr_latex)
            try:
                expr = sympy.sympify(normalized)
            except Exception:
                return None

        def _compute_deriv():
            deriv = sympy.diff(expr, x)
            return deriv.subs(x, point)

        result = run_with_timeout(_compute_deriv, timeout=SYMPY_TIMEOUT)
        if result is not None:
            return normalize_result(result)

    # --- Definite Integral ---
    if is_integral:
        params = _extract_integral_bounds(problem)
        if params is None:
            return None
        lower, upper, integrand_latex = params
        expr = parse_latex_safe(integrand_latex)
        if expr is None:
            normalized = _normalize_expression_for_sympify(integrand_latex)
            try:
                expr = sympy.sympify(normalized)
            except Exception:
                return None

        def _compute_integral():
            return sympy.integrate(expr, (x, lower, upper))

        result = run_with_timeout(_compute_integral, timeout=SYMPY_TIMEOUT)
        if result is not None:
            return normalize_result(result)

    # --- Limit ---
    if is_limit:
        params = _extract_limit_params(problem)
        if params is None:
            return None
        point, expr_latex = params
        expr = parse_latex_safe(expr_latex)
        if expr is None:
            normalized = _normalize_expression_for_sympify(expr_latex)
            try:
                expr = sympy.sympify(normalized)
            except Exception:
                return None

        # Special case: sin(x)/x as x→0
        if point == 0:
            try:
                if sympy.simplify(expr - sympy.sin(x)) == 0:
                    return "1"
            except Exception:
                pass

        def _compute_limit():
            return sympy.limit(expr, x, point)

        result = run_with_timeout(_compute_limit, timeout=SYMPY_TIMEOUT)
        if result is not None:
            return normalize_result(result)

    return None
```

**【验证问题 Q2】**：`is_derivative`、`is_integral`、`is_limit` 三个分支是顺序执行的（非 `elif`）。如果一道题同时命中 `is_derivative=True` 且 `is_integral=True`（理论上不应同时出现，但若题面含有混淆词汇），代码会先尝试 derivative，成功则提前 return，否则继续尝试 integral。这个逻辑是否符合预期？有无需要用 `elif` 替代的理由？

**【验证问题 Q3】**：极限的特殊情况检测代码：
```python
if point == 0:
    try:
        if sympy.simplify(expr - sympy.sin(x)) == 0:
            return "1"
    except Exception:
        pass
```
这里先判断 `point == 0`，再检查 `expr == sin(x)` 来返回极限为1（lim_{x→0} sin(x)/x = 1）。但这个判断条件实际上是 `expr == sin(x)` 而不是 `expr == sin(x)/x`。当 `expr = sin(x)/x` 时，`sympy.simplify(expr - sin(x))` 是否会等于0？这里是否有逻辑错误？

---

### 2.4 `agent_core/sympy_tools.py` — 线性代数规则求解器（第659-727行）

```python
def linear_algebra_symbolic(problem: str) -> Optional[str]:
    """Solve linear algebra problems using SymPy Matrix."""
    matrix_data = _extract_matrix_entries(problem)
    if matrix_data is None:
        diag_match = re.search(r"\\operatorname\{diag\}\(([^)]+)\)", problem)
        if diag_match and re.search(r"特征值|eigenvalue", problem, re.IGNORECASE):
            entries = []
            for val in re.split(r"\s*,\s*", diag_match.group(1).strip()):
                try:
                    entries.append(sympy.sympify(val))
                except Exception:
                    return None
            if entries:
                return ",".join(normalize_result(e) for e in sorted(entries))
        return None

    try:
        mat_rows = []
        for row in matrix_data:
            parsed_row = []
            for cell in row:
                cell = cell.strip().strip("$")
                val = parse_latex_safe(cell)
                if val is None:
                    val = sympy.sympify(_normalize_expression_for_sympify(cell))
                parsed_row.append(val)
            mat_rows.append(parsed_row)
        mat = sympy.Matrix(mat_rows)
    except Exception:
        return None

    if re.search(r"行列式|determinant", problem, re.IGNORECASE):
        def _compute_det():
            return mat.det()
        result = run_with_timeout(_compute_det, timeout=SYMPY_TIMEOUT)
        if result is not None:
            return normalize_result(result)

    if re.search(r"秩|rank", problem, re.IGNORECASE):
        def _compute_rank():
            return mat.rank()
        result = run_with_timeout(_compute_rank, timeout=SYMPY_TIMEOUT)
        if result is not None:
            return str(result)

    if re.search(r"迹|trace", problem, re.IGNORECASE):
        def _compute_trace():
            return mat.trace()
        result = run_with_timeout(_compute_trace, timeout=SYMPY_TIMEOUT)
        if result is not None:
            return normalize_result(result)

    if re.search(r"特征值|eigenvalue", problem, re.IGNORECASE):
        def _compute_eigenvals():
            return mat.eigenvals()
        result = run_with_timeout(_compute_eigenvals, timeout=SYMPY_TIMEOUT)
        if result is not None:
            return normalize_result(result)

    return None
```

**【验证问题 Q4】**：线性代数操作（行列式/秩/迹/特征值）使用独立的 `if` 分支而非 `elif`。若一道题的文本同时含有"行列式"和"特征值"，会依次尝试两个操作，先成功的先返回。这是否会造成误判？

**【验证问题 Q5】**：`sorted(entries)` 对 SymPy 表达式列表排序，当特征值包含复数（如 `1+I`）时，SymPy 对象的 `<` 比较会抛出 `TypeError`。是否需要加异常处理？

---

### 2.5 `agent_core/sympy_tools.py` — 答案等价性检查（第916-972行）

```python
def sympy_equivalent(pred: str, gold: str) -> Optional[bool]:
    """Check if two math expression strings are equivalent using SymPy.

    Returns True if equivalent, False if not, None if undetermined.
    """
    if not pred or not gold:
        return None

    pred_clean = pred.strip().strip("$").strip()
    gold_clean = gold.strip().strip("$").strip()

    if not pred_clean or not gold_clean:
        return None

    def _try_parse(text: str) -> Optional[sympy.Expr]:
        try:
            return sympy.sympify(text)
        except Exception:
            pass
        normalized = _normalize_expression_for_sympify(text)
        try:
            return sympy.sympify(normalized)
        except Exception:
            pass
        return parse_latex_safe(text)

    pred_expr = _try_parse(pred_clean)
    gold_expr = _try_parse(gold_clean)

    if pred_expr is None or gold_expr is None:
        return None

    def _check():
        diff = sympy.simplify(pred_expr - gold_expr)
        return diff == 0

    result = run_with_timeout(_check, timeout=ANSWER_CHECK_TIMEOUT)
    if result is None:
        return None  # Timeout, cannot determine
    return result
```

**【验证问题 Q6】**：`sympy.sympify("2")` 成功，`sympy.sympify("2/3")` 也成功。但 `sympy.sympify("1/2+sqrt(3)/2")` 等更复杂的答案呢？`_try_parse` 有三层 fallback，是否足够覆盖常见数学答案格式？

**【验证问题 Q7】**：`sympy.simplify(pred_expr - gold_expr) == 0` 对于形如 `e^(iπ) + 1` 这种欧拉公式的情况，SymPy 能否正确判断为0？对于三角恒等式（如 `sin²x + cos²x - 1`）的等价性判断是否可靠？

---

### 2.6 `user_agent.py` — `_try_rule_solve` 改造（第975-1065行）

```python
@classmethod
def _try_rule_solve(cls, problem: str, route: RouteDecision) -> Dict:
    """Try rule-based solvers with SymPy first, then regex fallback.

    Returns a dict with keys: rule, answer, engine ("sympy"/"regex"/"integer").
    """
    # SymPy rules: (sympy_solver, regex_fallback_solver)
    sympy_rules = {
        "elementary_calculus":       (cls._elementary_calculus_sympy,        cls._elementary_calculus),
        "linear_algebra_symbolic":   (cls._linear_algebra_symbolic_sympy,    cls._linear_algebra_symbolic),
        "simple_residue":            (cls._simple_residue_sympy,             cls._simple_residue),
        "number_theory_arithmetic":  (cls._number_theory_arithmetic_sympy,   cls._number_theory_arithmetic),
        "inverse_integral_derivative": (cls._inverse_integral_derivative_sympy, cls._inverse_integral_derivative),
        "combinatorics_counting":    (cls._combinatorics_counting_sympy,     cls._combinatorics_counting),
    }
    # Pure integer rules: only regex version
    integer_rules = {
        "finite_field_generator_count": cls._finite_field_generator_count,
        "cyclic_group_generator_count": cls._cyclic_group_generator_count,
        "zn_unit_count":                cls._zn_unit_count,
    }
    fallback_order = [
        "simple_residue", "elementary_calculus", "linear_algebra_symbolic",
        "number_theory_arithmetic", "combinatorics_counting",
        "inverse_integral_derivative",
        "finite_field_generator_count", "cyclic_group_generator_count", "zn_unit_count",
    ]
    ordered_rule_names = list(dict.fromkeys(route.rule_priority + fallback_order))

    for rule_name in ordered_rule_names:
        if rule_name in sympy_rules:
            sympy_solver, regex_solver = sympy_rules[rule_name]
            # Layer 1: Try SymPy
            answer = sympy_solver(problem)
            if answer is not None:
                return {"rule": rule_name, "answer": str(answer), "engine": "sympy"}
            # Layer 2: Fallback to regex
            answer = regex_solver(problem)
            if answer is not None:
                return {"rule": rule_name, "answer": str(answer), "engine": "regex"}
        elif rule_name in integer_rules:
            solver = integer_rules[rule_name]
            answer = solver(problem)
            if answer is not None:
                return {"rule": rule_name, "answer": str(answer), "engine": "integer"}
    return {}


@classmethod
def _elementary_calculus_sympy(cls, problem: str) -> str | None:
    """SymPy version of elementary calculus solver."""
    return sympy_tools.elementary_calculus(problem)

@classmethod
def _linear_algebra_symbolic_sympy(cls, problem: str) -> str | None:
    """SymPy version of linear algebra solver."""
    return sympy_tools.linear_algebra_symbolic(problem)

@classmethod
def _simple_residue_sympy(cls, problem: str) -> str | None:
    """SymPy version of residue solver."""
    return sympy_tools.simple_residue(problem)

@classmethod
def _number_theory_arithmetic_sympy(cls, problem: str) -> str | None:
    """SymPy version of number theory solver."""
    return sympy_tools.number_theory_arithmetic(problem)

@classmethod
def _inverse_integral_derivative_sympy(cls, problem: str) -> str | None:
    """SymPy version of inverse integral derivative solver."""
    return sympy_tools.inverse_integral_derivative(problem)

@classmethod
def _combinatorics_counting_sympy(cls, problem: str) -> str | None:
    """SymPy version of combinatorics counting solver."""
    return sympy_tools.combinatorics_counting(problem)
```

**【验证问题 Q8】**：`list(dict.fromkeys(route.rule_priority + fallback_order))` 用于去重并保留 `route.rule_priority` 中的优先级顺序。这是否是一种可靠的 Python 3.7+ 字典去重方式？

---

### 2.7 `agent_core/answer_check.py` — SymPy 等价检查集成

```python
# 调用位置：文本 casefold 比对失败后（answers_match() 函数末尾）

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
```

**【验证问题 Q9】**：当 `sympy_equivalent` 返回 `False` 时，直接返回 `gold_match=False`，不再进入原来的最终 fallback（`AnswerCheckResult(False, ..., "text", "text_mismatch")`）。这意味着对于 SymPy 能解析但认为不等价的答案，`failure_type` 是 `"sympy_text_mismatch"` 而不是 `"text_mismatch"`。这是否会影响下游的错题分析逻辑（如 `tools/evaluation/build_ledger.py` 中基于 `failure_type` 的分类）？

---

## 三、关键设计决策核对表

| 设计决策 | 实现方式 | 请确认是否正确 |
|---------|---------|-------------|
| 3条纯整数规则不走 SymPy | `integer_rules` dict 独立分支，`elif` 分开 | ✅/❌ |
| SymPy 失败后 fallback 到正则 | `sympy_solver` 返回 None → 立即调用 `regex_solver` | ✅/❌ |
| 原6条正则规则方法保留 | `_elementary_calculus` 等方法未被删除，作为 fallback | ✅/❌ |
| `_try_rule_solve` 返回向下兼容 | 下游只读 `rule_result["answer"]` 和 `rule_result["rule"]`，新增 `engine` 字段不影响 | ✅/❌ |
| SymPy 等价检查在 agent_core/answer_check.py 的位置 | 文本比对失败后，最终 fallback 前 | ✅/❌ |
| 超时保护 | 所有 SymPy 计算用 `run_with_timeout(5s)`，answer_check 用 `run_with_timeout(3s)` | ✅/❌ |

---

## 四、已知遗留问题（供参考）

1. **类型注解不一致**：`agent_core/sympy_tools.py` 约第458行，`_extract_nt_params` 的返回类型注解写的是 `Optional[tuple[str, list[int]]]`，但 CRT 分支实际返回 `("crt", congruences)` 其中 `congruences` 是 `List[Tuple[int, int]]`，不是 `List[int]`。不影响运行，但类型注解有误。

2. **`combinatorics_counting` 中的硬编码**：概率/期望题（"公平硬币两次都正面"、"公平六面骰子期望"）返回的是硬编码常量 `[1, 4]` 和 `[7, 2]`，只能命中完全匹配该正则的题目。

3. **`sympy` 模块需要安装**：执行环境需 `pip install sympy>=1.12 antlr4-python3-runtime>=4.11`。

---

## 五、验证环境说明

- Python 版本：3.10+
- 操作系统：macOS (Unix)
- 关键依赖：`sympy>=1.12`（尚未在当前环境安装，需要安装后做运行时验证）
- 已完成：Python AST 语法检查通过（3/3 文件），所有 import 和函数名引用一致性验证通过

---

## 六、期望验证模型提供的反馈

1. 针对 Q1-Q9 的具体回答（正确/有问题/建议）
2. 上述代码中是否存在其他潜在 bug（Q1-Q9 之外的问题）
3. 核心设计决策核对表（✅/❌）
4. 如果发现 bug，请给出具体的修复代码片段
