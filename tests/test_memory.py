from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from apex_runtime.memory.bridge import EstateMemoryBridge
from apex_runtime.memory.episodic import EpisodicJournal
from apex_runtime.memory.semantic import SemanticKnowledgeGraph
from apex_runtime.memory.store import BiTemporalMemoryStore


class TestPerfectMemory(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "memory.sqlite3"
        self.store = BiTemporalMemoryStore(self.db_path)

    def tearDown(self) -> None:
        self.store.close()
        self.temp_dir.cleanup()

    def test_episodic_hash_chain_and_tamper_detection(self) -> None:
        journal = EpisodicJournal(self.store)
        journal.log_cycle_start("cycle_001", "Build apex runtime")
        journal.log_stage_execution(
            "cycle_001", "01_plan", 0, "hash_plan", "Plan verified"
        )
        journal.log_stage_execution(
            "cycle_001", "02_execute", 0, "hash_exec", "Code built"
        )
        journal.log_cycle_complete("cycle_001", True, "receipt_hash_999")

        self.assertTrue(self.store.verify_event_chain())

        with self.store.conn:
            self.store.conn.execute(
                "UPDATE episodic_events SET payload_json = ? WHERE id = 2;",
                ('{"malicious": "tamper"}',),
            )

        self.assertFalse(self.store.verify_event_chain())

    def test_semantic_bi_temporal_knowledge(self) -> None:
        kg = SemanticKnowledgeGraph(self.store)
        kg.remember_fact("OPERATOR", "PREFERRED_PARADIGM", "pro-code sequential")

        val1 = kg.recall_fact("OPERATOR", "PREFERRED_PARADIGM")
        self.assertEqual(val1, "pro-code sequential")

        kg.remember_fact("OPERATOR", "PREFERRED_PARADIGM", "pro-code double-helix")
        val2 = kg.recall_fact("OPERATOR", "PREFERRED_PARADIGM")
        self.assertEqual(val2, "pro-code double-helix")

        all_facts = self.store.conn.execute(
            "SELECT COUNT(*) as cnt FROM semantic_facts WHERE subject = 'OPERATOR';"
        ).fetchone()
        self.assertEqual(all_facts["cnt"], 2)

    def test_working_memory_state(self) -> None:
        self.store.set_working_state("active_stage", "05_verify")
        self.assertEqual(self.store.get_working_state("active_stage"), "05_verify")
        self.assertIsNone(self.store.get_working_state("non_existent"))

    def test_estate_bridge_sync(self) -> None:
        bridge = EstateMemoryBridge(self.store)
        synced = bridge.sync_continuation_state()
        if synced:
            self.assertIn("mission", synced)
            fact = self.store.query_facts(subject="ESTATE_MISSION")
            self.assertGreater(len(fact), 0)


if __name__ == "__main__":
    unittest.main()
