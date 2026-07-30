import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    url TEXT,
    title TEXT,
    company_name TEXT,
    posting_info TEXT,
    hirer_status TEXT,
    about_job TEXT,
    about_company TEXT,
    saved_at TEXT,
    parsed_at TEXT,
    gemini_status TEXT NOT NULL DEFAULT 'pending',
    gemini_response TEXT,
    gemini_requested_at TEXT,
    gemini_completed_at TEXT,
    utility_score REAL,
    recommendation TEXT
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    # watchdog dispatches filesystem events from its own background thread,
    # while the main thread just idles in a sleep loop, so DB access is
    # effectively single-threaded even though it crosses thread boundaries.
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    conn.commit()
    return conn


def get_job(conn: sqlite3.Connection, job_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()


def insert_job(conn: sqlite3.Connection, job: dict, parsed_at: str) -> None:
    conn.execute(
        """
        INSERT INTO jobs (
            job_id, url, title, company_name, posting_info,
            hirer_status, about_job, about_company, saved_at, parsed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            job["job_id"],
            job["url"],
            job["title"],
            job["company_name"],
            job["posting_info"],
            job["hirer_status"],
            job["about_job"],
            job["about_company"],
            job["saved_at"],
            parsed_at,
        ),
    )
    conn.commit()


def save_gemini_result(
    conn: sqlite3.Connection,
    job_id: str,
    utility_score: float,
    recommendation: str,
    raw_response: str,
    requested_at: str,
    completed_at: str,
) -> None:
    conn.execute(
        """
        UPDATE jobs SET
            gemini_status = 'done',
            gemini_response = ?,
            gemini_requested_at = ?,
            gemini_completed_at = ?,
            utility_score = ?,
            recommendation = ?
        WHERE job_id = ?
        """,
        (raw_response, requested_at, completed_at, utility_score, recommendation, job_id),
    )
    conn.commit()
