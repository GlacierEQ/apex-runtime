from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from .elements import calculate_molar_mass, parse_formula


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


def balance_reaction(equation: str) -> BalancedReaction:
    reactants, products, matrix, n_elements, n_species = _parse_species_and_matrix(
        equation
    )
    pivots = _gaussian_elimination(matrix, n_elements, n_species)
    final_coeffs = _solve_null_vector(matrix, pivots, n_species, equation)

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

    return BalancedReaction(
        raw_equation=equation,
        reactants=reactants,
        products=products,
        reactant_coefficients=reactant_coeffs,
        product_coefficients=product_coeffs,
        reactant_mass_sum=r_mass,
        product_mass_sum=p_mass,
        mass_conservation_delta=abs(r_mass - p_mass),
    )


def _parse_species_and_matrix(
    equation: str,
) -> tuple[list[str], list[str], list[list[Fraction]], int, int]:
    if "->" not in equation and "=" not in equation:
        raise ValueError("Chemical equation must contain '->' or '=' separator")

    sep = "->" if "->" in equation else "="
    parts = equation.split(sep)
    reactants = [r.strip() for r in parts[0].split("+") if r.strip()]
    products = [p.strip() for p in parts[1].split("+") if p.strip()]

    all_species = reactants + products
    n_species = len(all_species)
    n_reactants = len(reactants)

    all_elements: set[str] = set()
    compositions = [parse_formula(s) for s in all_species]
    for comp in compositions:
        all_elements.update(comp.keys())

    sorted_elements = sorted(all_elements)
    n_elements = len(sorted_elements)

    matrix: list[list[Fraction]] = []
    for elem in sorted_elements:
        row: list[Fraction] = []
        for idx in range(n_species):
            coeff = compositions[idx].get(elem, 0)
            if idx >= n_reactants:
                coeff = -coeff
            row.append(Fraction(coeff, 1))
        matrix.append(row)

    return reactants, products, matrix, n_elements, n_species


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


def _solve_null_vector(
    matrix: list[list[Fraction]],
    pivots: list[int],
    n_species: int,
    equation: str,
) -> list[int]:
    free_vars = [c for c in range(n_species) if c not in pivots]
    if not free_vars:
        raise ValueError(f"No non-trivial solution found for equation: {equation}")

    free_col = free_vars[-1]
    null_vector = [Fraction(0, 1)] * n_species
    null_vector[free_col] = Fraction(1, 1)

    for i, p_col in enumerate(pivots):
        null_vector[p_col] = -matrix[i][free_col]

    all_positive = all(v >= 0 for v in null_vector)
    all_negative = all(v <= 0 for v in null_vector)
    if not (all_positive or all_negative):
        raise ValueError(f"Inconsistent reaction stoichiometry for: {equation}")

    if all_negative:
        null_vector = [-v for v in null_vector]

    lcm_denom = 1
    for v in null_vector:
        lcm_denom = math.lcm(lcm_denom, v.denominator)

    int_coefficients = [int(v * lcm_denom) for v in null_vector]
    gcd_all = math.gcd(*int_coefficients)
    return [c // gcd_all for c in int_coefficients]
