from __future__ import annotations

import math
import unittest

from apex_runtime.algorithms.linalg import (
    cholesky_decompose,
    lu_solve,
    qr_least_squares,
)
from apex_runtime.algorithms.roots import brentq
from apex_runtime.chemistry.nasa7 import (
    GRI30_SPECIES,
    adiabatic_flame_temperature,
    reaction_thermo_nasa7,
)
from apex_runtime.chemistry.stoichiometry import balance_reaction
from apex_runtime.physics.elements import (
    EARTH_MU_KM3_S2,
    coe2rv,
    rv2coe,
    solve_kepler_elliptic,
)
from apex_runtime.physics.ode import solve_ivp_rk45


class TestBattleHardenedAlgorithms(unittest.TestCase):
    def test_brentq_cubic_and_transcendental_roots(self) -> None:
        res_cubic = brentq(lambda x: x**3 - x - 2.0, 1.0, 2.0, xtol=1e-12, rtol=1e-12)
        self.assertTrue(res_cubic.converged)
        self.assertAlmostEqual(res_cubic.root, 1.5213797068045676, places=11)
        self.assertLess(res_cubic.iterations, 25)

        res_cos = brentq(lambda x: math.cos(x) - x, 0.0, 1.0, xtol=1e-12, rtol=1e-12)
        self.assertTrue(res_cos.converged)
        self.assertAlmostEqual(res_cos.root, 0.7390851332151607, places=11)

    def test_brentq_rejects_same_sign_bracket(self) -> None:
        with self.assertRaises(ValueError):
            brentq(lambda x: x**2 + 1.0, -2.0, 2.0)

    def test_brentq_handles_exact_endpoint_root(self) -> None:
        res = brentq(lambda x: x - 3.0, 3.0, 5.0)
        self.assertTrue(res.converged)
        self.assertEqual(res.root, 3.0)

    def test_lu_solve_exact_system_and_singular_guard(self) -> None:
        matrix = [
            [2.0, 1.0, -1.0],
            [-3.0, -1.0, 2.0],
            [-2.0, 1.0, 2.0],
        ]
        rhs = [8.0, -11.0, -3.0]
        sol = lu_solve(matrix, rhs)
        expected = [2.0, 3.0, -1.0]
        for got, exp in zip(sol, expected, strict=True):
            self.assertAlmostEqual(got, exp, places=11)

        with self.assertRaises(ValueError):
            lu_solve([[1.0, 2.0], [2.0, 4.0]], [3.0, 6.0])

    def test_qr_least_squares_overdetermined_fit(self) -> None:
        design = [[1.0, 0.0], [1.0, 1.0], [1.0, 2.0], [1.0, 3.0]]
        obs = [1.0, 3.0, 5.0, 7.0]
        beta = qr_least_squares(design, obs)
        self.assertAlmostEqual(beta[0], 1.0, places=11)
        self.assertAlmostEqual(beta[1], 2.0, places=11)

    def test_cholesky_spd_reconstruction_and_non_spd_guard(self) -> None:
        spd = [
            [4.0, 12.0, -16.0],
            [12.0, 37.0, -43.0],
            [-16.0, -43.0, 98.0],
        ]
        lower = cholesky_decompose(spd)
        n = len(spd)
        for i in range(n):
            for j in range(n):
                prod = sum(lower[i][k] * lower[j][k] for k in range(n))
                self.assertAlmostEqual(prod, spd[i][j], places=10)

        with self.assertRaises(ValueError):
            cholesky_decompose([[1.0, 2.0], [2.0, 1.0]])

        with self.assertRaises(ValueError):
            cholesky_decompose([[float("nan")]])

        with self.assertRaises(ValueError):
            lu_solve([[float("nan")]], [1.0])


class TestBattleHardenedPhysics(unittest.TestCase):
    def test_rk45_exponential_and_harmonic_oscillator(self) -> None:
        exp_sol = solve_ivp_rk45(
            lambda _t, y: [-0.5 * y[0]],
            t_span=(0.0, 4.0),
            y0=[2.0],
            rtol=1e-9,
            atol=1e-11,
        )
        self.assertTrue(exp_sol.success)
        self.assertAlmostEqual(exp_sol.y[-1][0], 2.0 * math.exp(-2.0), places=7)

        osc_sol = solve_ivp_rk45(
            lambda _t, y: [y[1], -y[0]],
            t_span=(0.0, 2.0 * math.pi),
            y0=[1.0, 0.0],
            rtol=1e-9,
            atol=1e-11,
        )
        self.assertTrue(osc_sol.success)
        self.assertAlmostEqual(osc_sol.y[-1][0], 1.0, places=7)
        self.assertAlmostEqual(osc_sol.y[-1][1], 0.0, places=7)

    def test_curtis_exercise_4_3_rv2coe_and_roundtrip(self) -> None:
        r_vec = (-6045.0, -3490.0, 2500.0)
        v_vec = (-3.457, 6.618, 2.533)
        coe = rv2coe(EARTH_MU_KM3_S2, r_vec, v_vec)

        self.assertAlmostEqual(coe.p, 8530.47436396927, places=4)
        self.assertAlmostEqual(coe.ecc, 0.17121118195416898, places=6)
        self.assertAlmostEqual(math.degrees(coe.inc), 153.2492285182475, places=4)
        self.assertAlmostEqual(math.degrees(coe.raan), 255.27928533439618, places=4)
        self.assertAlmostEqual(math.degrees(coe.argp), 20.068139973005362, places=4)
        self.assertAlmostEqual(math.degrees(coe.nu), 28.445804984192122, places=4)

        r_back, v_back = coe2rv(
            EARTH_MU_KM3_S2,
            coe.p,
            coe.ecc,
            coe.inc,
            coe.raan,
            coe.argp,
            coe.nu,
        )
        for a, b in zip(r_vec, r_back, strict=True):
            self.assertAlmostEqual(a, b, places=7)
        for a, b in zip(v_vec, v_back, strict=True):
            self.assertAlmostEqual(a, b, places=9)

    def test_kepler_equation_high_eccentricity(self) -> None:
        ecc = 0.85
        mean_anomaly = 1.2345
        ecc_anomaly = solve_kepler_elliptic(mean_anomaly, ecc)
        residual = ecc_anomaly - ecc * math.sin(ecc_anomaly) - mean_anomaly
        self.assertLess(abs(residual), 1e-12)

        near_periapsis = solve_kepler_elliptic(5e-14, 0.999, tol=1e-13)
        self.assertAlmostEqual(near_periapsis, 5e-11, delta=1e-12)

    def test_retrograde_equatorial_parabolic_and_hyperbolic_guards(self) -> None:
        retro_cases = [
            ((7000.0, 1000.0, 0.0), (1.0, -7.5, 0.0)),
            ((0.0, -7000.0, 0.0), (-math.sqrt(EARTH_MU_KM3_S2 / 7000.0), 0.0, 0.0)),
        ]
        for r_in, v_in in retro_cases:
            coe = rv2coe(EARTH_MU_KM3_S2, r_in, v_in)
            self.assertAlmostEqual(coe.inc, math.pi, places=6)
            r_out, v_out = coe2rv(
                EARTH_MU_KM3_S2, coe.p, coe.ecc, coe.inc, coe.raan, coe.argp, coe.nu
            )
            for a, b in zip(r_in, r_out, strict=True):
                self.assertAlmostEqual(a, b, places=6)
            for a, b in zip(v_in, v_out, strict=True):
                self.assertAlmostEqual(a, b, places=8)

        parabolic = rv2coe(1.0, (1.0, 0.0, 0.0), (0.0, 1.0, 1.0))
        self.assertAlmostEqual(parabolic.ecc, 1.0, places=9)
        self.assertTrue(math.isinf(parabolic.semi_major_axis))

        with self.assertRaises(ValueError):
            coe2rv(EARTH_MU_KM3_S2, 10000.0, 2.0, 0.0, 0.0, 0.0, math.pi)
        with self.assertRaises(ValueError):
            coe2rv(EARTH_MU_KM3_S2, 10000.0, -0.1, 0.0, 0.0, 0.0, 0.0)

    def test_rk45_exact_max_steps_and_invalid_max_step_guard(self) -> None:
        sol = solve_ivp_rk45(lambda _t, y: [-y[0]], (0.0, 1e-6), [1.0], max_steps=1)
        self.assertTrue(sol.success)
        with self.assertRaises(ValueError):
            solve_ivp_rk45(lambda _t, y: [-y[0]], (0.0, 1.0), [1.0], max_step=-0.1)


class TestBattleHardenedChemistry(unittest.TestCase):
    def test_nasa7_gri30_standard_enthalpies_298k(self) -> None:
        h2o = GRI30_SPECIES["H2O"].evaluate(298.15)
        co2 = GRI30_SPECIES["CO2"].evaluate(298.15)
        ch4 = GRI30_SPECIES["CH4"].evaluate(298.15)

        self.assertAlmostEqual(h2o.enthalpy_j_mol / 1000.0, -241.826, delta=0.15)
        self.assertAlmostEqual(co2.enthalpy_j_mol / 1000.0, -393.51, delta=0.15)
        self.assertAlmostEqual(ch4.enthalpy_j_mol / 1000.0, -74.60, delta=0.15)

    def test_nasa7_methane_combustion_enthalpy_and_flame_temperature(self) -> None:
        reactants = {"CH4": 1.0, "O2": 2.0}
        products = {"CO2": 1.0, "H2O": 2.0}
        rxn_298 = reaction_thermo_nasa7(reactants, products, 298.15)
        self.assertAlmostEqual(rxn_298.delta_h_j_mol / 1000.0, -802.3, delta=1.0)
        self.assertLess(rxn_298.delta_g_j_mol, -790000.0)

        t_ad = adiabatic_flame_temperature(
            reactants={"CH4": 1.0, "O2": 2.0, "N2": 7.52},
            products={"CO2": 1.0, "H2O": 2.0, "N2": 7.52},
            initial_temp_k=298.15,
        )
        self.assertGreater(t_ad, 2250.0)
        self.assertLess(t_ad, 2370.0)

    def test_ionic_redox_stoichiometry_mass_and_charge_conservation(self) -> None:
        permanganate = balance_reaction("MnO4- + Fe^2+ + H+ -> Mn^2+ + Fe^3+ + H2O")
        self.assertEqual(permanganate.reactant_coefficients, [1, 5, 8])
        self.assertEqual(permanganate.product_coefficients, [1, 5, 4])
        self.assertLess(permanganate.mass_conservation_delta, 1e-9)
        self.assertEqual(permanganate.charge_conservation_delta, 0)

        dichromate = balance_reaction("Cr2O7^2- + Fe^2+ + H+ -> Cr^3+ + Fe^3+ + H2O")
        self.assertEqual(dichromate.reactant_coefficients, [1, 6, 14])
        self.assertEqual(dichromate.product_coefficients, [2, 6, 7])
        self.assertEqual(dichromate.charge_conservation_delta, 0)

        chempy_classic = balance_reaction(
            "CuSCN + KIO3 + HCl -> CuSO4 + KCl + HCN + ICl + H2O"
        )
        self.assertEqual(chempy_classic.reactant_coefficients, [4, 7, 14])
        self.assertEqual(chempy_classic.product_coefficients, [4, 7, 4, 7, 5])

        with self.assertRaises(ValueError):
            balance_reaction("C + O2 -> CO + CO2", reject_underdetermined=True)
        with self.assertRaises(ValueError):
            balance_reaction("H2 + O2 + N2 -> H2O")
        with self.assertRaises(ValueError):
            balance_reaction("H2 + O2 -> H2O -> H2O2")

    def test_formula_parser_rejects_malformed_brackets_and_bare_charges(self) -> None:
        from apex_runtime.chemistry.elements import parse_formula, parse_species_formula

        for bad_formula in ("Fe(SO4", "(OH", "Fe(SO4]", "+", "-", "^2+", ""):
            with self.assertRaises(ValueError):
                parse_species_formula(bad_formula)
        with self.assertRaises(ValueError):
            parse_formula("Ca(OH")

    def test_nasa7_endothermic_and_empty_guards(self) -> None:
        t_endo = adiabatic_flame_temperature(
            reactants={"CO2": 1.0, "H2": 1.0},
            products={"CO": 1.0, "H2O": 1.0},
            initial_temp_k=1500.0,
        )
        self.assertLess(t_endo, 1500.0)
        self.assertGreater(t_endo, 500.0)
        with self.assertRaises(ValueError):
            adiabatic_flame_temperature({"CH4": 1.0}, {}, initial_temp_k=298.15)


if __name__ == "__main__":
    unittest.main()
