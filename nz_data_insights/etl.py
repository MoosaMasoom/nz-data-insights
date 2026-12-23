"""Extract -> clean -> load into SQLite (stdlib only)."""
from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .cleaning import CleanResult, clean_rows

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id             TEXT PRIMARY KEY,
    title              TEXT NOT NULL,
    company            TEXT NOT NULL,
    region             TEXT NOT NULL,
    role_family        TEXT NOT NULL,
    salary_nzd         INTEGER,
    posted_month       TEXT NOT NULL,
    applicants         INTEGER,
    employer_responses INTEGER,
    work_mode          TEXT,
    employment_type    TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_region ON jobs(region);
CREATE INDEX IF NOT EXISTS idx_jobs_role   ON jobs(role_family);
CREATE INDEX IF NOT EXISTS idx_jobs_month  ON jobs(posted_month);
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    ran_at_utc         TEXT NOT NULL,
    source             TEXT NOT NULL,
    raw_count          INTEGER NOT NULL,
    cleaned_count      INTEGER NOT NULL,
    dropped_invalid    INTEGER NOT NULL,
    duplicates_removed INTEGER NOT NULL
);
"""

_COLUMNS = ["job_id", "title", "company", "region", "role_family", "salary_nzd",
            "posted_month", "applicants", "employer_responses", "work_mode",
            "employment_type"]


def read_csv(path: str | Path) -> list[dict]:
    with Path(path).open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def connect(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def load(conn: sqlite3.Connection, result: CleanResult, source: str) -> None:
    """Replace the jobs table contents in one transaction (idempotent reruns)."""
    with conn:
        conn.executescript(SCHEMA)
        conn.execute("DELETE FROM jobs")
        conn.executemany(
            f"INSERT INTO jobs ({', '.join(_COLUMNS)}) "
            f"VALUES ({', '.join('?' * len(_COLUMNS))})",
            [tuple(row[col] for col in _COLUMNS) for row in result.rows],
        )
        conn.execute(
            "INSERT INTO pipeline_runs (ran_at_utc, source, raw_count, "
            "cleaned_count, dropped_invalid, duplicates_removed) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), source,
             result.raw_count, len(result.rows), result.dropped_invalid,
             result.duplicates_removed),
        )


def run_etl(input_csv: str | Path, db_path: str | Path) -> CleanResult:
    raw = read_csv(input_csv)
    result = clean_rows(raw)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    try:
        load(conn, result, source=str(input_csv))
    finally:
        conn.close()
    return result
