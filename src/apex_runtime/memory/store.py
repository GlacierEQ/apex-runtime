from __future__ import annotations

import datetime
import hashlib
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EpisodicEvent:
    id: int
    event_type: str
    actor: str
    payload: dict[str, Any]
    parent_hash: str
    current_hash: str
    timestamp: str
    epistemic_tier: str


@dataclass(frozen=True)
class SemanticFact:
    id: int
    subject: str
    predicate: str
    object_value: str
    confidence: float
    asserted_at: str
    valid_from: str
    valid_to: str | None
    invalidated_at: str | None
    source_receipt: str | None


class BiTemporalMemoryStore:
    def __init__(self, db_path: Path | str = ":memory:") -> None:
        self.db_path = str(db_path)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self.conn:
            self.conn.execute("PRAGMA journal_mode = WAL;")
            self.conn.execute("PRAGMA synchronous = NORMAL;")
            self.conn.execute("PRAGMA foreign_keys = ON;")

            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS episodic_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    parent_hash TEXT NOT NULL,
                    current_hash TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    epistemic_tier TEXT NOT NULL
                );
                """
            )

            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS semantic_facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    predicate TEXT NOT NULL,
                    object_value TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    asserted_at TEXT NOT NULL,
                    valid_from TEXT NOT NULL,
                    valid_to TEXT,
                    invalidated_at TEXT,
                    source_receipt TEXT
                );
                """
            )

            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS working_memory (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def record_event(
        self,
        event_type: str,
        actor: str,
        payload: dict[str, Any],
        epistemic_tier: str = "E0",
    ) -> EpisodicEvent:
        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute(
                "SELECT current_hash FROM episodic_events ORDER BY id DESC LIMIT 1;"
            )
            row = cursor.fetchone()
            parent_hash = row["current_hash"] if row else "0" * 64

            timestamp = datetime.datetime.now(datetime.UTC).isoformat()
            payload_str = json.dumps(payload, sort_keys=True)

            hasher = hashlib.sha256()
            hasher.update(parent_hash.encode("utf-8"))
            hasher.update(event_type.encode("utf-8"))
            hasher.update(actor.encode("utf-8"))
            hasher.update(payload_str.encode("utf-8"))
            hasher.update(timestamp.encode("utf-8"))
            current_hash = hasher.hexdigest()

            cursor.execute(
                """
                INSERT INTO episodic_events (event_type, actor, payload_json, parent_hash, current_hash, timestamp, epistemic_tier)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    event_type,
                    actor,
                    payload_str,
                    parent_hash,
                    current_hash,
                    timestamp,
                    epistemic_tier,
                ),
            )
            event_id = cursor.lastrowid
            assert event_id is not None

            return EpisodicEvent(
                id=event_id,
                event_type=event_type,
                actor=actor,
                payload=payload,
                parent_hash=parent_hash,
                current_hash=current_hash,
                timestamp=timestamp,
                epistemic_tier=epistemic_tier,
            )

    def verify_event_chain(self) -> bool:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM episodic_events ORDER BY id ASC;")
        rows = cursor.fetchall()
        if not rows:
            return True

        expected_parent = "0" * 64
        for row in rows:
            if row["parent_hash"] != expected_parent:
                return False

            hasher = hashlib.sha256()
            hasher.update(row["parent_hash"].encode("utf-8"))
            hasher.update(row["event_type"].encode("utf-8"))
            hasher.update(row["actor"].encode("utf-8"))
            hasher.update(row["payload_json"].encode("utf-8"))
            hasher.update(row["timestamp"].encode("utf-8"))
            computed_hash = hasher.hexdigest()

            if computed_hash != row["current_hash"]:
                return False
            expected_parent = computed_hash

        return True

    def assert_fact(
        self,
        subject: str,
        predicate: str,
        object_value: str,
        confidence: float = 1.0,
        valid_from: str | None = None,
        source_receipt: str | None = None,
    ) -> SemanticFact:
        now_iso = datetime.datetime.now(datetime.UTC).isoformat()
        v_from = valid_from or now_iso

        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                UPDATE semantic_facts
                SET invalidated_at = ?, valid_to = ?
                WHERE subject = ? AND predicate = ? AND invalidated_at IS NULL;
                """,
                (now_iso, now_iso, subject, predicate),
            )

            cursor.execute(
                """
                INSERT INTO semantic_facts (subject, predicate, object_value, confidence, asserted_at, valid_from, valid_to, invalidated_at, source_receipt)
                VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, ?);
                """,
                (
                    subject,
                    predicate,
                    object_value,
                    confidence,
                    now_iso,
                    v_from,
                    source_receipt,
                ),
            )
            fact_id = cursor.lastrowid
            assert fact_id is not None

            return SemanticFact(
                id=fact_id,
                subject=subject,
                predicate=predicate,
                object_value=object_value,
                confidence=confidence,
                asserted_at=now_iso,
                valid_from=v_from,
                valid_to=None,
                invalidated_at=None,
                source_receipt=source_receipt,
            )

    def query_facts(
        self,
        subject: str | None = None,
        predicate: str | None = None,
        as_of_time: str | None = None,
    ) -> list[SemanticFact]:
        target_time = as_of_time or datetime.datetime.now(datetime.UTC).isoformat()
        clauses = ["valid_from <= ? AND (valid_to IS NULL OR valid_to > ?)"]
        params: list[Any] = [target_time, target_time]

        if subject:
            clauses.append("subject = ?")
            params.append(subject)
        if predicate:
            clauses.append("predicate = ?")
            params.append(predicate)

        sql = f"SELECT * FROM semantic_facts WHERE {' AND '.join(clauses)} ORDER BY id ASC;"
        cursor = self.conn.cursor()
        cursor.execute(sql, params)
        rows = cursor.fetchall()

        return [
            SemanticFact(
                id=row["id"],
                subject=row["subject"],
                predicate=row["predicate"],
                object_value=row["object_value"],
                confidence=row["confidence"],
                asserted_at=row["asserted_at"],
                valid_from=row["valid_from"],
                valid_to=row["valid_to"],
                invalidated_at=row["invalidated_at"],
                source_receipt=row["source_receipt"],
            )
            for row in rows
        ]

    def set_working_state(self, key: str, value: Any) -> None:
        timestamp = datetime.datetime.now(datetime.UTC).isoformat()
        val_json = json.dumps(value, sort_keys=True)
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO working_memory (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at;
                """,
                (key, val_json, timestamp),
            )

    def get_working_state(self, key: str, default: Any = None) -> Any:
        cursor = self.conn.cursor()
        cursor.execute("SELECT value_json FROM working_memory WHERE key = ?;", (key,))
        row = cursor.fetchone()
        if not row:
            return default
        return json.loads(row["value_json"])

    def close(self) -> None:
        self.conn.close()
