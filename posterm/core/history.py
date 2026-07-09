"""Global SQLite history store, tagged by workspace path."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

BODY_CAP = 1_000_000

DEFAULT_DB = Path.home() / ".local" / "share" / "posterm" / "history.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    workspace TEXT NOT NULL,
    method TEXT NOT NULL,
    url TEXT NOT NULL,
    request_headers TEXT NOT NULL,
    request_body TEXT NOT NULL,
    status INTEGER NOT NULL,
    response_headers TEXT NOT NULL,
    response_body BLOB NOT NULL,
    truncated INTEGER NOT NULL,
    elapsed_ms REAL NOT NULL,
    size INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_history_workspace ON history (workspace, id DESC);
"""


@dataclass
class HistoryEntry:
    workspace: str
    method: str
    url: str
    request_headers: list[tuple[str, str]]
    request_body: str
    status: int
    response_headers: list[tuple[str, str]]
    response_body: bytes
    elapsed_ms: float
    size: int
    truncated: bool = False
    timestamp: str = ""
    id: int | None = None


class HistoryStore:
    def __init__(self, db_path: Path = DEFAULT_DB) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.executescript(_SCHEMA)

    def add(self, entry: HistoryEntry) -> int:
        body = entry.response_body
        truncated = len(body) > BODY_CAP
        if truncated:
            body = body[:BODY_CAP]
        timestamp = entry.timestamp or datetime.now(UTC).isoformat()
        cur = self._conn.execute(
            "INSERT INTO history (timestamp, workspace, method, url, request_headers,"
            " request_body, status, response_headers, response_body, truncated,"
            " elapsed_ms, size) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                timestamp,
                entry.workspace,
                entry.method,
                entry.url,
                json.dumps(entry.request_headers),
                entry.request_body,
                entry.status,
                json.dumps(entry.response_headers),
                body,
                int(truncated),
                entry.elapsed_ms,
                entry.size,
            ),
        )
        self._conn.commit()
        return cur.lastrowid or 0

    def list(self, workspace: str, limit: int = 200) -> list[HistoryEntry]:
        rows = self._conn.execute(
            "SELECT id, timestamp, workspace, method, url, request_headers, request_body,"
            " status, response_headers, response_body, truncated, elapsed_ms, size"
            " FROM history WHERE workspace = ? ORDER BY id DESC LIMIT ?",
            (workspace, limit),
        ).fetchall()
        return [self._row_to_entry(row) for row in rows]

    def close(self) -> None:
        self._conn.close()

    @staticmethod
    def _row_to_entry(row: tuple) -> HistoryEntry:
        return HistoryEntry(
            id=row[0],
            timestamp=row[1],
            workspace=row[2],
            method=row[3],
            url=row[4],
            request_headers=[tuple(h) for h in json.loads(row[5])],
            request_body=row[6],
            status=row[7],
            response_headers=[tuple(h) for h in json.loads(row[8])],
            response_body=row[9],
            truncated=bool(row[10]),
            elapsed_ms=row[11],
            size=row[12],
        )
