from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

RHSFunction = Callable[[float, Sequence[float]], list[float]]

RK45_C: tuple[float, ...] = (0.0, 1.0 / 5.0, 3.0 / 10.0, 4.0 / 5.0, 8.0 / 9.0, 1.0)
RK45_A: tuple[tuple[float, ...], ...] = (
    (),
    (1.0 / 5.0,),
    (3.0 / 40.0, 9.0 / 40.0),
    (44.0 / 45.0, -56.0 / 15.0, 32.0 / 9.0),
    (19372.0 / 6561.0, -25360.0 / 2187.0, 64448.0 / 6561.0, -212.0 / 729.0),
    (9017.0 / 3168.0, -355.0 / 33.0, 46732.0 / 5247.0, 49.0 / 176.0, -5103.0 / 18656.0),
)
RK45_B: tuple[float, ...] = (
    35.0 / 384.0,
    0.0,
    500.0 / 1113.0,
    125.0 / 192.0,
    -2187.0 / 6784.0,
    11.0 / 84.0,
)
RK45_E: tuple[float, ...] = (
    -71.0 / 57600.0,
    0.0,
    71.0 / 16695.0,
    -71.0 / 1920.0,
    17253.0 / 339200.0,
    -22.0 / 525.0,
    1.0 / 40.0,
)

SAFETY = 0.9
MIN_FACTOR = 0.2
MAX_FACTOR = 10.0


@dataclass(frozen=True)
class ODESolution:
    t: list[float]
    y: list[list[float]]
    nfev: int
    accepted_steps: int
    rejected_steps: int
    success: bool


def _rms_norm(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    return math.sqrt(sum(v * v for v in values) / len(values))


def _select_initial_step(
    fun: RHSFunction,
    t0: float,
    y0: list[float],
    f0: list[float],
    direction: float,
    rtol: float,
    atol: float,
) -> tuple[float, int]:
    scale = [atol + abs(v) * rtol for v in y0]
    d0 = _rms_norm([v / s for v, s in zip(y0, scale, strict=True)])
    d1 = _rms_norm([v / s for v, s in zip(f0, scale, strict=True)])
    h0 = 1e-6 if d0 < 1e-5 or d1 < 1e-5 else 0.01 * d0 / d1

    y1 = [yi + h0 * direction * fi for yi, fi in zip(y0, f0, strict=True)]
    f1 = fun(t0 + h0 * direction, y1)
    d2 = _rms_norm([(b - a) / s for a, b, s in zip(f0, f1, scale, strict=True)]) / h0

    if d1 <= 1e-15 and d2 <= 1e-15:
        h1 = max(1e-6, h0 * 1e-3)
    else:
        h1 = (0.01 / max(d1, d2)) ** (1.0 / 5.0)
    return min(100.0 * h0, h1), 1


def _rk45_stages(
    fun: RHSFunction,
    t: float,
    y: list[float],
    f_start: list[float],
    h: float,
) -> tuple[list[float], list[float], list[list[float]]]:
    dim = len(y)
    stages: list[list[float]] = [f_start]

    for s_idx in range(1, 6):
        a_row = RK45_A[s_idx]
        y_stage = [
            y[d] + h * sum(a_row[k] * stages[k][d] for k in range(s_idx))
            for d in range(dim)
        ]
        stages.append(fun(t + RK45_C[s_idx] * h, y_stage))

    y_new = [
        y[d] + h * sum(RK45_B[k] * stages[k][d] for k in range(6)) for d in range(dim)
    ]
    f_new = fun(t + h, y_new)
    stages.append(f_new)
    return y_new, f_new, stages


def _estimate_error_norm(
    y: list[float],
    y_new: list[float],
    stages: list[list[float]],
    h: float,
    rtol: float,
    atol: float,
) -> float:
    dim = len(y)
    scaled_err: list[float] = []
    for d in range(dim):
        err_d = h * sum(RK45_E[k] * stages[k][d] for k in range(7))
        tol_d = atol + max(abs(y[d]), abs(y_new[d])) * rtol
        scaled_err.append(err_d / tol_d)
    return _rms_norm(scaled_err)


def _validate_rk45_params(
    rtol: float, atol: float, max_step: float, max_steps: int
) -> None:
    if rtol <= 0.0 or atol <= 0.0:
        raise ValueError("rtol and atol must be strictly positive")
    if max_step <= 0.0 or math.isnan(max_step):
        raise ValueError("max_step must be strictly positive")
    if max_steps < 0:
        raise ValueError("max_steps must be non-negative")


def _accepted_step_factor(err_norm: float) -> float:
    if err_norm == 0.0:
        return MAX_FACTOR
    return float(min(MAX_FACTOR, SAFETY * (err_norm**-0.2)))


def solve_ivp_rk45(
    fun: RHSFunction,
    t_span: tuple[float, float],
    y0: Sequence[float],
    rtol: float = 1e-6,
    atol: float = 1e-9,
    max_step: float = math.inf,
    max_steps: int = 50000,
) -> ODESolution:
    """Adaptive Dormand-Prince 5(4) ODE solver adapted from SciPy RK45 (BSD-3-Clause)."""
    t0, tf = float(t_span[0]), float(t_span[1])
    y = [float(v) for v in y0]
    _validate_rk45_params(rtol, atol, max_step, max_steps)
    if t0 == tf:
        return ODESolution([t0], [list(y)], 0, 0, 0, True)

    direction = 1.0 if tf > t0 else -1.0
    f = fun(t0, y)
    nfev = 1
    h_abs, init_evals = _select_initial_step(fun, t0, y, f, direction, rtol, atol)
    nfev += init_evals
    h_abs = min(h_abs, max_step, abs(tf - t0))

    t = t0
    t_values = [t]
    y_values = [list(y)]
    accepted = 0
    rejected = 0

    for _ in range(max_steps):
        if direction * (t - tf) >= 0.0:
            return ODESolution(t_values, y_values, nfev, accepted, rejected, True)

        remaining = abs(tf - t)
        h_abs = min(h_abs, max_step, remaining)
        h = h_abs * direction

        y_new, f_new, stages = _rk45_stages(fun, t, y, f, h)
        nfev += 6
        err_norm = _estimate_error_norm(y, y_new, stages, h, rtol, atol)

        if err_norm <= 1.0:
            t = tf if remaining == h_abs else t + h
            y = y_new
            f = f_new
            t_values.append(t)
            y_values.append(list(y))
            accepted += 1
            if direction * (t - tf) >= 0.0:
                return ODESolution(t_values, y_values, nfev, accepted, rejected, True)
            h_abs *= _accepted_step_factor(err_norm)
        else:
            rejected += 1
            h_abs *= max(MIN_FACTOR, SAFETY * (err_norm**-0.2))
            if h_abs <= 1e-15 * max(1.0, abs(t)):
                return ODESolution(t_values, y_values, nfev, accepted, rejected, False)

    return ODESolution(t_values, y_values, nfev, accepted, rejected, False)
