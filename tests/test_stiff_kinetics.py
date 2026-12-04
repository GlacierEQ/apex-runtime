from __future__ import annotations

import math

import pytest


def test_rosenbrock23_linear_stiff_decay_beats_explicit_step_count() -> None:
    from apex_runtime.chemistry.stiff_kinetics import solve_stiff_rosenbrock23
    from apex_runtime.physics.ode import solve_ivp_rk45

    lam = 1e4
    sol = solve_stiff_rosenbrock23(
        rhs=lambda _t, y: [-lam * y[0]],
        t_span=(0.0, 1.0),
        y0=[1.0],
        rtol=1e-5,
        atol=1e-8,
    )
    rk_sol = solve_ivp_rk45(
        lambda _t, y: [-lam * y[0]],
        (0.0, 1.0),
        [1.0],
        rtol=1e-5,
        atol=1e-8,
        max_steps=5000,
    )
    assert sol.success
    assert abs(sol.y[-1][0]) < 1e-6
    assert sol.nfev < 1000
    assert sol.nfev * 10 < rk_sol.nfev


def test_rosenbrock23_stiff_consecutive_reaction_exact_solution_and_mass_balance() -> (
    None
):
    from apex_runtime.chemistry.stiff_kinetics import solve_stiff_rosenbrock23

    k1 = 1.0
    k2 = 1e4

    def rhs(_t: float, y: list[float]) -> list[float]:
        a, b, _c = y
        return [-k1 * a, k1 * a - k2 * b, k2 * b]

    t_end = 2.0
    sol = solve_stiff_rosenbrock23(
        rhs, (0.0, t_end), [1.0, 0.0, 0.0], rtol=1e-6, atol=1e-9
    )
    assert sol.success

    a_exact = math.exp(-k1 * t_end)
    b_exact = (k1 / (k2 - k1)) * (math.exp(-k1 * t_end) - math.exp(-k2 * t_end))
    c_exact = 1.0 - a_exact - b_exact

    a_num, b_num, c_num = sol.y[-1]
    assert a_num == pytest.approx(a_exact, rel=1e-4)
    assert b_num == pytest.approx(b_exact, abs=1e-5)
    assert c_num == pytest.approx(c_exact, rel=1e-4)
    for state in sol.y:
        assert sum(state) == pytest.approx(1.0, abs=1e-10)


def test_robertson_stiff_chemical_benchmark_mass_conservation_and_reference() -> None:
    from apex_runtime.chemistry.stiff_kinetics import solve_stiff_rosenbrock23

    def robertson(_t: float, y: list[float]) -> list[float]:
        y1, y2, y3 = y
        dy1 = -0.04 * y1 + 1e4 * y2 * y3
        dy2 = 0.04 * y1 - 1e4 * y2 * y3 - 3e7 * y2 * y2
        dy3 = 3e7 * y2 * y2
        return [dy1, dy2, dy3]

    sol = solve_stiff_rosenbrock23(
        robertson,
        (0.0, 40.0),
        [1.0, 0.0, 0.0],
        rtol=1e-5,
        atol=1e-10,
        max_steps=5000,
    )
    assert sol.success
    y1, y2, y3 = sol.y[-1]
    assert y1 + y2 + y3 == pytest.approx(1.0, abs=1e-10)
    assert y1 == pytest.approx(0.715827, rel=2e-3)
    assert y2 == pytest.approx(9.1855e-6, rel=2e-2)
    assert y3 == pytest.approx(0.284164, rel=2e-3)


def test_stiff_kinetics_rejects_invalid_inputs() -> None:
    from apex_runtime.chemistry.stiff_kinetics import solve_stiff_rosenbrock23

    with pytest.raises(ValueError):
        solve_stiff_rosenbrock23(lambda _t, y: y, (1.0, 0.0), [1.0])
    with pytest.raises(ValueError):
        solve_stiff_rosenbrock23(lambda _t, y: y, (0.0, 1.0), [])
    with pytest.raises(ValueError):
        solve_stiff_rosenbrock23(lambda _t, y: y, (0.0, 1.0), [float("nan")])
    with pytest.raises(ValueError):
        solve_stiff_rosenbrock23(lambda _t, y: y, (0.0, 1.0), [1.0], rtol=0.0)
    with pytest.raises(ValueError):
        solve_stiff_rosenbrock23(lambda _t, y: y, (False, True), [1.0])
    with pytest.raises(ValueError):
        solve_stiff_rosenbrock23(lambda _t, y: y, (0.0, 1.0), [True])
    with pytest.raises(ValueError):
        solve_stiff_rosenbrock23(
            lambda _t, y: y,
            (0.0, 1.0),
            [1.0],
            jacobian=lambda _t, _y: [[1.0, 2.0]],
        )


def test_stiff_kinetics_exact_single_step_termination() -> None:
    from apex_runtime.chemistry.stiff_kinetics import solve_stiff_rosenbrock23

    sol = solve_stiff_rosenbrock23(
        lambda _t, _y: [1.0],
        (0.0, 1.0),
        [1.0],
        rtol=1.0,
        atol=1.0,
        max_steps=1,
    )
    assert sol.success is True
    assert sol.message == "converged"
    assert sol.t[-1] == pytest.approx(1.0, abs=1e-12)
    assert sol.y[-1][0] == pytest.approx(2.0, abs=1e-12)
