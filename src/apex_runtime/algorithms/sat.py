from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class SATResult:
    satisfiable: bool
    assignment: dict[int, bool]


class DPLLSolver:
    def solve(self, clauses: Sequence[Sequence[int]]) -> SATResult:
        normalized = [set(c) for c in clauses]
        variables: set[int] = set()
        for clause in normalized:
            for lit in clause:
                variables.add(abs(lit))

        assignment: dict[int, bool] = {}
        sat, final_model = self._dpll(normalized, assignment)
        if sat:
            for v in variables:
                if v not in final_model:
                    final_model[v] = True
            return SATResult(satisfiable=True, assignment=final_model)
        return SATResult(satisfiable=False, assignment={})

    def _dpll(
        self,
        clauses: list[set[int]],
        assignment: dict[int, bool],
    ) -> tuple[bool, dict[int, bool]]:
        prop_clauses, assignment = self._unit_propagate(clauses, assignment)
        if prop_clauses is None:
            return False, {}

        current_clauses, assignment = self._pure_literal_assign(
            prop_clauses, assignment
        )

        if not current_clauses:
            return True, assignment

        if any(len(c) == 0 for c in current_clauses):
            return False, {}

        chosen_var = self._select_variable(current_clauses)

        branch_true = [set(c) for c in current_clauses]
        assign_true = dict(assignment)
        assign_true[chosen_var] = True
        branch_true.append({chosen_var})
        sat, model = self._dpll(branch_true, assign_true)
        if sat:
            return True, model

        branch_false = [set(c) for c in current_clauses]
        assign_false = dict(assignment)
        assign_false[chosen_var] = False
        branch_false.append({-chosen_var})
        return self._dpll(branch_false, assign_false)

    def _unit_propagate(
        self,
        clauses: list[set[int]],
        assignment: dict[int, bool],
    ) -> tuple[list[set[int]] | None, dict[int, bool]]:
        changed = True
        current_clauses = [set(c) for c in clauses]
        current_assign = dict(assignment)

        while changed:
            changed = False
            unit_literals = [next(iter(c)) for c in current_clauses if len(c) == 1]
            if not unit_literals:
                break

            for lit in unit_literals:
                var = abs(lit)
                val = lit > 0
                if var in current_assign and current_assign[var] != val:
                    return None, {}
                current_assign[var] = val
                next_clauses: list[set[int]] = []
                for c in current_clauses:
                    if lit in c:
                        continue
                    if -lit in c:
                        rem = set(c)
                        rem.remove(-lit)
                        if len(rem) == 0:
                            return None, {}
                        next_clauses.append(rem)
                    else:
                        next_clauses.append(c)
                current_clauses = next_clauses
                changed = True

        return current_clauses, current_assign

    def _pure_literal_assign(
        self,
        clauses: list[set[int]],
        assignment: dict[int, bool],
    ) -> tuple[list[set[int]], dict[int, bool]]:
        literals: set[int] = set()
        for c in clauses:
            literals.update(c)

        pure_literals: set[int] = set()
        for lit in literals:
            if -lit not in literals:
                pure_literals.add(lit)

        if not pure_literals:
            return clauses, assignment

        current_assign = dict(assignment)
        next_clauses = [set(c) for c in clauses]
        for lit in pure_literals:
            var = abs(lit)
            current_assign[var] = lit > 0
            next_clauses = [c for c in next_clauses if lit not in c]

        return next_clauses, current_assign

    def _select_variable(self, clauses: list[set[int]]) -> int:
        freq: dict[int, int] = {}
        for c in clauses:
            for lit in c:
                var = abs(lit)
                freq[var] = freq.get(var, 0) + 1
        return max(freq.keys(), key=lambda v: freq[v])
