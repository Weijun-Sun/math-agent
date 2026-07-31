"""Exact symbolic tools for matrices, vector spaces, and quadratic forms."""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer
from ..basic_common.sympy_backend import linear_algebra_symbolic


TOOL_CONDITIONS = {
    "to_matrix": "data must be a rectangular two-dimensional array whose entries are numbers or SymPy-compatible expression strings.",
    "matrix_add": "a and b must be rectangular matrices with exactly the same dimensions.",
    "matrix_multiply": "a and b must be rectangular matrices, and the column count of a must equal the row count of b.",
    "matrix_transpose": "a must be a rectangular two-dimensional matrix; square shape is not required.",
    "matrix_power": "a must be square, n must be an integer, and a must be invertible when n is negative.",
    "trace": "a must be a square matrix.",
    "determinant": "a must be a square matrix.",
    "inverse_matrix": "a must be square and nonsingular.",
    "matrix_rank": "a must be a rectangular two-dimensional matrix.",
    "rref": "a must be a rectangular two-dimensional matrix.",
    "solve_linear_system_matrix": "a must be rectangular and len(b) must equal the row count of a; the system must be consistent for a successful result.",
    "is_linearly_independent": "vectors must be a nonempty collection of coordinate vectors having equal lengths.",
    "basis_and_dimension": "vectors must be a nonempty collection of coordinate vectors having equal lengths.",
    "nullspace_basis": "a must be a rectangular coefficient matrix whose columns correspond to unknowns.",
    "columnspace_basis": "a must be a rectangular two-dimensional matrix.",
    "rowspace_basis": "a must be a rectangular two-dimensional matrix.",
    "characteristic_polynomial": "a must be square and variable must be a nonempty symbol name string.",
    "eigenvalues": "a must be a square matrix for which exact symbolic eigenvalues can be computed.",
    "eigenvectors": "a must be a square matrix for which exact symbolic eigenspaces can be computed.",
    "diagonalize_matrix": "a must be a square diagonalizable matrix.",
    "jordan_form": "a must be square and admit exact symbolic Jordan-form computation.",
    "solve_homogeneous_system": "a must be a rectangular coefficient matrix whose columns correspond to unknowns.",
    "rank_nullity": "a must be a rectangular matrix; nullity is computed as its column count minus its rank.",
    "quadratic_form_definiteness": "matrix_data must be square and symmetric with provably real entries and decidable eigenvalue signs.",
    "gram_schmidt": "vectors must be nonempty, equal-length, linearly independent real coordinate vectors; normalize must be Boolean.",
    "inner_product": "a and b must be nonempty equal-length vectors with provably real entries.",
    "vector_norm": "a must be a nonempty vector with provably real entries.",
    "projection": "vector and onto must be nonempty equal-length real vectors, and onto must be nonzero.",
}


def to_matrix(data: Sequence[Sequence[Any]]) -> sympy.Matrix:
    """Description:
    Construct an exact symbolic matrix from matrix entries supplied row by row.

    Args:
        data: A rectangular two-dimensional JSON array of rows. Each entry must be a JSON number or a SymPy-compatible expression string, for example [[1, "x"], [3, 4]].

    Returns:
        A SymPy Matrix object; the tool dispatcher serializes it as a Matrix([...]) string.
    """

    return sympy.Matrix(data)


def matrix_add(a: Sequence[Sequence[Any]], b: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Add two exact symbolic matrices entry by entry.

    Args:
        a: The first rectangular matrix as a two-dimensional JSON array; it must have exactly the same row and column counts as b.
        b: The second rectangular matrix as a two-dimensional JSON array; it must have exactly the same row and column counts as a.

    Returns:
        The entrywise sum as a Matrix([...]) string, or None when either matrix is malformed or their dimensions differ.
    """

    try:
        return format_answer(to_matrix(a) + to_matrix(b))
    except Exception:
        return None


def matrix_multiply(a: Sequence[Sequence[Any]], b: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute the ordered matrix product A*B using exact symbolic arithmetic.

    Args:
        a: The left rectangular matrix A as a two-dimensional JSON array; the number of its columns must equal the number of rows of b.
        b: The right rectangular matrix B as a two-dimensional JSON array; the number of its rows must equal the number of columns of a.

    Returns:
        The exact product A*B as a Matrix([...]) string, or None when an input is malformed or the inner dimensions differ.
    """

    try:
        return format_answer(to_matrix(a) * to_matrix(b))
    except Exception:
        return None


def matrix_transpose(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Transpose an exact symbolic matrix by interchanging rows and columns.

    Args:
        a: A rectangular matrix as a two-dimensional JSON array of rows; square and nonsquare matrices are both accepted.

    Returns:
        The transpose A.T as a Matrix([...]) string, or None when a cannot be parsed as a rectangular matrix.
    """

    try:
        return format_answer(to_matrix(a).T)
    except Exception:
        return None


def matrix_power(a: Sequence[Sequence[Any]], n: int) -> str | None:
    """Description:
    Raise a square exact symbolic matrix to an integer power.

    Args:
        a: A square matrix as a two-dimensional JSON array of rows; if n is negative, this matrix must also be invertible.
        n: The integer exponent. Zero returns the identity matrix; positive and negative integer exponents are accepted when defined.

    Returns:
        The exact matrix power A**n as a Matrix([...]) string, or None for a nonsquare matrix, a singular matrix with negative n, or malformed input.
    """

    try:
        return format_answer(to_matrix(a) ** n)
    except Exception:
        return None


def trace(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute the trace of a square exact symbolic matrix.

    Args:
        a: A square matrix as a two-dimensional JSON array of rows; its diagonal entries may be numbers or SymPy-compatible expression strings.

    Returns:
        The exact sum of the diagonal entries as a symbolic string, or None when a is malformed or not square.
    """

    try:
        return format_answer(to_matrix(a).trace())
    except Exception:
        return None


def determinant(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute the exact determinant of a square symbolic matrix.

    Args:
        a: A square matrix as a two-dimensional JSON array of rows, for example [[1, 2], [3, 4]]; entries may be exact numbers or symbolic expression strings. Never flatten matrix rows into one array.

    Returns:
        The exact determinant as a symbolic string, or None when a is malformed or not square.
    """

    try:
        return format_answer(to_matrix(a).det())
    except Exception:
        return None


def inverse_matrix(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute the exact multiplicative inverse of a nonsingular square matrix.

    Args:
        a: A square matrix as a two-dimensional JSON array of rows; it must have nonzero determinant.

    Returns:
        The exact inverse A**-1 as a Matrix([...]) string, or None when a is malformed, nonsquare, or singular.
    """

    try:
        return format_answer(to_matrix(a).inv())
    except Exception:
        return None


def matrix_rank(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute the exact column rank of a rectangular symbolic matrix.

    Args:
        a: A rectangular matrix as a two-dimensional JSON array of rows; each row must contain the same number of entries.

    Returns:
        The matrix rank as a decimal integer string, or None when a cannot be parsed as a rectangular matrix.
    """

    try:
        return format_answer(to_matrix(a).rank())
    except Exception:
        return None


def rref(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute the exact reduced row echelon form and pivot-column indices of a matrix.

    Args:
        a: A rectangular matrix as a two-dimensional JSON array of rows; entries may be exact numbers or SymPy-compatible strings.

    Returns:
        Text in the exact form 'rref: Matrix([...]), pivots: (i, ...)', using zero-based pivot-column indices, or None for malformed input.
    """

    try:
        matrix, pivots = to_matrix(a).rref()
        return f"rref: {format_answer(matrix)}, pivots: {pivots}"
    except Exception:
        return None


def solve_linear_system_matrix(a: Sequence[Sequence[Any]], b: Sequence[Any]) -> str | None:
    """Description:
    Solve the exact linear system A*x = b by Gauss-Jordan elimination.

    Args:
        a: The rectangular coefficient matrix A as a two-dimensional JSON array with one column per unknown.
        b: The right-hand-side vector b as a one-dimensional JSON array whose length must equal the number of rows of a.

    Returns:
        An exact solution column as a Matrix([...]) string, possibly containing free parameters for an underdetermined consistent system; None when dimensions mismatch, input is malformed, or the system is inconsistent.
    """

    try:
        return format_answer(to_matrix(a).gauss_jordan_solve(sympy.Matrix(b))[0])
    except Exception:
        return None


def is_linearly_independent(vectors: Sequence[Sequence[Any]]) -> bool | None:
    """Description:
    Determine whether a nonempty finite list of coordinate vectors is linearly independent.

    Args:
        vectors: A nonempty two-dimensional JSON array whose inner arrays are vectors of equal coordinate length, for example [[1, 0], [0, 1]].

    Returns:
        True exactly when the vectors are linearly independent, False when dependent, or None when the collection is empty, malformed, or contains unequal-length vectors.
    """

    try:
        if not vectors:
            return None
        matrix = sympy.Matrix.hstack(*(sympy.Matrix(vec) for vec in vectors))
        return matrix.rank() == len(vectors)
    except Exception:
        return None


def basis_and_dimension(vectors: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Select a maximal linearly independent sublist from a nonempty list of spanning vectors.

    Args:
        vectors: A nonempty two-dimensional JSON array of equal-length coordinate vectors, listed in the order from which basis vectors should be selected.

    Returns:
        Text 'basis: Matrix([...]),..., dimension: d' containing a maximal independent subset; output vectors use normalized deterministic ordering, or None for malformed or unequal-length vectors.
    """

    try:
        if not vectors:
            return None
        matrix = sympy.Matrix.hstack(*(sympy.Matrix(vec) for vec in vectors))
        cols = matrix.columnspace()
        return f"basis: {format_answer(cols)}, dimension: {len(cols)}"
    except Exception:
        return None


def nullspace_basis(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute a basis for the solution space of A*x = 0.

    Args:
        a: A rectangular coefficient matrix A as a two-dimensional JSON array, with one column per unknown.

    Returns:
        A comma-separated string of Matrix([...]) basis columns; the empty string denotes the trivial null space, and None denotes malformed input.
    """

    try:
        basis = to_matrix(a).nullspace()
        return format_answer(basis)
    except Exception:
        return None


def columnspace_basis(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute a basis for the span of the columns of a rectangular matrix.

    Args:
        a: A rectangular matrix as a two-dimensional JSON array; basis vectors are selected from its original columns.

    Returns:
        A comma-separated string of Matrix([...]) column vectors forming a basis, or None when a is malformed.
    """

    try:
        basis = to_matrix(a).columnspace()
        return format_answer(basis)
    except Exception:
        return None


def rowspace_basis(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute a basis for the span of the rows of a rectangular matrix.

    Args:
        a: A rectangular matrix as a two-dimensional JSON array whose rows all have the same length.

    Returns:
        A comma-separated string of one-row Matrix([...]) basis vectors, or None when a is malformed.
    """

    try:
        basis = to_matrix(a).rowspace()
        return format_answer(basis)
    except Exception:
        return None


def characteristic_polynomial(a: Sequence[Sequence[Any]], variable: str = "lambda") -> str | None:
    """Description:
    Compute the monic characteristic polynomial det(variable*I - A) of a square matrix.

    Args:
        a: A square matrix as a two-dimensional JSON array of rows; entries may be exact numbers or SymPy-compatible expression strings.
        variable: A nonempty string used as the polynomial indeterminate name, for example "t"; it is not a value to substitute.

    Returns:
        The expanded exact characteristic polynomial as a symbolic string, or None when a is malformed or not square.
    """

    try:
        symbol = sympy.Symbol(variable)
        poly = to_matrix(a).charpoly(symbol).as_expr()
        return format_answer(poly)
    except Exception:
        return None


def eigenvalues(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute all exact eigenvalues of a square symbolic matrix with algebraic multiplicity.

    Args:
        a: A square matrix as a two-dimensional JSON array of rows; use exact entries when exact eigenvalues are required.

    Returns:
        A comma-separated symbolic string listing each eigenvalue once per algebraic multiplicity, or None when a is malformed, nonsquare, or the symbolic computation fails.
    """

    try:
        values = []
        for value, multiplicity in to_matrix(a).eigenvals().items():
            values.extend([value] * multiplicity)
        return format_answer(values)
    except Exception:
        return None


def eigenvectors(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute exact eigenspace bases grouped by eigenvalue for a square matrix.

    Args:
        a: A square matrix as a two-dimensional JSON array of rows; entries may be exact numbers or SymPy-compatible expression strings.

    Returns:
        A comma-separated sequence of tuples (eigenvalue, algebraic multiplicity, [basis columns]) using Matrix([...]) strings, or None when computation is not applicable.
    """

    try:
        return format_answer(to_matrix(a).eigenvects())
    except Exception:
        return None


def diagonalize_matrix(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute an exact diagonalization A = P*D*P**-1 of a square matrix.

    Args:
        a: A square diagonalizable matrix as a two-dimensional JSON array; its entries may be exact numbers or SymPy-compatible strings.

    Returns:
        Text 'P: Matrix([...]), D: Matrix([...])' with A = P*D*P**-1, or None when a is malformed, nonsquare, or not diagonalizable.
    """

    try:
        p_matrix, d_matrix = to_matrix(a).diagonalize()
        return f"P: {format_answer(p_matrix)}, D: {format_answer(d_matrix)}"
    except Exception:
        return None


def jordan_form(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute an exact Jordan normal form A = P*J*P**-1 for a square matrix.

    Args:
        a: A square matrix as a two-dimensional JSON array; entries should permit exact symbolic Jordan-form computation.

    Returns:
        Text 'P: Matrix([...]), J: Matrix([...])' with A = P*J*P**-1, or None when a is malformed, nonsquare, or symbolic Jordan computation fails.
    """

    try:
        p_matrix, j_matrix = to_matrix(a).jordan_form()
        return f"P: {format_answer(p_matrix)}, J: {format_answer(j_matrix)}"
    except Exception:
        return None


def solve_homogeneous_system(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Solve the homogeneous linear system A*x = 0 by computing its null-space basis.

    Args:
        a: A rectangular coefficient matrix A as a two-dimensional JSON array, with one column for each unknown coordinate of x.

    Returns:
        A comma-separated string of Matrix([...]) basis solutions; the empty string means only x = 0, and None means malformed input.
    """

    try:
        basis = to_matrix(a).nullspace()
        return format_answer(basis)
    except Exception:
        return None


def rank_nullity(a: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Compute the rank and nullity of the linear map represented by a matrix.

    Args:
        a: A rectangular matrix as a two-dimensional JSON array; its column count is the dimension of the represented map's domain.

    Returns:
        Text 'rank: r, nullity: k', where k equals the number of columns minus r, or None when a is malformed.
    """

    try:
        matrix = to_matrix(a)
        return f"rank: {matrix.rank()}, nullity: {matrix.cols - matrix.rank()}"
    except Exception:
        return None


def quadratic_form_definiteness(matrix_data: Sequence[Sequence[Any]]) -> str | None:
    """Description:
    Classify a real symmetric quadratic form as definite, semidefinite, or indefinite.

    Args:
        matrix_data: A square symmetric two-dimensional JSON array representing the quadratic-form matrix; every entry must be provably real.

    Returns:
        One of positive_definite, negative_definite, positive_semidefinite, negative_semidefinite, or indefinite; None for nonsquare, nonsymmetric, nonreal, malformed, or sign-undecidable input.
    """

    try:
        matrix = to_matrix(matrix_data)
        if matrix.rows != matrix.cols or matrix != matrix.T:
            return None
        if any(value.is_real is not True for value in matrix):
            return None
        eigenvals = list(matrix.eigenvals().keys())
        if all(val.is_positive for val in eigenvals):
            return "positive_definite"
        if all(val.is_negative for val in eigenvals):
            return "negative_definite"
        if all(val.is_nonnegative for val in eigenvals):
            return "positive_semidefinite"
        if all(val.is_nonpositive for val in eigenvals):
            return "negative_semidefinite"
        if any(val.is_positive for val in eigenvals) and any(
            val.is_negative for val in eigenvals
        ):
            return "indefinite"
        return None
    except Exception:
        return None


def gram_schmidt(vectors: Sequence[Sequence[Any]], normalize: bool = False) -> str | None:
    """Description:
    Apply the exact Gram-Schmidt process to linearly independent real coordinate vectors.

    Args:
        vectors: A nonempty two-dimensional JSON array of linearly independent, equal-length real coordinate vectors in the order to orthogonalize.
        normalize: Set false for an orthogonal basis or true to divide every output vector by its Euclidean norm and obtain an orthonormal basis.

    Returns:
        A comma-separated string of orthogonal Matrix([...]) vectors in normalized deterministic order, or None for empty, unequal-length, linearly dependent, malformed, or nonreal input.
    """

    try:
        columns = [sympy.Matrix(vec) for vec in vectors]
        if not columns or any(value.is_real is not True for column in columns for value in column):
            return None
        result = sympy.GramSchmidt(columns, orthonormal=normalize)
        return format_answer(result)
    except Exception:
        return None


def inner_product(a: Sequence[Any], b: Sequence[Any]) -> str | None:
    """Description:
    Compute the standard real Euclidean inner product sum(a_i*b_i).

    Args:
        a: The first nonempty real coordinate vector as a one-dimensional JSON array.
        b: The second nonempty real coordinate vector as a one-dimensional JSON array with exactly the same length as a.

    Returns:
        The exact scalar sum(a_i*b_i) as a symbolic string, or None for malformed or unequal-length vectors; complex conjugation is not applied.
    """

    try:
        left = sympy.Matrix(a)
        right = sympy.Matrix(b)
        if not a or len(a) != len(b):
            return None
        if any(value.is_real is not True for value in (*left, *right)):
            return None
        return format_answer(left.dot(right))
    except Exception:
        return None


def vector_norm(a: Sequence[Any]) -> str | None:
    """Description:
    Compute the standard Euclidean norm sqrt(sum(a_i**2)) of a real coordinate vector.

    Args:
        a: A nonempty real coordinate vector as a one-dimensional JSON array; entries may be exact real numbers or real symbolic expressions.

    Returns:
        The exact square-root expression sqrt(sum(a_i**2)) as a symbolic string, or None for malformed input; this is not the Hermitian norm of a complex vector.
    """

    try:
        vector = sympy.Matrix(a)
        if not a or any(value.is_real is not True for value in vector):
            return None
        return format_answer(sympy.sqrt(vector.dot(vector)))
    except Exception:
        return None


def projection(vector: Sequence[Any], onto: Sequence[Any]) -> str | None:
    """Description:
    Orthogonally project a real coordinate vector onto the line spanned by another vector.

    Args:
        vector: The real coordinate vector v to project, supplied as a nonempty one-dimensional JSON array.
        onto: The nonzero real coordinate vector u spanning the target line; it must have exactly the same length as vector.

    Returns:
        The exact column Matrix (v dot u)/(u dot u)*u as a Matrix([...]) string, or None for malformed, unequal-length, or zero onto vectors.
    """

    try:
        v = sympy.Matrix(vector)
        u = sympy.Matrix(onto)
        if not vector or len(vector) != len(onto):
            return None
        if any(value.is_real is not True for value in (*v, *u)) or u.dot(u) == 0:
            return None
        return format_answer((v.dot(u) / u.dot(u)) * u)
    except Exception:
        return None


__all__ = [
    "linear_algebra_symbolic",
    "to_matrix",
    "matrix_add",
    "matrix_multiply",
    "matrix_transpose",
    "matrix_power",
    "trace",
    "determinant",
    "inverse_matrix",
    "matrix_rank",
    "rref",
    "solve_linear_system_matrix",
    "is_linearly_independent",
    "basis_and_dimension",
    "nullspace_basis",
    "columnspace_basis",
    "rowspace_basis",
    "characteristic_polynomial",
    "eigenvalues",
    "eigenvectors",
    "diagonalize_matrix",
    "jordan_form",
    "solve_homogeneous_system",
    "rank_nullity",
    "quadratic_form_definiteness",
    "gram_schmidt",
    "inner_product",
    "vector_norm",
    "projection",
]
