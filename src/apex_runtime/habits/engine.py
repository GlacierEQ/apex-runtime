from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from .invariants import ASTHealthGate, InvariantViolation
from .ledger import HabitLedger


@dataclass(frozen=True)
class HabitVerdict:
    habit_name: str
    target: str
    passed: bool
    violations: list[InvariantViolation]


class ApexHabitEngine:
    def __init__(self, ledger: HabitLedger | None = None) -> None:
        self.ledger = ledger or HabitLedger()
        self.ast_gate = ASTHealthGate()

    def habit_pre_commit_ast_gate(self, file_path: Path) -> HabitVerdict:
        violations = self.ast_gate.check_file(file_path)
        passed = len(violations) == 0
        self.ledger.log_habit_run(
            habit_name="PRE_COMMIT_AST_GATE",
            target=str(file_path),
            passed=passed,
            violations_count=len(violations),
        )
        return HabitVerdict(
            habit_name="PRE_COMMIT_AST_GATE",
            target=str(file_path),
            passed=passed,
            violations=violations,
        )

    def habit_anti_drift_check(self, repo_dir: Path) -> HabitVerdict:
        violations: list[InvariantViolation] = []
        try:
            res = subprocess.run(
                ["git", "-C", str(repo_dir), "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=False,
            )
            dirty_files = [
                line.strip() for line in res.stdout.splitlines() if line.strip()
            ]
            if dirty_files:
                violations.append(
                    InvariantViolation(
                        rule_name="CLEAN_WORKING_TREE_INVARIANT",
                        target_path=str(repo_dir),
                        message=f"Detected {len(dirty_files)} uncommitted/untracked files in working tree",
                        severity="MEDIUM",
                    )
                )
        except OSError as err:
            violations.append(
                InvariantViolation(
                    rule_name="GIT_PROBE_ERROR",
                    target_path=str(repo_dir),
                    message=f"Git status execution failed: {err}",
                    severity="HIGH",
                )
            )

        passed = len(violations) == 0
        self.ledger.log_habit_run(
            habit_name="ANTI_DRIFT_GATE",
            target=str(repo_dir),
            passed=passed,
            violations_count=len(violations),
        )
        return HabitVerdict(
            habit_name="ANTI_DRIFT_GATE",
            target=str(repo_dir),
            passed=passed,
            violations=violations,
        )
