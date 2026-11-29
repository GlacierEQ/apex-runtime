from __future__ import annotations

import json
from pathlib import Path

from .store import BiTemporalMemoryStore


class EstateMemoryBridge:
    def __init__(
        self,
        store: BiTemporalMemoryStore,
        continuity_path: Path | None = None,
    ) -> None:
        self.store = store
        self.continuity_path = continuity_path or Path(
            "/root/workspace/.glaciereq/continuation.json"
        )

    def sync_continuation_state(self) -> dict[str, str]:
        if not self.continuity_path.is_file():
            return {}

        content = self.continuity_path.read_text(encoding="utf-8")
        data = json.loads(content)
        synced: dict[str, str] = {}

        if "mission" in data:
            self.store.assert_fact(
                subject="ESTATE_MISSION",
                predicate="HAS_STATEMENT",
                object_value=str(data["mission"]),
                source_receipt=str(self.continuity_path),
            )
            synced["mission"] = str(data["mission"])

        if "last_verified_state" in data:
            self.store.assert_fact(
                subject="ESTATE_STATE",
                predicate="LAST_VERIFIED",
                object_value=str(data["last_verified_state"]),
                source_receipt=str(self.continuity_path),
            )
            synced["last_verified_state"] = str(data["last_verified_state"])

        return synced
