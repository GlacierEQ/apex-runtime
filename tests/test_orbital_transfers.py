from __future__ import annotations

import math

import pytest

from apex_runtime.physics.elements import EARTH_MU_KM3_S2, rv2coe


def test_hohmann_leo_to_geo_and_symmetry() -> None:
    from apex_runtime.physics.transfers import hohmann_transfer

    r_leo = 6678.0
    r_geo = 42164.0
    up = hohmann_transfer(EARTH_MU_KM3_S2, r_leo, r_geo)
    assert up.delta_v1 == pytest.approx(2.4258, rel=1e-3)
    assert up.delta_v2 == pytest.approx(1.4672, rel=1e-3)
    assert up.total_delta_v == pytest.approx(up.delta_v1 + up.delta_v2, rel=1e-12)
    assert up.tof == pytest.approx(18990.05, rel=1e-4)

    down = hohmann_transfer(EARTH_MU_KM3_S2, r_geo, r_leo)
    assert down.total_delta_v == pytest.approx(up.total_delta_v, rel=1e-12)
    assert down.tof == pytest.approx(up.tof, rel=1e-12)

    same = hohmann_transfer(EARTH_MU_KM3_S2, r_leo, r_leo)
    assert same.total_delta_v == pytest.approx(0.0, abs=1e-12)


def test_bielliptic_beats_hohmann_for_large_radius_ratio() -> None:
    from apex_runtime.physics.transfers import bielliptic_transfer, hohmann_transfer

    r1 = 7000.0
    r2 = 20.0 * r1
    r_b = 50.0 * r1
    hoh = hohmann_transfer(EARTH_MU_KM3_S2, r1, r2)
    bie = bielliptic_transfer(EARTH_MU_KM3_S2, r1, r2, r_b)
    assert bie.total_delta_v < hoh.total_delta_v
    assert bie.tof > hoh.tof

    degenerate = bielliptic_transfer(EARTH_MU_KM3_S2, r1, r2, r2)
    assert degenerate.total_delta_v == pytest.approx(hoh.total_delta_v, rel=1e-12)
    assert degenerate.delta_v3 == pytest.approx(0.0, abs=1e-12)
    half_period_r2 = math.pi * math.sqrt((r2**3) / EARTH_MU_KM3_S2)
    assert degenerate.tof == pytest.approx(hoh.tof + half_period_r2, rel=1e-12)


def test_j2_secular_rates_sso_and_molniya_critical_inclination() -> None:
    from apex_runtime.physics.transfers import (
        EARTH_EQUATORIAL_RADIUS_KM,
        EARTH_J2,
        j2_secular_rates,
    )

    sso = j2_secular_rates(
        mu=EARTH_MU_KM3_S2,
        semi_major_axis=EARTH_EQUATORIAL_RADIUS_KM + 800.0,
        eccentricity=0.0,
        inclination=math.radians(98.60),
        body_radius=EARTH_EQUATORIAL_RADIUS_KM,
        j2=EARTH_J2,
    )
    target_sso_rad_s = 2.0 * math.pi / (365.2422 * 86400.0)
    assert sso.raan_dot == pytest.approx(target_sso_rad_s, rel=0.02)

    crit_inc = math.asin(math.sqrt(4.0 / 5.0))
    molniya = j2_secular_rates(
        mu=EARTH_MU_KM3_S2,
        semi_major_axis=26554.0,
        eccentricity=0.72,
        inclination=crit_inc,
        body_radius=EARTH_EQUATORIAL_RADIUS_KM,
        j2=EARTH_J2,
    )
    assert abs(molniya.argp_dot) < 1e-12


def test_lambert_vallado_curtis_example_5_2_and_orbit_consistency() -> None:
    from apex_runtime.physics.transfers import lambert_vallado

    r1 = (5000.0, 10000.0, 2100.0)
    r2 = (-14600.0, 2500.0, 7000.0)
    tof = 3600.0
    sol = lambert_vallado(EARTH_MU_KM3_S2, r1, r2, tof, prograde=True)

    expected_v1 = (-5.99249503, 1.92536671, 3.24563805)
    expected_v2 = (-3.31245851, -4.19661901, -0.38528906)
    for got, exp in zip(sol.v1, expected_v1, strict=True):
        assert got == pytest.approx(exp, rel=1e-5)
    for got, exp in zip(sol.v2, expected_v2, strict=True):
        assert got == pytest.approx(exp, rel=1e-5)

    coe1 = rv2coe(EARTH_MU_KM3_S2, r1, sol.v1)
    coe2 = rv2coe(EARTH_MU_KM3_S2, r2, sol.v2)
    assert coe1.semi_major_axis == pytest.approx(coe2.semi_major_axis, rel=1e-8)
    assert coe1.ecc == pytest.approx(coe2.ecc, rel=1e-8)
    assert coe1.inc == pytest.approx(coe2.inc, rel=1e-8)
    assert coe1.raan == pytest.approx(coe2.raan, rel=1e-8)
    assert coe1.argp == pytest.approx(coe2.argp, rel=1e-8)


def test_transfers_reject_invalid_inputs() -> None:
    from apex_runtime.physics.transfers import (
        bielliptic_transfer,
        hohmann_transfer,
        j2_secular_rates,
        lambert_vallado,
    )

    with pytest.raises(ValueError):
        hohmann_transfer(-1.0, 7000.0, 42000.0)
    with pytest.raises(ValueError):
        hohmann_transfer(EARTH_MU_KM3_S2, 0.0, 42000.0)
    with pytest.raises(ValueError):
        bielliptic_transfer(EARTH_MU_KM3_S2, 7000.0, 42000.0, 10000.0)
    with pytest.raises(ValueError):
        j2_secular_rates(EARTH_MU_KM3_S2, 7000.0, 1.0, 0.5)
    with pytest.raises(ValueError):
        lambert_vallado(
            EARTH_MU_KM3_S2, (7000.0, 0.0, 0.0), (-7000.0, 0.0, 0.0), 1000.0
        )
    with pytest.raises(ValueError):
        lambert_vallado(EARTH_MU_KM3_S2, (7000.0, 0.0, 0.0), (7000.0, 0.0, 0.0), 1000.0)
    with pytest.raises(ValueError):
        lambert_vallado(
            EARTH_MU_KM3_S2, (True, 10000.0, 0.0), (0.0, 7000.0, 0.0), 1000.0
        )
    with pytest.raises(ValueError):
        j2_secular_rates(EARTH_MU_KM3_S2, 7000.0, False, 0.5)


def test_lambert_retrograde_hyperbolic_short_tof_converges() -> None:
    from apex_runtime.physics.transfers import lambert_vallado

    r1 = (5000.0, 10000.0, 2100.0)
    r2 = (-14600.0, 2500.0, 7000.0)
    for tof in (50.0, 200.0, 500.0, 1000.0):
        sol = lambert_vallado(EARTH_MU_KM3_S2, r1, r2, tof, prograde=False)
        coe1 = rv2coe(EARTH_MU_KM3_S2, r1, sol.v1)
        coe2 = rv2coe(EARTH_MU_KM3_S2, r2, sol.v2)
        assert coe1.semi_major_axis == pytest.approx(coe2.semi_major_axis, rel=1e-7)
        assert coe1.ecc == pytest.approx(coe2.ecc, rel=1e-7)

    sol_small = lambert_vallado(
        EARTH_MU_KM3_S2,
        (7000.0, 0.0, 0.0),
        (6999.0, 100.0, 0.0),
        3600.0,
        prograde=False,
    )
    c1 = rv2coe(EARTH_MU_KM3_S2, (7000.0, 0.0, 0.0), sol_small.v1)
    c2 = rv2coe(EARTH_MU_KM3_S2, (6999.0, 100.0, 0.0), sol_small.v2)
    assert c1.semi_major_axis == pytest.approx(c2.semi_major_axis, rel=1e-6)
    with pytest.raises(ValueError):
        lambert_vallado(EARTH_MU_KM3_S2, (7000.0, 0.0, 0.0), (0.0, 7000.0, 0.0), -10.0)
