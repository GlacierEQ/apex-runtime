from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from apex_runtime.habits.engine import ApexHabitEngine
from apex_runtime.habits.ledger import HabitLedger


class TestPerfectHabits(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
        self.ledger = HabitLedger()
        self.engine = ApexHabitEngine(ledger=self.ledger)

    def tearDown(self) -> None:
        self.ledger.close()
        self.temp_dir.cleanup()

    def test_pre_commit_ast_gate_passes_clean_code(self) -> None:
        clean_file = self.temp_path / "clean_code.py"
        clean_file.write_text(
            "def calculate(x: int, y: int) -> int:\n    return x + y\n",
            encoding="utf-8",
        )
        verdict = self.engine.habit_pre_commit_ast_gate(clean_file)
        self.assertTrue(verdict.passed)
        self.assertEqual(len(verdict.violations), 0)

    def test_pre_commit_ast_gate_detects_prohibitions(self) -> None:
        bad_file = self.temp_path / "bad_code.py"
        bad_file.write_text(
            "def run_unsafe():\n"
            "    try:\n"
            "        eval('2 + 2')\n"
            "    except:\n"
            "        pass\n",
            encoding="utf-8",
        )
        verdict = self.engine.habit_pre_commit_ast_gate(bad_file)
        self.assertFalse(verdict.passed)
        rule_names = {v.rule_name for v in verdict.violations}
        self.assertIn("TYPE_ANNOTATION_SOUNDNESS", rule_names)
        self.assertIn("EXCEPTION_SPECIFICITY", rule_names)
        self.assertIn("PROHIBITED_PRIMITIVES", rule_names)

    def test_habit_compliance_scorecard(self) -> None:
        clean_file = self.temp_path / "clean.py"
        clean_file.write_text("def ok() -> int:\n    return 42\n", encoding="utf-8")
        bad_file = self.temp_path / "bad.py"
        bad_file.write_text("def no_type():\n    return 1\n", encoding="utf-8")

        self.engine.habit_pre_commit_ast_gate(clean_file)
        self.engine.habit_pre_commit_ast_gate(bad_file)

        stats = self.ledger.get_compliance_stats()
        self.assertEqual(stats["total_runs"], 2.0)
        self.assertEqual(stats["passed_runs"], 1.0)
        self.assertEqual(stats["compliance_rate"], 0.5)


if __name__ == "__main__":
    unittest.main()
