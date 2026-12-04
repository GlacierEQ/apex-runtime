from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction

from .elements import calculate_molar_mass, parse_species_formula


@dataclass(frozen=True)
class BalancedReaction:
    raw_equation: str
    reactants: list[str]
    products: list[str]
    reactant_coefficients: list[int]
    product_coefficients: list[int]
    reactant_mass_sum: float
    product_mass_sum: float
    mass_conservation_delta: float
    charge_conservation_delta: int = 0

    def format_equation(self) -> str:
        r_terms = [
            f"{c if c > 1 else ''}{mol}"
            for c, mol in zip(self.reactant_coefficients, self.reactants, strict=True)
        ]
        p_terms = [
            f"{c if c > 1 else ''}{mol}"
            for c, mol in zip(self.product_coefficients, self.products, strict=True)
        ]
        return f"{' + '.join(r_terms)} -> {' + '.join(p_terms)}"


def balance_reaction(
    equation: str,
    reject_underdetermined: bool = False,
) -> BalancedReaction:
    reactants, products, matrix, charges, n_rows, n_species = _parse_species_and_matrix(
        equation
    )
    pivots = _gaussian_elimination(matrix, n_rows, n_species)
    final_coeffs = _solve_null_vector(
        matrix,
        pivots,
        n_species,
        equation,
        reject_underdetermined=reject_underdetermined,
    )

    n_reactants = len(reactants)
    reactant_coeffs = final_coeffs[:n_reactants]
    product_coeffs = final_coeffs[n_reactants:]

    r_mass = sum(
        c * calculate_molar_mass(m)
        for c, m in zip(reactant_coeffs, reactants, strict=True)
    )
    p_mass = sum(
        c * calculate_molar_mass(m)
        for c, m in zip(product_coeffs, products, strict=True)
    )
    r_charge = sum(
        c * q for c, q in zip(reactant_coeffs, charges[:n_reactants], strict=True)
    )
    p_charge = sum(
        c * q for c, q in zip(product_coeffs, charges[n_reactants:], strict=True)
    )

    return BalancedReaction(
        raw_equation=equation,
        reactants=reactants,
        products=products,
        reactant_coefficients=reactant_coeffs,
        product_coefficients=product_coeffs,
        reactant_mass_sum=r_mass,
        product_mass_sum=p_mass,
        mass_conservation_delta=abs(r_mass - p_mass),
        charge_conservation_delta=abs(r_charge - p_charge),
    )


def _split_species(side: str) -> list[str]:
    stripped = side.strip()
    if not stripped:
        return []
    tokens = re.split(r"\s+\+\s+|\+(?=[A-Z(\[])", stripped)
    return [tok.strip() for tok in tokens if tok.strip()]


def _parse_species_and_matrix(
    equation: str,
) -> tuple[list[str], list[str], list[list[Fraction]], list[int], int, int]:
    if "->" not in equation and "=" not in equation:
        raise ValueError("Chemical equation must contain '->' or '=' separator")

    sep = "->" if "->" in equation else "="
    parts = equation.split(sep)
    if len(parts) != 2:
        raise ValueError(
            "Chemical equation must contain exactly one reaction separator"
        )
    reactants = _split_species(parts[0])
    products = _split_species(parts[1])
    if not reactants or not products:
        raise ValueError(
            "Chemical equation must contain at least one reactant and one product"
        )

    all_species = reactants + products
    n_species = len(all_species)
    n_reactants = len(reactants)

    all_elements: set[str] = set()
    compositions: list[dict[str, int]] = []
    charges: list[int] = []
    for species in all_species:
        comp, charge = parse_species_formula(species)
        compositions.append(comp)
        charges.append(charge)
        all_elements.update(comp.keys())

    sorted_elements = sorted(all_elements)
    matrix: list[list[Fraction]] = []
    for elem in sorted_elements:
        row: list[Fraction] = []
        for idx in range(n_species):
            coeff = compositions[idx].get(elem, 0)
            if idx >= n_reactants:
                coeff = -coeff
            row.append(Fraction(coeff, 1))
        matrix.append(row)

    if any(q != 0 for q in charges):
        charge_row = [
            Fraction(charges[idx] if idx < n_reactants else -charges[idx], 1)
            for idx in range(n_species)
        ]
        matrix.append(charge_row)

    return reactants, products, matrix, charges, len(matrix), n_species


def _gaussian_elimination(
    matrix: list[list[Fraction]],
    n_rows: int,
    n_cols: int,
) -> list[int]:
    r = 0
    pivots: list[int] = []
    for col in range(n_cols):
        pivot_row = -1
        for row_idx in range(r, n_rows):
            if matrix[row_idx][col] != 0:
                pivot_row = row_idx
                break
        if pivot_row == -1:
            continue

        matrix[r], matrix[pivot_row] = matrix[pivot_row], matrix[r]
        pivot_val = matrix[r][col]
        for c in range(col, n_cols):
            matrix[r][c] /= pivot_val

        for row_idx in range(n_rows):
            if row_idx != r and matrix[row_idx][col] != 0:
                factor = matrix[row_idx][col]
                for c in range(col, n_cols):
                    matrix[row_idx][c] -= factor * matrix[r][c]

        pivots.append(col)
        r += 1
        if r >= n_rows:
            break

    return pivots


def _scale_null_vector(null_vector: list[Fraction], equation: str) -> list[int]:
    all_positive = all(v > 0 for v in null_vector)
    all_negative = all(v < 0 for v in null_vector)
    if not (all_positive or all_negative):
        raise ValueError(
            f"Inconsistent or degenerate reaction stoichiometry (zero or mixed-sign coefficients): {equation}"
        )
    oriented = [-v for v in null_vector] if all_negative else null_vector
    lcm_denom = 1
    for v in oriented:
        lcm_denom = math.lcm(lcm_denom, v.denominator)
    int_coefficients = [int(v * lcm_denom) for v in oriented]
    gcd_all = math.gcd(*int_coefficients)
    return [c // gcd_all for c in int_coefficients]


def _solve_null_vector(
    matrix: list[list[Fraction]],
    pivots: list[int],
    n_species: int,
    equation: str,
    reject_underdetermined: bool = False,
) -> list[int]:
    free_vars = [c for c in range(n_species) if c not in pivots]
    if not free_vars:
        raise ValueError(f"No non-trivial solution found for equation: {equation}")
    if reject_underdetermined and len(free_vars) > 1:
        raise ValueError(
            f"Underdetermined reaction system ({len(free_vars)} free variables): {equation}"
        )

    free_col = free_vars[-1]
    null_vector = [Fraction(0, 1)] * n_species
    null_vector[free_col] = Fraction(1, 1)
    for i, p_col in enumerate(pivots):
        null_vector[p_col] = -matrix[i][free_col]
    return _scale_null_vector(null_vector, equation)
