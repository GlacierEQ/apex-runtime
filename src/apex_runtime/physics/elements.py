from __future__ import annotations

import math
from dataclasses import dataclass

from apex_runtime.algorithms.roots import brentq

EARTH_MU_KM3_S2 = 398600.4418
TWO_PI = 2.0 * math.pi

Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class OrbitalElements:
    p: float
    ecc: float
    inc: float
    raan: float
    argp: float
    nu: float

    @property
    def semi_major_axis(self) -> float:
        denom = 1.0 - self.ecc * self.ecc
        if abs(denom) < 1e-12:
            return math.inf
        return self.p / denom


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(v: Vec3) -> float:
    return math.sqrt(_dot(v, v))


def _ensure_finite_vec3(vec: Vec3, name: str) -> None:
    if not all(math.isfinite(x) for x in vec):
        raise ValueError(f"Vector '{name}' must contain finite components")


def eccentric_to_true_anomaly(ecc_anomaly: float, ecc: float) -> float:
    beta = ecc / (1.0 + math.sqrt(max(0.0, 1.0 - ecc * ecc)))
    return ecc_anomaly + 2.0 * math.atan2(
        beta * math.sin(ecc_anomaly), 1.0 - beta * math.cos(ecc_anomaly)
    )


def hyperbolic_to_true_anomaly(hyp_anomaly: float, ecc: float) -> float:
    return 2.0 * math.atan(
        math.sqrt((ecc + 1.0) / (ecc - 1.0)) * math.tanh(0.5 * hyp_anomaly)
    )


def solve_kepler_elliptic(
    mean_anomaly: float,
    ecc: float,
    tol: float = 1e-13,
) -> float:
    """Solve Kepler's equation M = E - e * sin(E) for elliptic orbits (0 <= e < 1)."""
    if not (math.isfinite(mean_anomaly) and math.isfinite(ecc)) or not (
        0.0 <= ecc < 1.0
    ):
        raise ValueError("Elliptic Kepler solver requires finite M and 0 <= ecc < 1")
    m_wrapped = (mean_anomaly + math.pi) % TWO_PI - math.pi
    if m_wrapped == 0.0 or ecc == 0.0:
        return m_wrapped
    res = brentq(
        lambda e_val: e_val - ecc * math.sin(e_val) - m_wrapped,
        -math.pi,
        math.pi,
        xtol=tol,
        rtol=tol,
    )
    return res.root


def _resolve_general_angles(
    r: Vec3,
    h: Vec3,
    n: Vec3,
    e_vec: Vec3,
) -> tuple[float, float, float]:
    h_norm = _norm(h)
    nu = math.atan2(_dot(h, _cross(e_vec, r)) / h_norm, _dot(r, e_vec))
    raan = math.atan2(n[1], n[0]) % TWO_PI
    px = _dot(r, n)
    py = _dot(r, _cross(h, n)) / h_norm
    argp = (math.atan2(py, px) - nu) % TWO_PI
    return raan, argp, nu


def _resolve_equatorial_angles(
    r: Vec3,
    h: Vec3,
    e_vec: Vec3,
    circular: bool,
    retrograde: bool,
) -> tuple[float, float, float]:
    h_norm = _norm(h)
    sign_y = -1.0 if retrograde else 1.0
    if circular:
        return 0.0, 0.0, math.atan2(sign_y * r[1], r[0]) % TWO_PI
    argp = math.atan2(sign_y * e_vec[1], e_vec[0]) % TWO_PI
    nu = math.atan2(_dot(h, _cross(e_vec, r)) / h_norm, _dot(r, e_vec))
    return 0.0, argp, nu


def rv2coe(
    mu: float,
    r: Vec3,
    v: Vec3,
    tol: float = 1e-8,
) -> OrbitalElements:
    """Convert Cartesian (r, v) to classical orbital elements (adapted from poliastro, MIT)."""
    if not math.isfinite(mu) or mu <= 0.0:
        raise ValueError("Gravitational parameter mu must be finite and positive")
    _ensure_finite_vec3(r, "r")
    _ensure_finite_vec3(v, "v")

    h = _cross(r, v)
    h_norm = _norm(h)
    if h_norm == 0.0:
        raise ValueError("Degenerate rectilinear trajectory with zero angular momentum")

    n = _cross((0.0, 0.0, 1.0), h)
    r_norm = _norm(r)
    v_sq = _dot(v, v)
    rv_dot = _dot(r, v)
    e_factor = v_sq - mu / r_norm
    e_vec: Vec3 = (
        (e_factor * r[0] - rv_dot * v[0]) / mu,
        (e_factor * r[1] - rv_dot * v[1]) / mu,
        (e_factor * r[2] - rv_dot * v[2]) / mu,
    )
    ecc = _norm(e_vec)
    p = _dot(h, h) / mu
    cos_inc = max(-1.0, min(1.0, h[2] / h_norm))
    inc = math.acos(cos_inc)

    circular = ecc < tol
    prograde_eq = abs(inc) < tol
    retrograde_eq = abs(inc - math.pi) < tol

    if prograde_eq or retrograde_eq:
        raan, argp, nu = _resolve_equatorial_angles(
            r, h, e_vec, circular, retrograde_eq
        )
    elif circular:
        raan = math.atan2(n[1], n[0]) % TWO_PI
        argp = 0.0
        nu = math.atan2(_dot(r, _cross(h, n)) / h_norm, _dot(r, n))
    else:
        raan, argp, nu = _resolve_general_angles(r, h, n, e_vec)

    nu = (nu + math.pi) % TWO_PI - math.pi
    return OrbitalElements(p=p, ecc=ecc, inc=inc, raan=raan, argp=argp, nu=nu)


def coe2rv(
    mu: float,
    p: float,
    ecc: float,
    inc: float,
    raan: float,
    argp: float,
    nu: float,
) -> tuple[Vec3, Vec3]:
    """Convert classical orbital elements to Cartesian (r, v) (adapted from poliastro, MIT)."""
    params = (mu, p, ecc, inc, raan, argp, nu)
    if not all(math.isfinite(val) for val in params):
        raise ValueError("Orbital elements and mu must all be finite")
    if mu <= 0.0 or p <= 0.0:
        raise ValueError(
            "Gravitational parameter mu and semi-latus rectum p must be positive"
        )
    if ecc < 0.0:
        raise ValueError("Eccentricity must be non-negative")

    cos_nu = math.cos(nu)
    sin_nu = math.sin(nu)
    denom = 1.0 + ecc * cos_nu
    if denom <= 0.0:
        raise ValueError(
            "True anomaly lies on or beyond hyperbolic/parabolic asymptote"
        )
    r_mag = p / denom
    v_scale = math.sqrt(mu / p)

    r_pqw: Vec3 = (r_mag * cos_nu, r_mag * sin_nu, 0.0)
    v_pqw: Vec3 = (-v_scale * sin_nu, v_scale * (ecc + cos_nu), 0.0)

    c_o, s_o = math.cos(raan), math.sin(raan)
    c_w, s_w = math.cos(argp), math.sin(argp)
    c_i, s_i = math.cos(inc), math.sin(inc)

    m00 = c_o * c_w - s_o * s_w * c_i
    m01 = -c_o * s_w - s_o * c_w * c_i
    m10 = s_o * c_w + c_o * s_w * c_i
    m11 = -s_o * s_w + c_o * c_w * c_i
    m20 = s_w * s_i
    m21 = c_w * s_i

    r_ijk: Vec3 = (
        m00 * r_pqw[0] + m01 * r_pqw[1],
        m10 * r_pqw[0] + m11 * r_pqw[1],
        m20 * r_pqw[0] + m21 * r_pqw[1],
    )
    v_ijk: Vec3 = (
        m00 * v_pqw[0] + m01 * v_pqw[1],
        m10 * v_pqw[0] + m11 * v_pqw[1],
        m20 * v_pqw[0] + m21 * v_pqw[1],
    )
    return r_ijk, v_ijk
