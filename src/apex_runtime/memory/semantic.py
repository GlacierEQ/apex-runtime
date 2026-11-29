from __future__ import annotations

from typing import Any

from .store import BiTemporalMemoryStore, SemanticFact


class SemanticKnowledgeGraph:
    def __init__(self, store: BiTemporalMemoryStore) -> None:
        self.store = store

    def remember_fact(
        self,
        subject: str,
        predicate: str,
        object_value: str,
        confidence: float = 1.0,
        receipt: str | None = None,
    ) -> SemanticFact:
        return self.store.assert_fact(
            subject=subject,
            predicate=predicate,
            object_value=object_value,
            confidence=confidence,
            source_receipt=receipt,
        )

    def recall_fact(self, subject: str, predicate: str) -> str | None:
        facts = self.store.query_facts(subject=subject, predicate=predicate)
        if not facts:
            return None
        return facts[-1].object_value

    def recall_all_about(self, subject: str) -> dict[str, str]:
        facts = self.store.query_facts(subject=subject)
        return {f.predicate: f.object_value for f in facts}

    def export_graph(self) -> list[dict[str, Any]]:
        facts = self.store.query_facts()
        return [
            {
                "id": f.id,
                "subject": f.subject,
                "predicate": f.predicate,
                "object_value": f.object_value,
                "confidence": f.confidence,
                "asserted_at": f.asserted_at,
            }
            for f in facts
        ]
