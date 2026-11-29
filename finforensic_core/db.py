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
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER,
    tool TEXT,
    subject TEXT,
    score REAL,
    status TEXT NOT NULL DEFAULT 'new',
    disposition TEXT NOT NULL DEFAULT '',
    reviewer TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL,
    updated TEXT NOT NULL,
    sla_due TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT NOT NULL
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

    def audit(self, action: str, detail: str) -> None:
        from datetime import datetime, timezone
        with closing(self._connect()) as conn:
            conn.execute(
                "INSERT INTO audit(created, action, detail) VALUES(?,?,?)",
                (datetime.now(timezone.utc).isoformat(), action, detail),
            )
            conn.commit()

    def audit_log(self, limit: int = 100) -> list[tuple]:
        with closing(self._connect()) as conn:
            return conn.execute(
                "SELECT created, action, detail FROM audit ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()

    def create_alert(self, run_id: int | None, tool: str, subject: str, score: float,
                     sla_hours: int = 24) -> int:
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        due = now + timedelta(hours=sla_hours)
        with closing(self._connect()) as conn:
            cur = conn.execute(
                "INSERT INTO alerts(run_id,tool,subject,score,status,created,updated,sla_due) "
                "VALUES(?,?,?,?,'new',?,?,?)",
                (run_id, tool, subject, float(score), now.isoformat(), now.isoformat(), due.isoformat()),
            )
            conn.commit()
            self.audit("alert_created", f"{subject} score={score}")
            return int(cur.lastrowid)

    def list_alerts(self, status: str | None = None, limit: int = 200) -> list[tuple]:
        with closing(self._connect()) as conn:
            if status:
                return conn.execute(
                    "SELECT id,subject,score,status,disposition,reviewer,sla_due FROM alerts "
                    "WHERE status=? ORDER BY id DESC LIMIT ?", (status, limit)
                ).fetchall()
            return conn.execute(
                "SELECT id,subject,score,status,disposition,reviewer,sla_due FROM alerts "
                "ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()

    def update_alert(self, alert_id: int, status: str, disposition: str = "", reviewer: str = "") -> None:
        from datetime import datetime, timezone
        if status not in {"new", "investigating", "escalated", "closed"}:
            raise ValueError("invalid alert status")
        with closing(self._connect()) as conn:
            conn.execute(
                "UPDATE alerts SET status=?, disposition=?, reviewer=?, updated=? WHERE id=?",
                (status, disposition, reviewer, datetime.now(timezone.utc).isoformat(), alert_id),
            )
            conn.commit()
            self.audit("alert_updated", f"#{alert_id} -> {status}")

    def alert_stats(self) -> dict:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT status, COUNT(*) FROM alerts GROUP BY status").fetchall()
        return dict(rows)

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
