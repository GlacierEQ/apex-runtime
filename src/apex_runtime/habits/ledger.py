from __future__ import annotations

import datetime
import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class HabitExecutionRecord:
    id: int
    habit_name: str
    target: str
    passed: bool
    violations_count: int
    timestamp: str


class HabitLedger:
    def __init__(self, db_path: Path | str = ":memory:") -> None:
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self.conn:
            self.conn.execute("PRAGMA journal_mode = WAL;")
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS habit_audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    habit_name TEXT NOT NULL,
                    target TEXT NOT NULL,
                    passed INTEGER NOT NULL,
                    violations_count INTEGER NOT NULL,
                    timestamp TEXT NOT NULL
                );
                """
            )

    def log_habit_run(
        self,
        habit_name: str,
        target: str,
        passed: bool,
        violations_count: int,
    ) -> HabitExecutionRecord:
        timestamp = datetime.datetime.now(datetime.UTC).isoformat()
        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                INSERT INTO habit_audit_log (habit_name, target, passed, violations_count, timestamp)
                VALUES (?, ?, ?, ?, ?);
                """,
                (habit_name, target, 1 if passed else 0, violations_count, timestamp),
            )
            rec_id = cursor.lastrowid
            assert rec_id is not None
            return HabitExecutionRecord(
                id=rec_id,
                habit_name=habit_name,
                target=target,
                passed=passed,
                violations_count=violations_count,
                timestamp=timestamp,
            )

    def get_compliance_stats(self) -> dict[str, float]:
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) AS total, SUM(passed) AS passed_count FROM habit_audit_log;"
        )
        row = cursor.fetchone()
        if not row or row["total"] == 0:
            return {"total_runs": 0.0, "compliance_rate": 1.0}
        total = float(row["total"])
        passed = float(row["passed_count"] or 0)
        return {
            "total_runs": total,
            "passed_runs": passed,
            "compliance_rate": passed / total,
        }

    def close(self) -> None:
        self.conn.close()
