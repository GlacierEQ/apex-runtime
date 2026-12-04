from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from apex_runtime.algorithms.linalg import lu_factor

RHSFunc = Callable[[float, list[float]], Sequence[float]]
JacFunc = Callable[[float, list[float]], list[list[float]]]

_D_COEFF: float = 1.0 / (2.0 + math.sqrt(2.0))
_E32_COEFF: float = 6.0 + math.sqrt(2.0)


@dataclass(frozen=True)
class StiffODESolution:
    t: list[float]
    y: list[list[float]]
    nfev: int
    njev: int
    nlu: int
    success: bool
    message: str


def _eval_rhs(rhs: RHSFunc, t: float, y: list[float], n: int) -> list[float]:
    val = [float(x) for x in rhs(t, list(y))]
    if len(val) != n or not all(math.isfinite(x) for x in val):
        raise ValueError("rhs returned non-finite or mismatched vector")
    return val


def _finite_diff_jacobian(
    rhs: RHSFunc,
    t: float,
    y: list[float],
    f0: list[float],
) -> tuple[list[list[float]], int]:
    n = len(y)
    eps_sqrt = math.sqrt(2.220446049250313e-16)
    jac = [[0.0] * n for _ in range(n)]
    for j in range(n):
        step = eps_sqrt * max(abs(y[j]), 1.0)
        y_pert = list(y)
        y_pert[j] += step
        fj = _eval_rhs(rhs, t, y_pert, n)
        inv_step = 1.0 / step
        for i in range(n):
            jac[i][j] = (fj[i] - f0[i]) * inv_step
    return jac, n


def _time_derivative(
    rhs: RHSFunc,
    t: float,
    t_end: float,
    y: list[float],
    f0: list[float],
) -> list[float]:
    n = len(y)
    dt = max(1e-7 * max(abs(t), 1.0), 1e-9)
    if t + dt > t_end:
        dt = -dt
    f_dt = _eval_rhs(rhs, t + dt, y, n)
    return [(f_dt[i] - f0[i]) / dt for i in range(n)]


def _build_w_matrix(jac: list[list[float]], h: float) -> list[list[float]]:
    n = len(jac)
    hd = h * _D_COEFF
    return [
        [(1.0 if i == j else 0.0) - hd * jac[i][j] for j in range(n)] for i in range(n)
    ]


def _lu_solve_factored(
    lu: list[list[float]],
    piv: list[int],
    rhs_vec: list[float],
) -> list[float]:
    n = len(lu)
    y = [rhs_vec[piv[i]] for i in range(n)]
    for i in range(n):
        acc = y[i]
        row = lu[i]
        for j in range(i):
            acc -= row[j] * y[j]
        y[i] = acc
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        acc = y[i]
        row = lu[i]
        for j in range(i + 1, n):
            acc -= row[j] * x[j]
        x[i] = acc / row[i]
    return x


def _error_norm(
    err: list[float], y: list[float], y_new: list[float], rtol: float, atol: float
) -> float:
    n = len(err)
    acc = 0.0
    for i in range(n):
        scale = atol + rtol * max(abs(y[i]), abs(y_new[i]))
        ratio = err[i] / scale
        acc += ratio * ratio
    return math.sqrt(acc / n)


def _rosenbrock23_stage(
    rhs: RHSFunc,
    t: float,
    h: float,
    y: list[float],
    f0: list[float],
    ft: list[float],
    lu: list[list[float]],
    piv: list[int],
) -> tuple[list[float], list[float], list[float]]:
    n = len(y)
    hd = h * _D_COEFF
    rhs1 = [f0[i] + hd * ft[i] for i in range(n)]
    k1 = _lu_solve_factored(lu, piv, rhs1)
    y_mid = [y[i] + 0.5 * h * k1[i] for i in range(n)]
    f1 = _eval_rhs(rhs, t + 0.5 * h, y_mid, n)
    rhs2 = [f1[i] - k1[i] for i in range(n)]
    k2_delta = _lu_solve_factored(lu, piv, rhs2)
    k2 = [k2_delta[i] + k1[i] for i in range(n)]
    y_new = [y[i] + h * k2[i] for i in range(n)]
    f2 = _eval_rhs(rhs, t + h, y_new, n)
    rhs3 = [
        f2[i] - _E32_COEFF * (k2[i] - f1[i]) - 2.0 * (k1[i] - f0[i]) + hd * ft[i]
        for i in range(n)
    ]
    k3 = _lu_solve_factored(lu, piv, rhs3)
    err = [(h / 6.0) * (k1[i] - 2.0 * k2[i] + k3[i]) for i in range(n)]
    return y_new, f2, err


def _require_real(name: str, value: float) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"{name} must be a finite real number")
    return float(value)


def _eval_jacobian(
    jac_fn: JacFunc, t: float, y: list[float], n: int
) -> list[list[float]]:
    raw = jac_fn(t, list(y))
    if len(raw) != n or any(len(row) != n for row in raw):
        raise ValueError("jacobian must return an n x n matrix")
    mat = [[_require_real("jacobian", entry) for entry in row] for row in raw]
    return mat


def _validate_stiff_inputs(
    t_span: tuple[float, float],
    y0: Sequence[float],
    rtol: float,
    atol: float,
    max_step: float | None,
    max_steps: int,
) -> tuple[float, float, list[float], float]:
    t0 = _require_real("t0", t_span[0])
    t_end = _require_real("t_end", t_span[1])
    if t_end <= t0:
        raise ValueError("t_span must satisfy finite t0 < t_end")
    y = [_require_real("y0", v) for v in y0]
    if not y:
        raise ValueError("y0 must be non-empty and finite")
    rtol_v = _require_real("rtol", rtol)
    atol_v = _require_real("atol", atol)
    if rtol_v <= 0.0 or atol_v <= 0.0:
        raise ValueError("rtol and atol must be positive and finite")
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps <= 0:
        raise ValueError("max_steps must be a positive integer")
    span = t_end - t0
    if max_step is None:
        h_max = span
    else:
        ms_v = _require_real("max_step", max_step)
        if ms_v <= 0.0:
            raise ValueError("max_step must be positive and finite")
        h_max = min(span, ms_v)
    return t0, t_end, y, h_max


def _advance_rosenbrock_step(
    rhs: RHSFunc,
    t: float,
    h: float,
    h_min: float,
    h_max: float,
    y: list[float],
    f0: list[float],
    ft: list[float],
    jac: list[list[float]],
    rtol: float,
    atol: float,
) -> tuple[bool, float, float, list[float], list[float], int, int]:
    nfev_inc = 0
    nlu_inc = 0
    while True:
        lu, piv = lu_factor(_build_w_matrix(jac, h))
        nlu_inc += 1
        y_new, f2, err = _rosenbrock23_stage(rhs, t, h, y, f0, ft, lu, piv)
        nfev_inc += 2
        err_n = _error_norm(err, y, y_new, rtol, atol)
        if err_n <= 1.0:
            factor = (
                5.0
                if err_n < 1e-4
                else min(5.0, max(0.2, 0.8 * (err_n ** (-1.0 / 3.0))))
            )
            next_h = min(h_max, max(h_min, h * factor))
            return True, t + h, next_h, y_new, f2, nfev_inc, nlu_inc
        h = h * max(0.1, min(0.5, 0.8 * (err_n ** (-1.0 / 3.0))))
        if h < h_min:
            return False, t, h, y, f0, nfev_inc, nlu_inc


def solve_stiff_rosenbrock23(
    rhs: RHSFunc,
    t_span: tuple[float, float],
    y0: Sequence[float],
    rtol: float = 1e-6,
    atol: float = 1e-9,
    jacobian: JacFunc | None = None,
    max_step: float | None = None,
    max_steps: int = 10000,
) -> StiffODESolution:
    """L-stable adaptive Rosenbrock(2,3) solver (Shampine & Reichelt 1997 ode23s)."""
    t0, t_end, y, h_max = _validate_stiff_inputs(
        t_span, y0, rtol, atol, max_step, max_steps
    )
    n = len(y)
    span = t_end - t0
    h_min = 1e-14 * max(1.0, span)

    f0 = _eval_rhs(rhs, t0, y, n)
    nfev, njev, nlu = 1, 0, 0

    rel_slope = max(abs(f0[i]) / max(1.0, abs(y[i])) for i in range(n))
    h = (
        min(h_max, 0.01 * span)
        if rel_slope == 0.0
        else min(h_max, (rtol ** (1.0 / 3.0)) / rel_slope)
    )
    h = max(h, h_min)

    t = t0
    ts = [t]
    ys = [list(y)]

    for _step in range(max_steps):
        if t >= t_end - 1e-12 * max(1.0, abs(t_end)):
            return StiffODESolution(
                t=ts,
                y=ys,
                nfev=nfev,
                njev=njev,
                nlu=nlu,
                success=True,
                message="converged",
            )
        h_try = min(h, t_end - t)
        if jacobian is None:
            jac, evals = _finite_diff_jacobian(rhs, t, y, f0)
            nfev += evals
        else:
            jac = _eval_jacobian(jacobian, t, y, n)
        njev += 1
        ft = _time_derivative(rhs, t, t_end, y, f0)
        nfev += 1

        ok, t, h, y, f0, fev_d, lu_d = _advance_rosenbrock_step(
            rhs, t, h_try, h_min, h_max, y, f0, ft, jac, rtol, atol
        )
        nfev += fev_d
        nlu += lu_d
        if not ok:
            return StiffODESolution(
                t=ts,
                y=ys,
                nfev=nfev,
                njev=njev,
                nlu=nlu,
                success=False,
                message="step_size_underflow",
            )
        ts.append(t)
        ys.append(list(y))
        if t >= t_end - 1e-12 * max(1.0, abs(t_end)):
            return StiffODESolution(
                t=ts,
                y=ys,
                nfev=nfev,
                njev=njev,
                nlu=nlu,
                success=True,
                message="converged",
            )

    return StiffODESolution(
        t=ts,
        y=ys,
        nfev=nfev,
        njev=njev,
        nlu=nlu,
        success=False,
        message="max_steps_exceeded",
    )
