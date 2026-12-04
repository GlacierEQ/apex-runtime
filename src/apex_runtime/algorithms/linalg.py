from __future__ import annotations

import math
from collections.abc import Sequence

Matrix = list[list[float]]


def _copy_matrix(matrix: Sequence[Sequence[float]]) -> Matrix:
    result: Matrix = []
    for row in matrix:
        converted = [float(val) for val in row]
        if not all(math.isfinite(val) for val in converted):
            raise ValueError("Matrix entries must all be finite numbers")
        result.append(converted)
    return result


def _validate_square(matrix: Sequence[Sequence[float]]) -> int:
    n = len(matrix)
    if n == 0 or any(len(row) != n for row in matrix):
        raise ValueError("Matrix must be non-empty and square")
    return n


def lu_factor(
    matrix: Sequence[Sequence[float]],
    singular_tol: float = 1e-14,
) -> tuple[Matrix, list[int]]:
    """In-place style Doolittle LU factorization with partial pivoting."""
    n = _validate_square(matrix)
    lu = _copy_matrix(matrix)
    pivots = list(range(n))

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(lu[r][col]))
        if abs(lu[pivot_row][col]) <= singular_tol:
            raise ValueError(f"Matrix is singular or nearly singular at column {col}")
        if pivot_row != col:
            lu[col], lu[pivot_row] = lu[pivot_row], lu[col]
            pivots[col], pivots[pivot_row] = pivots[pivot_row], pivots[col]

        pivot_val = lu[col][col]
        for row in range(col + 1, n):
            factor = lu[row][col] / pivot_val
            lu[row][col] = factor
            for k in range(col + 1, n):
                lu[row][k] -= factor * lu[col][k]

    return lu, pivots


def lu_solve(
    matrix: Sequence[Sequence[float]],
    rhs: Sequence[float],
    singular_tol: float = 1e-14,
) -> list[float]:
    """Solve Ax = b via LU factorization with partial pivoting."""
    lu, pivots = lu_factor(matrix, singular_tol=singular_tol)
    n = len(lu)
    if len(rhs) != n:
        raise ValueError("Right-hand side length must match matrix dimension")
    if not all(math.isfinite(float(val)) for val in rhs):
        raise ValueError("Right-hand side must contain finite numbers")

    y = [float(rhs[pivots[i]]) for i in range(n)]
    for i in range(n):
        for j in range(i):
            y[i] -= lu[i][j] * y[j]

    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        acc = y[i] - sum(lu[i][j] * x[j] for j in range(i + 1, n))
        x[i] = acc / lu[i][i]
    return x


def cholesky_decompose(
    matrix: Sequence[Sequence[float]],
    tol: float = 1e-14,
) -> Matrix:
    """Compute lower-triangular Cholesky factor L such that A = L @ L.T."""
    n = _validate_square(matrix)
    mat = _copy_matrix(matrix)
    lower: Matrix = [[0.0] * n for _ in range(n)]

    for i in range(n):
        for j in range(i + 1):
            dot = sum(lower[i][k] * lower[j][k] for k in range(j))
            if i == j:
                diag = mat[i][i] - dot
                if diag <= tol:
                    raise ValueError("Matrix is not symmetric positive definite")
                lower[i][j] = math.sqrt(diag)
            else:
                if abs(mat[i][j] - mat[j][i]) > 1e-10:
                    raise ValueError("Matrix must be symmetric")
                lower[i][j] = (mat[i][j] - dot) / lower[j][j]

    return lower


def _householder_vector(column: list[float]) -> tuple[list[float], float]:
    norm_x = math.sqrt(sum(v * v for v in column))
    if norm_x == 0.0:
        return [0.0] * len(column), 0.0
    sign = 1.0 if column[0] >= 0.0 else -1.0
    v = list(column)
    v[0] += sign * norm_x
    v_norm_sq = sum(val * val for val in v)
    beta = 2.0 / v_norm_sq if v_norm_sq > 0.0 else 0.0
    return v, beta


def _apply_householder_left(
    mat: Matrix,
    v: list[float],
    beta: float,
    row_start: int,
    col_start: int,
) -> None:
    if beta == 0.0:
        return
    m = len(mat)
    n = len(mat[0])
    for j in range(col_start, n):
        dot = sum(v[i - row_start] * mat[i][j] for i in range(row_start, m))
        scale = beta * dot
        for i in range(row_start, m):
            mat[i][j] -= scale * v[i - row_start]


def _apply_householder_rhs(
    qtb: list[float],
    v: Sequence[float],
    beta: float,
    col: int,
) -> None:
    if beta == 0.0:
        return
    m = len(qtb)
    dot_b = sum(v[i - col] * qtb[i] for i in range(col, m))
    scale = beta * dot_b
    for i in range(col, m):
        qtb[i] -= scale * v[i - col]


def _back_substitute_upper(
    r_mat: Matrix,
    qtb: Sequence[float],
    n: int,
    rank_tol: float,
) -> list[float]:
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        diag = r_mat[i][i]
        if abs(diag) <= rank_tol:
            raise ValueError(f"Design matrix is rank-deficient at column {i}")
        acc = qtb[i] - sum(r_mat[i][j] * x[j] for j in range(i + 1, n))
        x[i] = acc / diag
    return x


def qr_least_squares(
    design: Sequence[Sequence[float]],
    observations: Sequence[float],
    rank_tol: float = 1e-12,
) -> list[float]:
    """Solve min ||Ax - b||_2 via Householder QR factorization."""
    m = len(design)
    if m == 0 or len(design[0]) == 0:
        raise ValueError("Design matrix must be non-empty")
    n = len(design[0])
    if m < n:
        raise ValueError("Design matrix must have at least as many rows as columns")
    if len(observations) != m or any(len(row) != n for row in design):
        raise ValueError("Incompatible dimensions for least squares problem")

    r_mat = _copy_matrix(design)
    qtb = [float(val) for val in observations]
    if not all(math.isfinite(val) for val in qtb):
        raise ValueError("Observations must contain finite numbers")

    for col in range(n):
        sub_col = [r_mat[row][col] for row in range(col, m)]
        v, beta = _householder_vector(sub_col)
        _apply_householder_left(r_mat, v, beta, col, col)
        _apply_householder_rhs(qtb, v, beta, col)

    return _back_substitute_upper(r_mat, qtb, n, rank_tol)
