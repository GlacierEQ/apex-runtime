from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class RootResult:
    root: float
    function_value: float
    iterations: int
    function_calls: int
    converged: bool


def _same_sign(a: float, b: float) -> bool:
    return math.copysign(1.0, a) == math.copysign(1.0, b)


def _compute_trial_step(
    xpre: float,
    xcur: float,
    xblk: float,
    fpre: float,
    fcur: float,
    fblk: float,
) -> float:
    if xpre == xblk:
        return -fcur * (xcur - xpre) / (fcur - fpre)
    dpre = (fpre - fcur) / (xpre - xcur)
    dblk = (fblk - fcur) / (xblk - xcur)
    return -fcur * (fblk * dblk - fpre * dpre) / (dblk * dpre * (fblk - fpre))


def _select_step(
    xpre: float,
    xcur: float,
    xblk: float,
    fpre: float,
    fcur: float,
    fblk: float,
    spre: float,
    scur: float,
    sbis: float,
    delta: float,
) -> tuple[float, float]:
    if abs(spre) > delta and abs(fcur) < abs(fpre):
        stry = _compute_trial_step(xpre, xcur, xblk, fpre, fcur, fblk)
        if 2.0 * abs(stry) < min(abs(spre), 3.0 * abs(sbis) - delta):
            return scur, stry
    return sbis, sbis


def brentq(
    func: Callable[[float], float],
    a: float,
    b: float,
    xtol: float = 2e-12,
    rtol: float = 8.881784197001252e-16,
    max_iter: int = 100,
) -> RootResult:
    """Bracketed root finder adapted from SciPy's brentq.c (BSD-3-Clause)."""
    if xtol <= 0.0 or rtol < 0.0:
        raise ValueError("xtol must be positive and rtol must be non-negative")

    xpre = float(a)
    xcur = float(b)
    fpre = func(xpre)
    fcur = func(xcur)
    funcalls = 2

    if fpre == 0.0:
        return RootResult(xpre, 0.0, 0, funcalls, True)
    if fcur == 0.0:
        return RootResult(xcur, 0.0, 0, funcalls, True)
    if _same_sign(fpre, fcur):
        raise ValueError(
            "Function values at bracket endpoints must have opposite signs"
        )

    xblk = 0.0
    fblk = 0.0
    spre = 0.0
    scur = 0.0

    for iteration in range(1, max_iter + 1):
        if fpre != 0.0 and fcur != 0.0 and not _same_sign(fpre, fcur):
            xblk = xpre
            fblk = fpre
            spre = xcur - xpre
            scur = spre

        if abs(fblk) < abs(fcur):
            xpre, xcur, xblk = xcur, xblk, xcur
            fpre, fcur, fblk = fcur, fblk, fcur

        delta = 0.5 * (xtol + rtol * abs(xcur))
        sbis = 0.5 * (xblk - xcur)
        if fcur == 0.0 or abs(sbis) < delta:
            return RootResult(xcur, fcur, iteration, funcalls, True)

        spre, scur = _select_step(
            xpre, xcur, xblk, fpre, fcur, fblk, spre, scur, sbis, delta
        )
        xpre = xcur
        fpre = fcur
        xcur += scur if abs(scur) > delta else (delta if sbis > 0.0 else -delta)
        fcur = func(xcur)
        funcalls += 1

    return RootResult(xcur, fcur, max_iter, funcalls, False)
