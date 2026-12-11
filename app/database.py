import sqlite3
from pathlib import Path

from flask import Flask, g


SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    source_directory TEXT NOT NULL,
    application_type TEXT NOT NULL,
    service_name TEXT,
    health_url TEXT,
    expected_health_status INTEGER NOT NULL DEFAULT 200,
    required_files TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS backups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    archive_path TEXT NOT NULL,
    archive_name TEXT NOT NULL,
    sha256 TEXT,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'PENDING',
    error_message TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS backup_verifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    backup_id INTEGER NOT NULL,
    stored_checksum TEXT,
    calculated_checksum TEXT,
    status TEXT NOT NULL,
    error_message TEXT,
    verified_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (backup_id) REFERENCES backups(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recovery_tests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    backup_id INTEGER NOT NULL,
    application_id INTEGER NOT NULL,
    recovery_directory TEXT NOT NULL,
    backup_integrity_result TEXT,
    file_verification_result TEXT,
    application_health_result TEXT,
    started_at TEXT,
    restoration_completed_at TEXT,
    verification_completed_at TEXT,
    duration_seconds REAL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    failure_details TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (backup_id) REFERENCES backups(id) ON DELETE CASCADE,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS monitoring_status (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    check_name TEXT NOT NULL UNIQUE,
    host_name TEXT NOT NULL,
    service_name TEXT,
    status TEXT NOT NULL DEFAULT 'UNKNOWN',
    details TEXT,
    checked_at TEXT,
    source TEXT NOT NULL DEFAULT 'NAGIOS',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def init_db(app: Flask) -> None:
    database_path = Path(app.config["DATABASE"])
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path)
    try:
        connection.executescript(SCHEMA)
        backup_columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(backups)").fetchall()
        }
        if "integrity_status" not in backup_columns:
            connection.execute(
                "ALTER TABLE backups ADD COLUMN integrity_status TEXT"
            )
        application_columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(applications)").fetchall()
        }
        if "expected_health_status" not in application_columns:
            connection.execute(
                "ALTER TABLE applications "
                "ADD COLUMN expected_health_status INTEGER NOT NULL DEFAULT 200"
            )
        connection.commit()
    finally:
        connection.close()


def get_db() -> sqlite3.Connection:
    from flask import current_app

    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_error: object = None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()
