from __future__ import annotations

import json
import os
from pathlib import Path

from .store import BiTemporalMemoryStore


class EstateMemoryBridge:
    def __init__(
        self,
        store: BiTemporalMemoryStore,
        continuity_path: Path | None = None,
    ) -> None:
        self.store = store
        env_path = os.environ.get("APEX_CONTINUATION_PATH")
        default_path = (
            Path(env_path) if env_path else Path.home() / ".apex" / "continuation.json"
        )
        self.continuity_path = continuity_path or default_path

    def sync_continuation_state(self) -> dict[str, str]:
        try:
            if not self.continuity_path.is_file():
                return {}
            content = self.continuity_path.read_text(encoding="utf-8")
            data = json.loads(content)
        except (OSError, json.JSONDecodeError):
            return {}

        if not isinstance(data, dict):
            return {}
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
