"""SymPy tool module for the math-solving Meta-Agent.

Provides:
- LaTeX parsing layer (parse_latex + regex fallback)
- Expression normalization
- Timeout guard for SymPy computations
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

