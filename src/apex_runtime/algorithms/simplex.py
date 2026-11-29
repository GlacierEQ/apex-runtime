from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class SimplexResult:
    is_optimal: bool
    is_unbounded: bool
    objective_value: float
    solution: list[float]
    shadow_prices: list[float]


class SimplexSolver:
    def __init__(self, tolerance: float = 1e-9, max_iterations: int = 1000) -> None:
        self.tolerance = tolerance
        self.max_iterations = max_iterations

    def solve(
        self,
        objective_coefficients: Sequence[float],
        constraint_matrix: Sequence[Sequence[float]],
        rhs_bounds: Sequence[float],
    ) -> SimplexResult:
        num_vars = len(objective_coefficients)
        num_constraints = len(constraint_matrix)
        tableau, basis = self._init_tableau(
            objective_coefficients, constraint_matrix, rhs_bounds
        )
        total_cols = num_vars + num_constraints

        for _ in range(self.max_iterations):
            pivot_col = self._find_pivot_col(tableau, total_cols)
            if pivot_col == -1:
                return self._extract_optimal(tableau, basis, num_vars, num_constraints)

            pivot_row = self._find_pivot_row(tableau, basis, pivot_col, num_constraints)
            if pivot_row == -1:
                return SimplexResult(
                    is_optimal=False,
                    is_unbounded=True,
                    objective_value=float("inf"),
                    solution=[],
                    shadow_prices=[],
                )

            self._pivot(tableau, pivot_row, pivot_col)
            basis[pivot_row] = pivot_col

        raise RuntimeError(
            f"Simplex solver did not converge within {self.max_iterations} iterations"
        )

    def _init_tableau(
        self,
        obj_coeffs: Sequence[float],
        constraints: Sequence[Sequence[float]],
        rhs: Sequence[float],
    ) -> tuple[list[list[float]], list[int]]:
        num_vars = len(obj_coeffs)
        num_constraints = len(constraints)
        if len(rhs) != num_constraints:
            raise ValueError("Constraint matrix rows must match RHS bounds length")

        tableau: list[list[float]] = []
        for i in range(num_constraints):
            if len(constraints[i]) != num_vars:
                raise ValueError("Constraint matrix cols must match objective length")
            slacks = [0.0] * num_constraints
            slacks[i] = 1.0
            bound = float(rhs[i])
            if bound < -self.tolerance:
                raise ValueError(
                    "Initial basic feasible solution requires non-negative RHS"
                )
            tableau.append([float(val) for val in constraints[i]] + slacks + [bound])

        tableau.append(
            [-float(c) for c in obj_coeffs] + [0.0] * num_constraints + [0.0]
        )
        basis = [num_vars + i for i in range(num_constraints)]
        return tableau, basis

    def _find_pivot_col(self, tableau: list[list[float]], total_cols: int) -> int:
        min_val = -self.tolerance
        pivot_col = -1
        for col in range(total_cols):
            if tableau[-1][col] < min_val:
                min_val = tableau[-1][col]
                pivot_col = col
                break
        return pivot_col

    def _find_pivot_row(
        self,
        tableau: list[list[float]],
        basis: list[int],
        pivot_col: int,
        num_constraints: int,
    ) -> int:
        pivot_row = -1
        min_ratio = float("inf")
        for row_idx in range(num_constraints):
            coeff = tableau[row_idx][pivot_col]
            if coeff > self.tolerance:
                ratio = tableau[row_idx][-1] / coeff
                if ratio < min_ratio - self.tolerance:
                    min_ratio = ratio
                    pivot_row = row_idx
                elif (
                    abs(ratio - min_ratio) <= self.tolerance
                    and pivot_row != -1
                    and basis[row_idx] < basis[pivot_row]
                ):
                    pivot_row = row_idx
        return pivot_row

    def _extract_optimal(
        self,
        tableau: list[list[float]],
        basis: list[int],
        num_vars: int,
        num_constraints: int,
    ) -> SimplexResult:
        solution = [0.0] * num_vars
        for i in range(num_constraints):
            var_idx = basis[i]
            if var_idx < num_vars:
                solution[var_idx] = tableau[i][-1]
        shadow_prices = [tableau[-1][num_vars + i] for i in range(num_constraints)]
        opt_val = tableau[-1][-1]
        return SimplexResult(
            is_optimal=True,
            is_unbounded=False,
            objective_value=opt_val,
            solution=solution,
            shadow_prices=shadow_prices,
        )

    def _pivot(
        self, tableau: list[list[float]], pivot_row: int, pivot_col: int
    ) -> None:
        pivot_val = tableau[pivot_row][pivot_col]
        num_cols = len(tableau[0])

        for col in range(num_cols):
            tableau[pivot_row][col] /= pivot_val

        for r in range(len(tableau)):
            if r != pivot_row:
                factor = tableau[r][pivot_col]
                if abs(factor) > self.tolerance:
                    for col in range(num_cols):
                        tableau[r][col] -= factor * tableau[pivot_row][col]
