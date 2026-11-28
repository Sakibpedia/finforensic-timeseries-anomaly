"""SQLite persistence for runs, findings and investigation cases."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tool TEXT NOT NULL,
    created TEXT NOT NULL,
    summary TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    note TEXT NOT NULL,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL,
    run_id INTEGER,
    note TEXT NOT NULL,
    FOREIGN KEY(case_id) REFERENCES cases(id)
);
"""


class CaseStore:
    """Small, dependency-free store for forensic runs and case notes."""

    def __init__(self, path: str | Path = "forensic_cases.db") -> None:
        self.path = str(path)
        with closing(self._connect()) as conn:
            conn.executescript(SCHEMA)
            conn.commit()

    def _connect(self) -> sqlite3.Connection:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.path)

    def save_run(self, tool: str, summary: str, payload: dict) -> int:
        from datetime import datetime, timezone
        with closing(self._connect()) as conn:
            cur = conn.execute(
                "INSERT INTO runs(tool, created, summary, payload) VALUES(?,?,?,?)",
                (tool, datetime.now(timezone.utc).isoformat(), summary,
                 json.dumps(payload, default=str)),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_runs(self, tool: str | None = None, limit: int = 100) -> list[tuple]:
        with closing(self._connect()) as conn:
            if tool:
                return conn.execute(
                    "SELECT id, created, summary FROM runs WHERE tool=? ORDER BY id DESC LIMIT ?",
                    (tool, limit),
                ).fetchall()
            return conn.execute(
                "SELECT id, created, summary FROM runs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()

    def get_run(self, run_id: int) -> dict | None:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT payload FROM runs WHERE id=?", (run_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def add_case(self, title: str, note: str = "") -> int:
        from datetime import datetime, timezone
        with closing(self._connect()) as conn:
            cur = conn.execute(
                "INSERT INTO cases(title, note, created) VALUES(?,?,?)",
                (title, note, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()
            return int(cur.lastrowid)

    def add_finding(self, case_id: int, note: str, run_id: int | None = None) -> int:
        with closing(self._connect()) as conn:
            cur = conn.execute(
                "INSERT INTO findings(case_id, run_id, note) VALUES(?,?,?)",
                (case_id, run_id, note),
            )
            conn.commit()
            return int(cur.lastrowid)

    def export_case(self, case_id: int) -> dict:
        with closing(self._connect()) as conn:
            case = conn.execute("SELECT id,title,note,created FROM cases WHERE id=?", (case_id,)).fetchone()
            findings = conn.execute(
                "SELECT id,run_id,note FROM findings WHERE case_id=?", (case_id,)
            ).fetchall()
        if not case:
            raise ValueError(f"case {case_id} not found")
        return {
            "case": {"id": case[0], "title": case[1], "note": case[2], "created": case[3]},
            "findings": [{"id": f[0], "run_id": f[1], "note": f[2]} for f in findings],
        }
