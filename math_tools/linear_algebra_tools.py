"""高等代数与线性代数工具：矩阵、秩、特征值、子空间和二次型。"""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from math_tools.common.formatter import format_answer
from math_tools.common.sympy_backend import linear_algebra_symbolic


def to_matrix(data: Sequence[Sequence[Any]]) -> sympy.Matrix:
    """把二维列表转换成 SymPy 矩阵。"""

    return sympy.Matrix(data)


def matrix_add(a: Sequence[Sequence[Any]], b: Sequence[Sequence[Any]]) -> str | None:
    """矩阵加法。"""

    try:
        return format_answer(to_matrix(a) + to_matrix(b))
    except Exception:
        return None


def matrix_multiply(a: Sequence[Sequence[Any]], b: Sequence[Sequence[Any]]) -> str | None:
    """矩阵乘法。"""

    try:
        return format_answer(to_matrix(a) * to_matrix(b))
    except Exception:
        return None


def matrix_transpose(a: Sequence[Sequence[Any]]) -> str | None:
    """矩阵转置。"""

    try:
        return format_answer(to_matrix(a).T)
    except Exception:
        return None


def matrix_power(a: Sequence[Sequence[Any]], n: int) -> str | None:
    """矩阵幂。"""

    try:
        return format_answer(to_matrix(a) ** n)
    except Exception:
        return None


def trace(a: Sequence[Sequence[Any]]) -> str | None:
    """矩阵迹。"""

    try:
        return format_answer(to_matrix(a).trace())
    except Exception:
        return None


def determinant(a: Sequence[Sequence[Any]]) -> str | None:
    """矩阵行列式。"""

    try:
        return format_answer(to_matrix(a).det())
    except Exception:
        return None


def inverse_matrix(a: Sequence[Sequence[Any]]) -> str | None:
    """矩阵逆。"""

    try:
        return format_answer(to_matrix(a).inv())
    except Exception:
        return None


def matrix_rank(a: Sequence[Sequence[Any]]) -> str | None:
    """矩阵秩。"""

    try:
        return format_answer(to_matrix(a).rank())
    except Exception:
        return None


def rref(a: Sequence[Sequence[Any]]) -> str | None:
    """行最简形。"""

    try:
        matrix, pivots = to_matrix(a).rref()
        return f"rref: {format_answer(matrix)}, pivots: {pivots}"
    except Exception:
        return None


def solve_linear_system_matrix(a: Sequence[Sequence[Any]], b: Sequence[Any]) -> str | None:
    """解线性方程组 Ax=b。"""

    try:
        return format_answer(to_matrix(a).gauss_jordan_solve(sympy.Matrix(b))[0])
    except Exception:
        return None


def is_linearly_independent(vectors: Sequence[Sequence[Any]]) -> bool | None:
    """判断向量组线性无关。"""

    try:
        matrix = sympy.Matrix.hstack(*(sympy.Matrix(vec) for vec in vectors))
        return matrix.rank() == len(vectors)
    except Exception:
        return None


def basis_and_dimension(vectors: Sequence[Sequence[Any]]) -> str | None:
    """求张成空间的一组基和维数。"""

    try:
        matrix = sympy.Matrix.hstack(*(sympy.Matrix(vec) for vec in vectors))
        cols = matrix.columnspace()
        return f"basis: {format_answer(cols)}, dimension: {len(cols)}"
    except Exception:
        return None


def nullspace_basis(a: Sequence[Sequence[Any]]) -> str | None:
    """零空间基。"""

    try:
        basis = to_matrix(a).nullspace()
        return format_answer(basis)
    except Exception:
        return None


def columnspace_basis(a: Sequence[Sequence[Any]]) -> str | None:
    """列空间基。"""

    try:
        basis = to_matrix(a).columnspace()
        return format_answer(basis)
    except Exception:
        return None


def rowspace_basis(a: Sequence[Sequence[Any]]) -> str | None:
    """行空间基。"""

    try:
        basis = to_matrix(a).rowspace()
        return format_answer(basis)
    except Exception:
        return None


def characteristic_polynomial(a: Sequence[Sequence[Any]], variable: str = "lambda") -> str | None:
    """特征多项式。"""

    try:
        symbol = sympy.Symbol(variable)
        poly = to_matrix(a).charpoly(symbol).as_expr()
        return format_answer(poly)
    except Exception:
        return None


def eigenvalues(a: Sequence[Sequence[Any]]) -> str | None:
    """特征值。"""

    try:
        values = []
        for value, multiplicity in to_matrix(a).eigenvals().items():
            values.extend([value] * multiplicity)
        return format_answer(values)
    except Exception:
        return None


def eigenvectors(a: Sequence[Sequence[Any]]) -> str | None:
    """特征向量。"""

    try:
        return format_answer(to_matrix(a).eigenvects())
    except Exception:
        return None


def diagonalize_matrix(a: Sequence[Sequence[Any]]) -> str | None:
    """判断并求对角化结果。"""

    try:
        p_matrix, d_matrix = to_matrix(a).diagonalize()
        return f"P: {format_answer(p_matrix)}, D: {format_answer(d_matrix)}"
    except Exception:
        return None


def jordan_form(a: Sequence[Sequence[Any]]) -> str | None:
    """Jordan 标准形。"""

    try:
        p_matrix, j_matrix = to_matrix(a).jordan_form()
        return f"P: {format_answer(p_matrix)}, J: {format_answer(j_matrix)}"
    except Exception:
        return None


def solve_homogeneous_system(a: Sequence[Sequence[Any]]) -> str | None:
    """求齐次方程组 Ax=0 的通解基。"""

    try:
        basis = to_matrix(a).nullspace()
        return format_answer(basis)
    except Exception:
        return None


def rank_nullity(a: Sequence[Sequence[Any]]) -> str | None:
    """秩-零化度信息。"""

    try:
        matrix = to_matrix(a)
        return f"rank: {matrix.rank()}, nullity: {matrix.cols - matrix.rank()}"
    except Exception:
        return None


def quadratic_form_definiteness(matrix_data: Sequence[Sequence[Any]]) -> str | None:
    """二次型正定性判断。"""

    try:
        matrix = to_matrix(matrix_data)
        eigenvals = list(matrix.eigenvals().keys())
        if all(val.is_positive for val in eigenvals):
            return "positive_definite"
        if all(val.is_negative for val in eigenvals):
            return "negative_definite"
        if all(val.is_nonnegative for val in eigenvals):
            return "positive_semidefinite"
        if all(val.is_nonpositive for val in eigenvals):
            return "negative_semidefinite"
        return "indefinite"
    except Exception:
        return None


def gram_schmidt(vectors: Sequence[Sequence[Any]], normalize: bool = False) -> str | None:
    """Gram-Schmidt 正交化。"""

    try:
        result = sympy.GramSchmidt([sympy.Matrix(vec) for vec in vectors], orthonormal=normalize)
        return format_answer(result)
    except Exception:
        return None


def inner_product(a: Sequence[Any], b: Sequence[Any]) -> str | None:
    """内积。"""

    try:
        return format_answer(sympy.Matrix(a).dot(sympy.Matrix(b)))
    except Exception:
        return None


def vector_norm(a: Sequence[Any]) -> str | None:
    """向量范数。"""

    try:
        return format_answer(sympy.sqrt(sympy.Matrix(a).dot(sympy.Matrix(a))))
    except Exception:
        return None


def projection(vector: Sequence[Any], onto: Sequence[Any]) -> str | None:
    """向量投影。"""

    try:
        v = sympy.Matrix(vector)
        u = sympy.Matrix(onto)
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
