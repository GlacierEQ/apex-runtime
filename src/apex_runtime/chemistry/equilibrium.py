from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from apex_runtime.algorithms.linalg import lu_solve
from apex_runtime.chemistry.elements import parse_formula
from apex_runtime.chemistry.nasa7 import GAS_CONSTANT_J_MOL_K, GRI30_SPECIES

STANDARD_PRESSURE_PA = 101325.0


@dataclass(frozen=True)
class EquilibriumResult:
    temperature_k: float
    pressure_pa: float
    species_moles: dict[str, float]
    mole_fractions: dict[str, float]
    total_moles: float
    gibbs_energy_j: float
    element_residual: float
    kkt_residual: float
    iterations: int


def _validate_scalar_params(
    species_names: Sequence[str],
    temperature_k: float,
    pressure_pa: float,
    max_iter: int,
    tol: float,
) -> None:
    if not species_names:
        raise ValueError("At least one chemical species is required")
    if len(set(species_names)) != len(species_names):
        raise ValueError("Duplicate species names are not permitted")
    if not math.isfinite(temperature_k) or temperature_k <= 0.0:
        raise ValueError("Temperature must be finite and positive")
    if not math.isfinite(pressure_pa) or pressure_pa <= 0.0:
        raise ValueError("Pressure must be finite and positive")
    if max_iter < 1 or tol <= 0.0 or not math.isfinite(tol):
        raise ValueError("max_iter must be >= 1 and tol must be finite and positive")


def _validate_equilibrium_inputs(
    species_names: Sequence[str],
    initial_moles: Mapping[str, float],
    temperature_k: float,
    pressure_pa: float,
    max_iter: int,
    tol: float,
) -> tuple[list[str], list[str], list[list[float]], list[float]]:
    _validate_scalar_params(species_names, temperature_k, pressure_pa, max_iter, tol)
    parsed = {sp: parse_formula(sp) for sp in species_names}
    elements = sorted({el for counts in parsed.values() for el in counts})
    matrix = [[float(parsed[sp].get(el, 0)) for sp in species_names] for el in elements]
    b_vec = [0.0] * len(elements)
    for sp, moles in initial_moles.items():
        if sp not in parsed:
            raise ValueError(f"Initial species '{sp}' is not in species_names")
        if not math.isfinite(moles) or moles < 0.0:
            raise ValueError(
                f"Initial moles for '{sp}' must be finite and non-negative"
            )
        for idx, el in enumerate(elements):
            b_vec[idx] += float(parsed[sp].get(el, 0)) * moles
    if sum(b_vec) <= 0.0:
        raise ValueError("Total elemental abundance must be strictly positive")
    return list(species_names), elements, matrix, b_vec


def _build_newton_system(
    matrix: list[list[float]],
    b_vec: list[float],
    n_vec: list[float],
    mu_vec: list[float],
) -> tuple[list[list[float]], list[float]]:
    n_elem = len(b_vec)
    n_sp = len(n_vec)
    dim = n_elem + 1
    lhs = [[0.0] * dim for _ in range(dim)]
    rhs = [0.0] * dim

    for k in range(n_elem):
        ak_n = sum(matrix[k][j] * n_vec[j] for j in range(n_sp))
        ak_n_mu = sum(matrix[k][j] * n_vec[j] * mu_vec[j] for j in range(n_sp))
        lhs[k][n_elem] = -ak_n
        lhs[n_elem][k] = -ak_n
        rhs[k] = (ak_n - b_vec[k]) - ak_n_mu
        for i in range(k, n_elem):
            val = sum(matrix[k][j] * matrix[i][j] * n_vec[j] for j in range(n_sp))
            lhs[k][i] = val
            lhs[i][k] = val

    rhs[n_elem] = sum(n_vec[j] * mu_vec[j] for j in range(n_sp))
    return lhs, rhs


def _step_damping(d_ln_n: Sequence[float]) -> float:
    max_step = max(abs(val) for val in d_ln_n)
    if max_step <= 2.0:
        return 1.0
    return 2.0 / max_step


def _residuals(
    matrix: list[list[float]],
    b_vec: list[float],
    n_vec: list[float],
    mu_vec: list[float],
    pi_vec: Sequence[float],
) -> tuple[float, float]:
    n_tot = sum(n_vec)
    elem_res = max(
        abs(sum(matrix[k][j] * n_vec[j] for j in range(len(n_vec))) - b_vec[k])
        for k in range(len(b_vec))
    )
    kkt_res = max(
        abs(mu_vec[j] + sum(matrix[k][j] * pi_vec[k] for k in range(len(b_vec))))
        for j in range(len(n_vec))
        if n_vec[j] > 1e-12 * n_tot
    )
    return elem_res, kkt_res


def minimize_gibbs_equilibrium(
    species_names: Sequence[str],
    initial_moles: Mapping[str, float],
    temperature_k: float,
    pressure_pa: float = STANDARD_PRESSURE_PA,
    *,
    max_iter: int = 200,
    tol: float = 1e-12,
) -> EquilibriumResult:
    """Ideal-gas chemical equilibrium via Gordon-McBride Gibbs free energy minimization."""
    species, _, matrix, b_vec = _validate_equilibrium_inputs(
        species_names, initial_moles, temperature_k, pressure_pa, max_iter, tol
    )
    rt = GAS_CONSTANT_J_MOL_K * temperature_k
    ln_p_ratio = math.log(pressure_pa / STANDARD_PRESSURE_PA)
    c_vec = [
        GRI30_SPECIES[sp].evaluate(temperature_k).gibbs_j_mol / rt + ln_p_ratio
        for sp in species
    ]

    init_scale = max(sum(initial_moles.values()), 1.0)
    n_vec = [max(initial_moles.get(sp, 0.0), 1e-3 * init_scale) for sp in species]
    n_elem = len(b_vec)

    for iteration in range(1, max_iter + 1):
        n_tot = sum(n_vec)
        mu_vec = [c_vec[j] + math.log(n_vec[j] / n_tot) for j in range(len(species))]
        lhs, rhs = _build_newton_system(matrix, b_vec, n_vec, mu_vec)
        sol = lu_solve(lhs, rhs)
        pi_vec = sol[:n_elem]
        d_ln_n_tot = sol[n_elem]
        d_ln_n = [
            d_ln_n_tot
            - sum(matrix[k][j] * pi_vec[k] for k in range(n_elem))
            - mu_vec[j]
            for j in range(len(species))
        ]
        lam = _step_damping(d_ln_n)
        n_vec = [
            max(1e-30, n_vec[j] * math.exp(lam * d_ln_n[j]))
            for j in range(len(species))
        ]
        n_tot = sum(n_vec)
        mu_next = [c_vec[j] + math.log(n_vec[j] / n_tot) for j in range(len(species))]
        elem_res, kkt_res = _residuals(matrix, b_vec, n_vec, mu_next, pi_vec)
        if elem_res < tol and kkt_res < tol:
            gibbs_j = rt * sum(n_vec[j] * mu_next[j] for j in range(len(species)))
            return EquilibriumResult(
                temperature_k=temperature_k,
                pressure_pa=pressure_pa,
                species_moles={sp: n_vec[j] for j, sp in enumerate(species)},
                mole_fractions={sp: n_vec[j] / n_tot for j, sp in enumerate(species)},
                total_moles=n_tot,
                gibbs_energy_j=gibbs_j,
                element_residual=elem_res,
                kkt_residual=kkt_res,
                iterations=iteration,
            )

    raise RuntimeError(
        f"Gibbs minimization failed to converge in {max_iter} iterations"
    )
