from __future__ import annotations

import math
from dataclasses import dataclass

EARTH_EQUATORIAL_RADIUS_KM: float = 6378.137
EARTH_J2: float = 1.08262668e-3

Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class HohmannTransferResult:
    r1: float
    r2: float
    a_transfer: float
    delta_v1: float
    delta_v2: float
    total_delta_v: float
    tof: float


@dataclass(frozen=True)
class BiEllipticTransferResult:
    r1: float
    r2: float
    r_b: float
    delta_v1: float
    delta_v2: float
    delta_v3: float
    total_delta_v: float
    tof: float


@dataclass(frozen=True)
class J2SecularRates:
    mean_motion: float
    raan_dot: float
    argp_dot: float
    mean_anomaly_dot: float


@dataclass(frozen=True)
class LambertSolution:
    v1: Vec3
    v2: Vec3
    psi: float
    iterations: int


def _require_finite(name: str, value: float) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"{name} must be a finite real number")
    return float(value)


def _require_positive(name: str, value: float) -> float:
    val = _require_finite(name, value)
    if val <= 0.0:
        raise ValueError(f"{name} must be finite and positive")
    return val


def _require_vec3(name: str, vec: Vec3) -> Vec3:
    if len(vec) != 3:
        raise ValueError(f"{name} must have length 3")
    return (
        _require_finite(f"{name}[0]", vec[0]),
        _require_finite(f"{name}[1]", vec[1]),
        _require_finite(f"{name}[2]", vec[2]),
    )


def _norm3(v: Vec3) -> float:
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def _dot3(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def stumpff_c2(psi: float) -> float:
    """Stumpff function c2(psi) for universal-variable two-body mechanics."""
    val = _require_finite("psi", psi)
    if val > 1e-6:
        s = math.sqrt(val)
        return (1.0 - math.cos(s)) / val
    if val < -1e-6:
        s = math.sqrt(-val)
        return (math.cosh(s) - 1.0) / (-val)
    return 0.5 - val / 24.0 + (val * val) / 720.0 - (val * val * val) / 40320.0


def stumpff_c3(psi: float) -> float:
    """Stumpff function c3(psi) for universal-variable two-body mechanics."""
    val = _require_finite("psi", psi)
    if val > 1e-6:
        s = math.sqrt(val)
        return (s - math.sin(s)) / (s * s * s)
    if val < -1e-6:
        s = math.sqrt(-val)
        return (math.sinh(s) - s) / (s * s * s)
    return 1.0 / 6.0 - val / 120.0 + (val * val) / 5040.0 - (val * val * val) / 362880.0


def hohmann_transfer(mu: float, r1: float, r2: float) -> HohmannTransferResult:
    """Coplanar two-impulse Hohmann transfer between circular orbits (poliastro MIT)."""
    mu_v = _require_positive("mu", mu)
    r1_v = _require_positive("r1", r1)
    r2_v = _require_positive("r2", r2)

    a_trans = 0.5 * (r1_v + r2_v)
    v_circ1 = math.sqrt(mu_v / r1_v)
    v_circ2 = math.sqrt(mu_v / r2_v)
    v_trans1 = math.sqrt(mu_v * (2.0 / r1_v - 1.0 / a_trans))
    v_trans2 = math.sqrt(mu_v * (2.0 / r2_v - 1.0 / a_trans))

    dv1 = abs(v_trans1 - v_circ1)
    dv2 = abs(v_circ2 - v_trans2)
    tof = math.pi * math.sqrt((a_trans**3) / mu_v)
    return HohmannTransferResult(
        r1=r1_v,
        r2=r2_v,
        a_transfer=a_trans,
        delta_v1=dv1,
        delta_v2=dv2,
        total_delta_v=dv1 + dv2,
        tof=tof,
    )


def bielliptic_transfer(
    mu: float,
    r1: float,
    r2: float,
    r_b: float,
) -> BiEllipticTransferResult:
    """Coplanar three-impulse bi-elliptic transfer with intermediate apoapsis r_b."""
    mu_v = _require_positive("mu", mu)
    r1_v = _require_positive("r1", r1)
    r2_v = _require_positive("r2", r2)
    rb_v = _require_positive("r_b", r_b)
    if rb_v < max(r1_v, r2_v):
        raise ValueError("r_b must be at least max(r1, r2)")

    a1 = 0.5 * (r1_v + rb_v)
    a2 = 0.5 * (rb_v + r2_v)

    v_c1 = math.sqrt(mu_v / r1_v)
    v_c2 = math.sqrt(mu_v / r2_v)
    v_t1_p = math.sqrt(mu_v * (2.0 / r1_v - 1.0 / a1))
    v_t1_a = math.sqrt(mu_v * (2.0 / rb_v - 1.0 / a1))
    v_t2_a = math.sqrt(mu_v * (2.0 / rb_v - 1.0 / a2))
    v_t2_p = math.sqrt(mu_v * (2.0 / r2_v - 1.0 / a2))

    dv1 = abs(v_t1_p - v_c1)
    dv2 = abs(v_t2_a - v_t1_a)
    dv3 = abs(v_c2 - v_t2_p)
    tof = math.pi * (math.sqrt((a1**3) / mu_v) + math.sqrt((a2**3) / mu_v))
    return BiEllipticTransferResult(
        r1=r1_v,
        r2=r2_v,
        r_b=rb_v,
        delta_v1=dv1,
        delta_v2=dv2,
        delta_v3=dv3,
        total_delta_v=dv1 + dv2 + dv3,
        tof=tof,
    )


def j2_secular_rates(
    mu: float,
    semi_major_axis: float,
    eccentricity: float,
    inclination: float,
    body_radius: float = EARTH_EQUATORIAL_RADIUS_KM,
    j2: float = EARTH_J2,
) -> J2SecularRates:
    """First-order J2 secular drift rates (rad/s) for RAAN, argument of perigee, and M0."""
    mu_v = _require_positive("mu", mu)
    a_v = _require_positive("semi_major_axis", semi_major_axis)
    r_v = _require_positive("body_radius", body_radius)
    ecc_v = _require_finite("eccentricity", eccentricity)
    inc_v = _require_finite("inclination", inclination)
    j2_v = _require_finite("j2", j2)
    if not 0.0 <= ecc_v < 1.0:
        raise ValueError("eccentricity must satisfy 0 <= e < 1")

    one_minus_e2 = 1.0 - ecc_v * ecc_v
    p = a_v * one_minus_e2
    n = math.sqrt(mu_v / (a_v**3))
    factor = 0.75 * j2_v * ((r_v / p) ** 2) * n

    sin_i = math.sin(inc_v)
    sin2_i = sin_i * sin_i
    raan_dot = -2.0 * factor * math.cos(inc_v)
    argp_dot = factor * (4.0 - 5.0 * sin2_i)
    m0_dot = factor * math.sqrt(one_minus_e2) * (2.0 - 3.0 * sin2_i)
    return J2SecularRates(
        mean_motion=n,
        raan_dot=raan_dot,
        argp_dot=argp_dot,
        mean_anomaly_dot=m0_dot,
    )


def _lambert_direction_sign(r1: Vec3, r2: Vec3, prograde: bool) -> float:
    cross_z = r1[0] * r2[1] - r1[1] * r2[0]
    if prograde:
        return 1.0 if cross_z >= 0.0 else -1.0
    return 1.0 if cross_z < 0.0 else -1.0


def _lambert_y_and_tof(
    r_sum: float,
    a_param: float,
    sqrt_mu: float,
    psi: float,
) -> tuple[float, float]:
    c2 = stumpff_c2(psi)
    c3 = stumpff_c3(psi)
    y = r_sum + a_param * (psi * c3 - 1.0) / math.sqrt(c2)
    if y <= 0.0:
        return y, -1.0
    xi = math.sqrt(y / c2)
    tof_est = (xi * xi * xi * c3 + a_param * math.sqrt(y)) / sqrt_mu
    return y, tof_est


def _initial_lambert_bracket(
    r_sum: float,
    a_param: float,
    sqrt_mu: float,
    tof_target: float,
) -> tuple[float, float]:
    psi_low = -4.0 * math.pi * math.pi
    psi_up = 4.0 * math.pi * math.pi
    for _ in range(12):
        y_low, tof_low = _lambert_y_and_tof(r_sum, a_param, sqrt_mu, psi_low)
        if y_low <= 0.0 or tof_low <= tof_target:
            break
        if psi_low <= -2000.0:
            break
        psi_low *= 2.0
    return psi_low, psi_up


def _ensure_positive_y(
    r_sum: float,
    a_param: float,
    psi: float,
    psi_low: float,
    psi_up: float,
) -> tuple[float, float, float, float]:
    c2 = stumpff_c2(psi)
    c3 = stumpff_c3(psi)
    y = r_sum + a_param * (psi * c3 - 1.0) / math.sqrt(c2)
    guard = 0
    while y <= 0.0 and guard < 60:
        if a_param > 0.0:
            psi_low = psi
        else:
            psi_up = psi
        psi = 0.5 * (psi_low + psi_up)
        c2 = stumpff_c2(psi)
        c3 = stumpff_c3(psi)
        y = r_sum + a_param * (psi * c3 - 1.0) / math.sqrt(c2)
        guard += 1
    if y <= 0.0:
        raise ValueError("lambert solver could not find positive y(psi)")
    return psi, psi_low, psi_up, y


def lambert_vallado(
    mu: float,
    r1: Vec3,
    r2: Vec3,
    tof: float,
    prograde: bool = True,
    max_iter: int = 120,
    rtol: float = 1e-10,
) -> LambertSolution:
    """Zero-revolution Lambert boundary-value solver via Vallado universal variables.

    Adapted from poliastro/poliastro ``poliastro.core.iod.vallado`` (MIT License).
    """
    mu_v = _require_positive("mu", mu)
    tof_v = _require_positive("tof", tof)
    rtol_v = _require_positive("rtol", rtol)
    if isinstance(max_iter, bool) or not isinstance(max_iter, int) or max_iter <= 0:
        raise ValueError("max_iter must be a positive integer")
    r1_v = _require_vec3("r1", r1)
    r2_v = _require_vec3("r2", r2)

    norm_r1 = _norm3(r1_v)
    norm_r2 = _norm3(r2_v)
    if norm_r1 <= 0.0 or norm_r2 <= 0.0:
        raise ValueError("position vectors must be non-zero")

    cos_dnu = max(-1.0, min(1.0, _dot3(r1_v, r2_v) / (norm_r1 * norm_r2)))
    if 1.0 + cos_dnu <= 1e-12 or 1.0 - cos_dnu <= 1e-12:
        raise ValueError("collinear 0-degree or 180-degree transfer plane is undefined")

    tm = _lambert_direction_sign(r1_v, r2_v, prograde)
    a_param = tm * math.sqrt(norm_r1 * norm_r2 * (1.0 + cos_dnu))

    r_sum = norm_r1 + norm_r2
    sqrt_mu = math.sqrt(mu_v)
    psi_low, psi_up = _initial_lambert_bracket(r_sum, a_param, sqrt_mu, tof_v)
    psi = 0.0

    for iteration in range(1, max_iter + 1):
        psi, psi_low, psi_up, y = _ensure_positive_y(
            r_sum, a_param, psi, psi_low, psi_up
        )
        y, tof_est = _lambert_y_and_tof(r_sum, a_param, sqrt_mu, psi)
        rel_err = abs(tof_est - tof_v) / tof_v
        bracket_converged = (
            psi_up - psi_low <= 1e-13 * max(1.0, abs(psi)) and rel_err < 1e-6
        )
        if rel_err < rtol_v or bracket_converged:
            f = 1.0 - y / norm_r1
            g = a_param * math.sqrt(y / mu_v)
            g_dot = 1.0 - y / norm_r2
            v1 = (
                (r2_v[0] - f * r1_v[0]) / g,
                (r2_v[1] - f * r1_v[1]) / g,
                (r2_v[2] - f * r1_v[2]) / g,
            )
            v2 = (
                (g_dot * r2_v[0] - r1_v[0]) / g,
                (g_dot * r2_v[1] - r1_v[1]) / g,
                (g_dot * r2_v[2] - r1_v[2]) / g,
            )
            return LambertSolution(v1=v1, v2=v2, psi=psi, iterations=iteration)
        if tof_est <= tof_v:
            psi_low = psi
        else:
            psi_up = psi
        psi = 0.5 * (psi_low + psi_up)

    raise ValueError("lambert solver did not converge within max_iter")
