from __future__ import annotations

import unittest

from apex_runtime.chemistry.elements import calculate_molar_mass, parse_formula
from apex_runtime.chemistry.kinetics import (
    ArrheniusKinetics,
    ReversibleReactionKinetics,
)
from apex_runtime.chemistry.stoichiometry import balance_reaction
from apex_runtime.chemistry.thermodynamics import compute_reaction_thermodynamics


class TestRealChemistry(unittest.TestCase):
    def test_formula_parsing_and_molar_mass(self) -> None:
        comp_water = parse_formula("H2O")
        self.assertEqual(comp_water, {"H": 2, "O": 1})

        comp_complex = parse_formula("Ca(OH)2")
        self.assertEqual(comp_complex, {"Ca": 1, "O": 2, "H": 2})

        comp_sulfate = parse_formula("Fe2(SO4)3")
        self.assertEqual(comp_sulfate, {"Fe": 2, "S": 3, "O": 12})

        mass_water = calculate_molar_mass("H2O")
        self.assertAlmostEqual(mass_water, 2 * 1.008 + 15.999, places=3)

    def test_reaction_balancing_and_mass_conservation(self) -> None:
        eq1 = "C6H12O6 + O2 -> CO2 + H2O"
        balanced1 = balance_reaction(eq1)
        self.assertEqual(balanced1.reactant_coefficients, [1, 6])
        self.assertEqual(balanced1.product_coefficients, [6, 6])
        self.assertLess(balanced1.mass_conservation_delta, 1e-9)

        eq2 = "Fe + H2SO4 -> Fe2(SO4)3 + H2"
        balanced2 = balance_reaction(eq2)
        self.assertEqual(balanced2.reactant_coefficients, [2, 3])
        self.assertEqual(balanced2.product_coefficients, [1, 3])
        self.assertLess(balanced2.mass_conservation_delta, 1e-9)

        eq3 = "NH3 + O2 -> NO + H2O"
        balanced3 = balance_reaction(eq3)
        self.assertEqual(balanced3.reactant_coefficients, [4, 5])
        self.assertEqual(balanced3.product_coefficients, [4, 6])
        self.assertLess(balanced3.mass_conservation_delta, 1e-9)

    def test_reaction_thermodynamics(self) -> None:
        reactants = [(2, "H2"), (1, "O2")]
        products = [(2, "H2O")]
        thermo = compute_reaction_thermodynamics(
            reactants, products, temperature_kelvin=298.15
        )

        self.assertTrue(thermo.is_exothermic)
        self.assertTrue(thermo.is_spontaneous)
        self.assertAlmostEqual(thermo.delta_h_rxn, 2 * -241.82e3, places=0)
        self.assertGreater(thermo.equilibrium_constant, 1e50)

    def test_reversible_reaction_kinetics(self) -> None:
        fwd = ArrheniusKinetics(
            pre_exponential_factor=1e5, activation_energy_joules=30e3
        )
        rev = ArrheniusKinetics(
            pre_exponential_factor=1e4, activation_energy_joules=45e3
        )

        kinetics = ReversibleReactionKinetics(
            reactants=[(1, "A"), (1, "B")],
            products=[(1, "C")],
            forward_kinetics=fwd,
            reverse_kinetics=rev,
        )

        initial = {"A": 1.0, "B": 1.0, "C": 0.0}
        traj = kinetics.simulate(
            initial_concentrations=initial,
            temperature_kelvin=350.0,
            duration=1.0,
            dt=0.001,
        )

        final_c = traj.concentrations["C"][-1]
        self.assertGreater(final_c, 0.0)
        self.assertLess(final_c, 1.0)
        self.assertLess(traj.concentrations["A"][-1], 1.0)


if __name__ == "__main__":
    unittest.main()
