import sqlite3
from pathlib import Path

from bothunter.runtime.storage import initialize_database


def test_initialize_database_creates_expected_tables(tmp_path: Path) -> None:
    database_path = tmp_path / "runtime" / "bothunter.db"
    initialize_database(database_path)

    with sqlite3.connect(database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }

    assert {"runs", "jobs", "job_actions", "conversations", "messages", "artifacts"} <= tables
