from __future__ import annotations

from typing import Any

from .store import BiTemporalMemoryStore, EpisodicEvent


class EpisodicJournal:
    def __init__(self, store: BiTemporalMemoryStore) -> None:
        self.store = store

    def log_cycle_start(self, cycle_id: str, task: str) -> EpisodicEvent:
        return self.store.record_event(
            event_type="CYCLE_START",
            actor="APEX_CONTROLLER",
            payload={"cycle_id": cycle_id, "task": task},
            epistemic_tier="E0",
        )

    def log_stage_execution(
        self,
        cycle_id: str,
        stage: str,
        exit_code: int,
        evidence_hash: str,
        stdout_summary: str,
    ) -> EpisodicEvent:
        return self.store.record_event(
            event_type="STAGE_EXECUTION",
            actor="APEX_ENGINE",
            payload={
                "cycle_id": cycle_id,
                "stage": stage,
                "exit_code": exit_code,
                "evidence_hash": evidence_hash,
                "stdout_summary": stdout_summary,
            },
            epistemic_tier="E0" if exit_code == 0 else "E4",
        )

    def log_cycle_complete(
        self,
        cycle_id: str,
        passed: bool,
        receipt_hash: str,
    ) -> EpisodicEvent:
        return self.store.record_event(
            event_type="CYCLE_COMPLETE",
            actor="APEX_CONTROLLER",
            payload={
                "cycle_id": cycle_id,
                "passed": passed,
                "receipt_hash": receipt_hash,
            },
            epistemic_tier="E0" if passed else "E4",
        )

    def export_events(self) -> list[dict[str, Any]]:
        cursor = self.store.conn.cursor()
        cursor.execute("SELECT * FROM episodic_events ORDER BY id ASC;")
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
