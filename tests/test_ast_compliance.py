from __future__ import annotations

import unittest
from pathlib import Path

from apex_runtime.habits.invariants import ASTHealthGate


class TestASTCompliance(unittest.TestCase):
    def test_entire_codebase_passes_ast_gate(self) -> None:
        src_root = Path(__file__).parent.parent / "src" / "apex_runtime"
        gate = ASTHealthGate(max_complexity_limit=15)

        py_files = list(src_root.rglob("*.py"))
        self.assertGreaterEqual(len(py_files), 15)

        all_violations: list[str] = []
        for f in py_files:
            violations = gate.check_file(f)
            all_violations.extend(
                f"{f.name}: [{v.rule_name}] {v.message}" for v in violations
            )

        self.assertEqual(all_violations, [])


if __name__ == "__main__":
    unittest.main()
