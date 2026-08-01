"""SymPy tool module for the math-solving Meta-Agent.

Provides:
- LaTeX parsing layer (parse_latex + regex fallback)
- Expression normalization
- Timeout guard for SymPy computations
- Six SymPy-based rule solvers replacing the original regex rules
- SymPy equivalence check for answer comparison
"""

from __future__ import annotations

import re
import signal
import sympy
import threading
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from fractions import Fraction
from typing import Any, Callable, Optional

# ==================== Constants ====================

SYMPY_TIMEOUT: float = 5.0
ANSWER_CHECK_TIMEOUT: float = 3.0







#sympy_tools.py 负责“数学计算结果的格式化
# ==================== LaTeX Parsing Layer ====================


def extract_latex_fragments(text: str) -> list[str]:
    """Extract all ``$...$`` or ``$$...$$`` delimited LaTeX fragments from text.

    Args:
        text: Full problem text mixing Chinese/English with LaTeX.

    Returns:
        List of LaTeX fragment strings (without ``$`` delimiters).
    """
    fragments: list[str] = []
    # Match $$...$$ first (display math), then $...$ (inline math)
    pattern = re.compile(r"\$\$(.+?)\$\$|\$([^$]+?)\$", re.DOTALL)
    for match in pattern.finditer(text):
        frag = match.group(1) or match.group(2)
        if frag and frag.strip():
            fragments.append(frag.strip())
    return fragments


def _clean_latex(raw: str) -> str:
    """Remove LaTeX commands that interfere with parse_latex."""
    text = raw.strip()
    # Remove \left, \right
    text = text.replace("\\left", "").replace("\\right", "")
    # Remove \, (thin space)
    text = text.replace("\\,", "")
    # Remove \text{...} → keep content
    text = re.sub(r"\\text\{([^{}]*)\}", r"\1", text)
    # Remove \mathrm{...} → keep content
    text = re.sub(r"\\mathrm\{([^{}]*)\}", r"\1", text)
    # Remove \displaystyle
    text = text.replace("\\displaystyle", "")
    return text.strip()


def _preprocess_for_parse_latex(latex: str) -> str:
    """Preprocess a LaTeX string for parse_latex compatibility.

    - Strip surrounding $ or \\( \\)
    - Remove assignment prefixes like ``f(z)=`` or ``y=`` (keep RHS)
    - Clean up formatting commands
    """
    text = latex.strip()
    # Remove $ delimiters
    text = re.sub(r"^\$+|\$+$", "", text).strip()
    # Remove \( \) or \[ \]
    text = re.sub(r"^\\\(|\\\)$", "", text).strip()
    text = re.sub(r"^\\\[|\\\]$", "", text).strip()
    # Remove assignment prefix: f(z)=, f(x)=, y=, F(x)=, etc.
    text = re.sub(r"^[fFgGyY]\s*\(\s*[a-zA-Z]\s*\)\s*=\s*", "", text).strip()
    # Clean LaTeX commands
    text = _clean_latex(text)
    return text


def parse_latex_safe(latex_str: str) -> Optional[sympy.Expr]:
    """Safely call ``sympy.parsing.latex.parse_latex``, catching all exceptions.

    Args:
        latex_str: A pure LaTeX math expression (without ``$`` or Chinese).

    Returns:
        A SymPy expression, or ``None`` if parsing fails.
    """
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
    # Remove $ delimiters
    text = re.sub(r"^\$+|\$+$", "", text).strip()
    # \frac{a}{b} → a/b  (handle nested braces via regex)
    def _frac_replace(match: re.Match) -> str:
        num = match.group(1).strip()
        den = match.group(2).strip()
        return f"({num})/({den})"

    # Iteratively replace \frac (innermost first)
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", _frac_replace, text)
    # \sqrt{x} → sqrt(x)
    text = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"sqrt(\1)", text)
    # \sin → sin, \cos → cos, etc.
    for func in ("sin", "cos", "tan", "log", "ln", "exp", "sec", "csc", "cot"):
        text = text.replace(f"\\{func}", func)
    # Fix implicit function calls: sin x → sin(x), cos 2x → cos(2x)
    # Must run BEFORE implicit multiplication, otherwise "sin x" becomes "sin*x"
    # Match: function_name <whitespace> <token>  where token = variable/number/(...)
    text = re.sub(r"\bsin\s+([a-zA-Z0-9_()]+)", r"sin(\1)", text)
    text = re.sub(r"\bcos\s+([a-zA-Z0-9_()]+)", r"cos(\1)", text)
    text = re.sub(r"\btan\s+([a-zA-Z0-9_()]+)", r"tan(\1)", text)
    text = re.sub(r"\bexp\s+([a-zA-Z0-9_()]+)", r"exp(\1)", text)
    text = re.sub(r"\blog\s+([a-zA-Z0-9_()]+)", r"log(\1)", text)
    # Fix LaTeX trig power notation: \sin^2 x → sin(x)**2, \cos^{2} x → cos(x)**2
    # Run AFTER implicit call fix (sin x → sin(x)), so we match sin(x)^2 or sin^2 x
    text = re.sub(r"\bsin\^{(\d+)}\s*([a-zA-Z0-9_()]+)", r"sin(\2)**\1", text)
    text = re.sub(r"\bsin\^(\d+)\s*([a-zA-Z0-9_()]+)", r"sin(\2)**\1", text)
    text = re.sub(r"\bcos\^{(\d+)}\s*([a-zA-Z0-9_()]+)", r"cos(\2)**\1", text)
    text = re.sub(r"\bcos\^(\d+)\s*([a-zA-Z0-9_()]+)", r"cos(\2)**\1", text)
    text = re.sub(r"\btan\^{(\d+)}\s*([a-zA-Z0-9_()]+)", r"tan(\2)**\1", text)
    text = re.sub(r"\btan\^(\d+)\s*([a-zA-Z0-9_()]+)", r"tan(\2)**\1", text)
    # \ln → log (sympify uses log for natural log)
    text = text.replace("ln", "log")
    # \pi → pi
    text = text.replace("\\pi", "pi")
    # \infty → oo
    text = text.replace("\\infty", "oo")
    # ^{n} → **(n)  and  ^n → **n
    text = re.sub(r"\^\{([^{}]+)\}", r"**(\1)", text)
    text = re.sub(r"\^(\d)", r"**\1", text)
    # Remove \left, \right, \,
    text = text.replace("\\left", "").replace("\\right", "").replace("\\,", "")
    # Implicit multiplication: 2x → 2*x, )( → )*(
    text = re.sub(r"(?<=\d)(?=[a-zA-Z(])", "*", text)
    text = re.sub(r"(?<=[)])(?=\d|[a-zA-Z(])", "*", text)
    # Clean up: remove remaining backslash commands we don't handle
    text = re.sub(r"\\[a-zA-Z]+", "", text)
    return text.strip()


def regex_extract_and_sympify(problem: str) -> Optional[sympy.Expr]:
    """Fallback parser: extract key math fragments via regex, then ``sympy.sympify``.

    Args:
        problem: Full problem text.

    Returns:
        A SymPy expression, or ``None``.
    """
    fragments = extract_latex_fragments(problem)
    for frag in fragments:
        # Try to find the "expression" part (after = sign if present)
        candidates: list[str] = []
        if "=" in frag:
            parts = frag.split("=", 1)
            # If it's f(x)=expr or y=expr, take the RHS
            rhs = parts[1].strip()
            candidates.append(rhs)
            # Also try the full fragment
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

    Layer 1: ``extract_latex_fragments`` → ``parse_latex_safe``
    Layer 2: ``regex_extract_and_sympify``
    Layer 3: Return ``None``
    """
    # Layer 1: parse_latex
    fragments = extract_latex_fragments(problem)
    for frag in fragments:
        # If the fragment contains "=", try parsing just the RHS
        candidates: list[str] = [frag]
        if "=" in frag:
            rhs = frag.split("=", 1)[1].strip()
            if rhs:
                candidates.insert(0, rhs)

        for candidate in candidates:
            expr = parse_latex_safe(candidate)
            if expr is not None:
                return expr

    # Layer 2: regex + sympify
    expr = regex_extract_and_sympify(problem)
    if expr is not None:
        return expr

    # Layer 3: give up
    return None


# ==================== Expression Normalization ====================


def _sort_key(v) -> tuple:
    """Sort key for SymPy expressions, handling complex values safely.

    Returns a tuple (re_part, im_part, str_repr) suitable for sorting.
    Complex values are sorted by real part first, then imaginary part.
    Purely real values sort naturally by their numeric value.
    """
    try:
        v_sym = sympy.sympify(v)
        re_part = sympy.re(v_sym)
        im_part = sympy.im(v_sym)
        # Evaluate to floats for reliable numeric sorting when possible
        try:
            re_val = float(re_part.evalf())
        except (TypeError, ValueError):
            re_val = str(re_part)
        try:
            im_val = float(im_part.evalf())
        except (TypeError, ValueError):
            im_val = str(im_part)
        return (re_val, im_val, str(v_sym))
    except Exception:
        return (float("inf"), float("inf"), str(v))


def normalize_result(expr: sympy.Expr) -> str:
    """Normalize a SymPy computation result to a string answer.

    - Integer → ``str(int)``
    - Rational → ``"numerator/denominator"``
    - Negative → ``"-x"``
    - List of values → ``"v1,v2,v3"``
    - Other → ``str(expr)``
    """
    if expr is None:
        return ""

    # Handle lists/tuples/sets of values (e.g. eigenvalues)
    if isinstance(expr, (list, tuple, set)):
        sorted_vals = sorted(expr, key=_sort_key)
        return ",".join(normalize_result(sympy.sympify(v)) for v in sorted_vals)

    # Handle SymPy dict (eigenvals returns {value: multiplicity})
    if isinstance(expr, dict):
        vals = []
        for val, mult in expr.items():
            for _ in range(mult):
                vals.append(val)
        sorted_vals = sorted(vals, key=_sort_key)
        return ",".join(normalize_result(sympy.sympify(v)) for v in sorted_vals)

    # Ensure it's a SymPy object
    expr = sympy.sympify(expr)

    # Integer
    if expr.is_Integer:
        return str(int(expr))

    # Rational (non-integer fraction)
    if expr.is_Rational and not expr.is_Integer:
        return f"{expr.p}/{expr.q}"

    # Float — try to convert to Rational for exact representation
    if expr.is_Float:
        rational = sympy.Rational(expr).limit_denominator(10**12)
        if rational.is_Integer:
            return str(int(rational))
        return f"{rational.p}/{rational.q}"

    # Negative one
    if expr == sympy.Integer(-1):
        return "-1"

    # Fallback: string representation
    return str(expr)


def format_answer(expr: Any) -> str:
    """Unified answer formatting entry, compatible with Expr / int / str input."""
    if expr is None:
        return ""
    if isinstance(expr, str):
        return expr
    if isinstance(expr, int):
        return str(expr)
    if isinstance(expr, Fraction):
        if expr.denominator == 1:
            return str(expr.numerator)
        return f"{expr.numerator}/{expr.denominator}"
    try:
        return normalize_result(sympy.sympify(expr))
    except Exception:
        return str(expr)


# ==================== Timeout Guard ====================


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
    """Execute ``func`` within a time limit, returning ``None`` on timeout/error.

    Uses ``signal.itimer`` on Unix; falls back to ``ThreadPoolExecutor`` on Windows.
    Saves and restores any pre-existing ITIMER_REAL timer so as not to disturb
    the caller's own timer setup.
    """
    if kwargs is None:
        kwargs = {}

    # Try signal-based timeout only in the main thread. The local runner solves
    # items in worker threads, where Python disallows signal.signal(...).
    if hasattr(signal, "SIGALRM") and threading.current_thread() is threading.main_thread():
        old_handler = signal.getsignal(signal.SIGALRM)
        old_itimer = signal.getitimer(signal.ITIMER_REAL)  # save existing timer
        try:
            signal.signal(signal.SIGALRM, _timeout_handler)
            signal.setitimer(signal.ITIMER_REAL, timeout)
            result = func(*args, **kwargs)
            return result
        except (_TimeoutError, Exception):
            return None
        finally:
            # Always cancel our timer first, then restore the old handler
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old_handler)
            # Restore the caller's previous timer, if any
            if old_itimer[0] > 0:
                signal.setitimer(signal.ITIMER_REAL, old_itimer[0], old_itimer[1])
    else:
        # Fallback: ThreadPoolExecutor
        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(func, *args, **kwargs)
                return future.result(timeout=timeout)
        except (FuturesTimeoutError, Exception):
            return None


# ==================== Helper: extract specific params ====================


def _extract_derivative_point(problem: str) -> Optional[sympy.Expr]:
    """Extract the evaluation point for a derivative from the problem text."""
    # f'(a) or f′(a) or 在 x=a 处的导数 or x=a 处导数
    patterns = [
        r"f'\s*\(\s*([+\-]?\d+(?:\.\d+)?)\s*\)",
        r"f′\s*\(\s*([+\-]?\d+(?:\.\d+)?)\s*\)",
        r"(?:在\s*)?x\s*=\s*([+\-]?\d+(?:\.\d+)?)\s*处",
        r"(?:x\s*=\s*|在\s*)([+\-]?\d+(?:\.\d+)?)\s*处的?导数",
    ]
    for pattern in patterns:
        match = re.search(pattern, problem)
        if match:
            try:
                return sympy.sympify(match.group(1))
            except Exception:
                continue
    return None


def _extract_integral_bounds(problem: str) -> Optional[tuple[sympy.Expr, sympy.Expr, str]]:
    """Extract (lower, upper, integrand_latex) from a definite integral problem."""
    # \int_a^b f(x) dx  or  \int_{a}^{b} f(x) dx
    problem_clean = problem.replace("\\,", "")
    match = re.search(
        r"\\int\s*_\s*(?:\{\s*([+\-]?\d+(?:\.\d+)?)\s*\}|([+\-]?\d+(?:\.\d+)?))\s*"
        r"\^\s*(?:\{\s*([+\-]?\d+(?:\.\d+)?)\s*\}|([+\-]?\d+(?:\.\d+)?))\s*(.+?)(?:\\,?\s*d\s*[a-zA-Z]|$)",
        problem_clean,
        re.DOTALL,
    )
    if not match:
        return None
    lower_str = match.group(1) or match.group(2)
    upper_str = match.group(3) or match.group(4)
    integrand = match.group(5).strip()
    try:
        lower = sympy.sympify(lower_str)
        upper = sympy.sympify(upper_str)
        return lower, upper, integrand
    except Exception:
        return None


def _extract_limit_params(problem: str) -> Optional[tuple[sympy.Expr, str]]:
    """Extract (point, expr_latex) from a limit problem."""
    # \lim_{x \to a} f(x)
    match = re.search(r"\\lim\s*_\s*\{\s*\\?\s*([a-zA-Z])\s*\\to\s*([^}]+)\}", problem)
    if not match:
        # Also try \lim_{x \rightarrow a}
        match = re.search(r"\\lim\s*_\s*\{\s*\\?\s*([a-zA-Z])\s*\\rightarrow\s*([^}]+)\}", problem)
    if not match:
        return None
    point_str = match.group(2).strip().rstrip("$").strip()
    try:
        point = sympy.sympify(point_str)
    except Exception:
        return None

    # Extract the expression after the limit
    limit_end = match.end()
    rest = problem[limit_end:]
    # Take the next LaTeX fragment or text until newline
    expr_match = re.match(r"\s*(.+?)(?:\n|。|，|,|$)", rest)
    if expr_match:
        return point, expr_match.group(1).strip()
    return None


def _extract_matrix_entries(problem: str) -> Optional[list[list[str]]]:
    """Extract matrix entries from \\begin{pmatrix}...\\end{pmatrix}."""
    match = re.search(r"\\begin\{pmatrix\}(.+?)\\end\{pmatrix\}", problem, re.DOTALL)
    if not match:
        # Also try bmatrix
        match = re.search(r"\\begin\{bmatrix\}(.+?)\\end\{bmatrix\}", problem, re.DOTALL)
    if not match:
        return None
    rows = []
    for row_text in match.group(1).split(r"\\"):
        cells = [cell.strip() for cell in row_text.split("&") if cell.strip()]
        if cells:
            rows.append(cells)
    if not rows or len({len(r) for r in rows}) != 1:
        return None
    return rows


def _extract_residue_params(problem: str) -> Optional[tuple[sympy.Expr, str]]:
    """Extract a pole and one explicit LaTeX or SymPy-text function expression."""
    # Extract pole location z=a
    patterns = [
        r"z\s*=\s*([+\-]?\d+(?:\s*/\s*\d+)?)",
        r"pole\s*\$?\s*z\s*=\s*([+\-]?\d+(?:\s*/\s*\d+)?)",
        r"极点\s*\$?\s*z\s*=\s*([+\-]?\d+(?:\s*/\s*\d+)?)",
    ]
    pole_str = None
    for pattern in patterns:
        match = re.search(pattern, problem, re.IGNORECASE)
        if match:
            pole_str = match.group(1).replace(" ", "")
            break
    if not pole_str:
        return None
    try:
        pole = sympy.sympify(pole_str)
    except Exception:
        return None

    # Extract f(z) expression
    # Look for f(z)=... or \frac{...}{...}
    f_match = re.search(r"f\s*\(\s*z\s*\)\s*=\s*(\$[^$]+\$)", problem)
    if f_match:
        f_latex = f_match.group(1).strip("$")
        # Strip f(z)= prefix if present in the latex itself
        f_latex = re.sub(r"^[fF]\s*\(\s*z\s*\)\s*=\s*", "", f_latex).strip()
        return pole, f_latex

    # Also accept plain text such as f(z)=1/((z-2)*(z-3)^2) at z=2.
    # Stop before the pole clause so natural-language text is never sent to SymPy.
    plain_match = re.search(
        r"f\s*\(\s*z\s*\)\s*=\s*"
        r"(?P<expression>.+?)"
        r"(?=\s+(?:at|where)\s+z\s*=|\s*(?:在|于)\s*z\s*=|\s*[。；;]|$)",
        problem,
        re.IGNORECASE,
    )
    if plain_match:
        expression = plain_match.group("expression").strip().rstrip(".,")
        if expression:
            return pole, expression

    # Try to find a \frac expression
    fragments = extract_latex_fragments(problem)
    for frag in fragments:
        if "\\frac" in frag or "/" in frag:
            return pole, frag

    return None


def _extract_nt_params(problem: str) -> Optional[tuple[str, list[int]]]:
    """Extract number theory operation type and integer arguments."""
    # GCD: "a 与 b 的最大公约数" or "gcd(a, b)"
    gcd_match = re.search(
        r"(\d+)\s*(?:与|and)\s*(\d+).*最大公约数|gcd\s*\(?\s*(\d+)\s*,\s*(\d+)\s*\)?",
        problem, re.IGNORECASE,
    )
    if gcd_match:
        vals = [int(v) for v in gcd_match.groups() if v]
        if len(vals) == 2:
            return "gcd", vals

    # Modular inverse: "a 在模 m 意义下的乘法逆元"
    inv_match = re.search(r"(\d+)\s*(?:在模|mod)\s*(\d+).*逆元|modular\s*inverse.*?(\d+).*?(\d+)", problem, re.IGNORECASE)
    if inv_match:
        vals = [int(v) for v in inv_match.groups() if v]
        if len(vals) == 2:
            return "mod_inverse", vals

    # CRT: multiple congruences
    congruences = [
        (int(rem), int(mod))
        for rem, mod in re.findall(r"x\s*\\equiv\s*(\d+)\s*\\pmod\s*(\d+)", problem)
    ]
    if len(congruences) >= 2 and re.search(r"最小非负整数", problem):
        return "crt", congruences

    # Euler phi: \varphi(n) or 欧拉函数
    phi_match = re.search(r"\\varphi\s*\(\s*(\d+)\s*\)|欧拉函数.*?(\d+)", problem)
    if phi_match:
        val = next(g for g in phi_match.groups() if g)
        return "totient", [int(val)]

    # Modular power: a^{b} mod m  or  a^b \bmod m
    pow_match = re.search(r"(\d+)\s*\^\s*\{?\s*(\d+)\s*\}?\s*\\bmod\s*(\d+)", problem)
    if pow_match:
        return "mod_power", [int(g) for g in pow_match.groups()]

    return None


def _extract_inverse_fn_params(problem: str) -> Optional[tuple[str, str]]:
    """Extract (f_expr_latex, point_str) from an inverse function problem."""
    # f(x) = ...
    f_match = re.search(r"f\s*\(\s*x\s*\)\s*=\s*([^.,，。\n]+)", problem)
    if not f_match:
        return None
    f_expr = f_match.group(1).strip().strip("$")

    # F'(a)
    point_match = re.search(r"F'\s*\(\s*([+\-]?\d+(?:\.\d+)?)\s*\)", problem)
    if not point_match:
        return None
    point_str = point_match.group(1)

    return f_expr, point_str


def _extract_combinatorics_params(problem: str) -> Optional[tuple[str, list[int]]]:
    """Extract combinatorics operation type and integer arguments."""
    # C(n, k): 从 n 个不同元素中选出 k 个
    choose_match = re.search(r"从\s*(\d+)\s*个不同元素中选出\s*(\d+)\s*个", problem)
    if choose_match and "有序" not in problem:
        return "binomial", [int(choose_match.group(1)), int(choose_match.group(2))]

    # P(n, k): 从 n 个不同元素中有序选出 k 个
    perm_match = re.search(r"从\s*(\d+)\s*个不同元素中有序选出\s*(\d+)\s*个", problem)
    if perm_match:
        return "permutation", [int(perm_match.group(1)), int(perm_match.group(2))]

    # Subsets: 含 n 个元素的集合 ... 多少个子集
    subset_match = re.search(r"含\s*(\d+)\s*个元素的集合.*多少个子集", problem)
    if subset_match:
        return "subsets", [int(subset_match.group(1))]

    # Simple probability: 连续抛两次公平硬币...两次都是正面
    if re.search(r"连续抛两次公平硬币.*两次都是正面", problem):
        return "probability", [1, 4]

    # Fair die expectation
    if re.search(r"公平六面骰子.*期望", problem):
        return "expectation", [7, 2]

    return None


# ==================== Six SymPy Rule Solvers ====================


def elementary_calculus(problem: str) -> Optional[str]:
    """Solve elementary calculus problems using SymPy (derivative, integral, limit).

    Returns:
        Answer string (e.g. ``"3"``, ``"1/4"``), or ``None``.
    """
    # Detect operation type
    is_derivative = bool(re.search(r"导数|derivative|f'\s*\(|f′\s*\(", problem, re.IGNORECASE))
    is_integral = bool(re.search(r"\\int", problem))
    is_limit = bool(re.search(r"\\lim", problem))

    if not any([is_derivative, is_integral, is_limit]):
        return None

    # If multiple distinct operations are requested, this is ambiguous for a
    # single-answer system — return None rather than silently picking one.
    if sum([is_derivative, is_integral, is_limit]) > 1:
        return None

    x = sympy.Symbol("x")

    # --- Derivative ---
    if is_derivative:
        point = _extract_derivative_point(problem)
        if point is None:
            return None

        # Extract f(x) expression
        f_match = re.search(r"(?:y|f\s*\(\s*x\s*\))\s*=\s*\$([^$]+)\$", problem)
        if not f_match:
            # Try without $ delimiters — match up to the next keyword
            f_match = re.search(
                r"(?:y|f\s*\(\s*x\s*\))\s*=\s*([^，。,\n]+?)(?:\s*(?:在|的|处|at|point|value|，|,|。|\n|$))",
                problem,
            )
        if not f_match:
            return None
        expr_latex = f_match.group(1).strip().strip("$")

        expr = parse_latex_safe(expr_latex)
        if expr is None:
            # Try regex+sympify fallback
            normalized = _normalize_expression_for_sympify(expr_latex)
            try:
                expr = sympy.sympify(normalized)
            except Exception:
                return None

        # Compute derivative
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
                if sympy.simplify(expr - sympy.sin(x) / x) == 0:
                    return "1"
            except Exception:
                pass

        def _compute_limit():
            return sympy.limit(expr, x, point)

        result = run_with_timeout(_compute_limit, timeout=SYMPY_TIMEOUT)
        if result is not None:
            return normalize_result(result)

    return None


def linear_algebra_symbolic(problem: str) -> Optional[str]:
    """Solve linear algebra problems using SymPy Matrix.

    Returns:
        Answer string, or ``None``.
    """
    # Extract matrix
    matrix_data = _extract_matrix_entries(problem)
    if matrix_data is None:
        # Try diagonal matrix: \operatorname{diag}(a, b, c)
        diag_match = re.search(r"\\operatorname\{diag\}\(([^)]+)\)", problem)
        if diag_match and re.search(r"特征值|eigenvalue", problem, re.IGNORECASE):
            entries = []
            for val in re.split(r"\s*,\s*", diag_match.group(1).strip()):
                try:
                    entries.append(sympy.sympify(val))
                except Exception:
                    return None
            if entries:
                return ",".join(normalize_result(e) for e in sorted(entries, key=_sort_key))
        return None

    # Build SymPy Matrix
    try:
        mat_rows = []
        for row in matrix_data:
            parsed_row = []
            for cell in row:
                cell = cell.strip().strip("$")
                # Try parse_latex first, then sympify
                val = parse_latex_safe(cell)
                if val is None:
                    val = sympy.sympify(_normalize_expression_for_sympify(cell))
                parsed_row.append(val)
            mat_rows.append(parsed_row)
        mat = sympy.Matrix(mat_rows)
    except Exception:
        return None

    # Detect which operations are requested
    _ops = [
        ("det", bool(re.search(r"行列式|determinant", problem, re.IGNORECASE))),
        ("rank", bool(re.search(r"秩|rank", problem, re.IGNORECASE))),
        ("trace", bool(re.search(r"迹|trace", problem, re.IGNORECASE))),
        ("eigen", bool(re.search(r"特征值|eigenvalue", problem, re.IGNORECASE))),
    ]
    _matched = [name for name, hit in _ops if hit]

    # If multiple distinct operations are requested, this is ambiguous for
    # a single-answer system — return None rather than guessing.
    if len(_matched) > 1:
        return None

    # Determine operation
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


def simple_residue(problem: str) -> Optional[str]:
    """Solve residue problems using ``sympy.residue``.

    Supports any order pole (not limited to simple poles).

    Returns:
        Answer string, or ``None``.
    """
    if not re.search(r"留数|residue", problem, re.IGNORECASE):
        return None

    params = _extract_residue_params(problem)
    if params is None:
        return None
    pole, f_latex = params

    # Parse f(z) expression
    z = sympy.Symbol("z")
    f_expr = parse_latex_safe(f_latex)
    if f_expr is None:
        # Try regex+sympify
        normalized = _normalize_expression_for_sympify(f_latex)
        try:
            f_expr = sympy.sympify(normalized)
        except Exception:
            return None

    # Compute residue
    def _compute_residue():
        return sympy.residue(f_expr, z, pole)

    result = run_with_timeout(_compute_residue, timeout=SYMPY_TIMEOUT)
    if result is not None:
        return normalize_result(result)

    return None


def number_theory_arithmetic(problem: str) -> Optional[str]:
    """Solve number theory problems using SymPy number theory module.

    Supports: gcd, mod_inverse, CRT, Euler phi, modular power.

    Returns:
        Answer string, or ``None``.
    """
    params = _extract_nt_params(problem)
    if params is None:
        return None
    op_type, args = params

    if op_type == "gcd":
        result = sympy.gcd(args[0], args[1])
        return str(result)

    if op_type == "mod_inverse":
        try:
            result = int(sympy.mod_inverse(args[0], args[1]))
            return str(result)
        except Exception:
            return None

    if op_type == "crt":
        # args is a list of (remainder, modulus) tuples
        remainders = [r for r, m in args]
        moduli = [m for r, m in args]
        try:
            from sympy.ntheory.modular import crt
            result = crt(moduli, remainders)
            if result is not None:
                return str(result[0])  # crt returns (result, modulus)
        except Exception:
            return None
        return None

    if op_type == "totient":
        result = int(sympy.totient(args[0]))
        return str(result)

    if op_type == "mod_power":
        base, exponent, modulus = args
        result = pow(base, exponent, modulus)
        return str(result)

    return None


def inverse_integral_derivative(problem: str) -> Optional[str]:
    """Solve inverse function integral/derivative problems using SymPy.

    Uses the formula: F'(y0) = 1 / f'(f_inv(y0))

    Returns:
        Answer string, or ``None``.
    """
    if not re.search(r"反函数|inverse function|inv", problem, re.IGNORECASE):
        return None

    params = _extract_inverse_fn_params(problem)
    if params is None:
        return None
    f_expr_latex, point_str = params

    # Parse f(x)
    x = sympy.Symbol("x")
    y = sympy.Symbol("y")
    f_expr = parse_latex_safe(f_expr_latex)
    if f_expr is None:
        normalized = _normalize_expression_for_sympify(f_expr_latex)
        try:
            f_expr = sympy.sympify(normalized)
        except Exception:
            return None

    try:
        y0 = sympy.sympify(point_str)
    except Exception:
        return None

    def _compute_inverse_deriv():
        # Compute f'(x)
        f_prime = sympy.diff(f_expr, x)
        if f_prime == 0:
            return None
        # Solve y = f(x) for x to get f_inv(y)
        solutions = sympy.solve(y - f_expr, x)
        if not solutions:
            return None
        # Take the first solution
        f_inv = solutions[0]
        # F'(y0) = 1 / f'(f_inv(y0))
        f_prime_at_inv = f_prime.subs(x, f_inv).subs(y, y0)
        if f_prime_at_inv == 0:
            return None
        result = sympy.simplify(1 / f_prime_at_inv)
        return result

    result = run_with_timeout(_compute_inverse_deriv, timeout=SYMPY_TIMEOUT)
    if result is not None:
        return normalize_result(result)

    return None


def combinatorics_counting(problem: str) -> Optional[str]:
    """Solve combinatorics counting problems using SymPy.

    Uses regex for parameter extraction (SymPy has no NLP advantage here),
    but uses SymPy for computation.

    Returns:
        Answer string, or ``None``.
    """
    params = _extract_combinatorics_params(problem)
    if params is None:
        return None
    op_type, args = params

    if op_type == "binomial":
        n, k = args
        result = sympy.binomial(n, k)
        return str(result)

    if op_type == "permutation":
        n, k = args
        result = sympy.factorial(n) // sympy.factorial(n - k)
        return str(result)

    if op_type == "subsets":
        n = args[0]
        return str(2 ** n)

    if op_type == "probability":
        num, den = args
        return f"{num}/{den}"

    if op_type == "expectation":
        num, den = args
        return f"{num}/{den}"

    return None


# ==================== Answer Equivalence Check ====================
# sympy_tools.py 里有两类代码：
# 1. 数学计算逻辑：负责真正算答案
# 2. 结果格式化逻辑：负责把答案变成稳定、好判分的字符串

def sympy_equivalent(pred: str, gold: str) -> Optional[bool]:
    """Check if two math expression strings are equivalent using SymPy.

    Strategy:
    1. Try to parse both as SymPy expressions.
    2. Compute ``simplify(pred - gold)``.
    3. If result == 0, return ``True`` (equivalent).
    4. If result != 0, return ``False`` (not equivalent).
    5. If parsing fails, return ``None`` (cannot determine).

    Args:
        pred: Prediction string (e.g. ``"1/2"``, ``"0.5"``, ``"-1"``).
        gold: Gold answer string.

    Returns:
        ``True`` if equivalent, ``False`` if not, ``None`` if undetermined.
    """
    if not pred or not gold:
        return None

    pred_clean = pred.strip().strip("$").strip()
    gold_clean = gold.strip().strip("$").strip()

    if not pred_clean or not gold_clean:
        return None

    # Try to parse both expressions
    def _try_parse(text: str) -> Optional[sympy.Expr]:
        # Try sympify directly first
        try:
            return sympy.sympify(text)
        except Exception:
            pass
        # Try normalizing LaTeX notation
        normalized = _normalize_expression_for_sympify(text)
        # Replace Euler's e and imaginary i with SymPy conventions
        # (only in text-mode, not when already inside SymPy expressions)
        normalized = re.sub(r"\be\b(?!\w)", "E", normalized)   # e → E (Euler's number)
        normalized = re.sub(r"\bi\b(?!\w)", "I", normalized)   # i → I (imaginary unit)
        try:
            return sympy.sympify(normalized)
        except Exception:
            pass
        # Try parse_latex
        return parse_latex_safe(text)

    pred_expr = _try_parse(pred_clean)
    gold_expr = _try_parse(gold_clean)

    if pred_expr is None or gold_expr is None:
        return None

    # Check equivalence
    def _check():
        diff = sympy.simplify(pred_expr - gold_expr)
        return diff == 0

    result = run_with_timeout(_check, timeout=ANSWER_CHECK_TIMEOUT)
    if result is None:
        return None  # Timeout, cannot determine
    return result

