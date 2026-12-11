
import csv
import sqlite3
from pathlib import Path


ALLOWED_STATUSES = {"OK", "WARNING", "CRITICAL", "DOWN", "UNKNOWN"}
REQUIRED_COLUMNS = {"check_name", "host_name", "status"}


def import_nagios_csv(database_path: str | Path, status_file: str | Path) -> int:
    """Import Nagios CSV records into RestoreProof SQLite."""

    source = Path(status_file).expanduser()

    if not source.is_absolute():
        raise ValueError("Nagios status-file path must be absolute.")

    if not source.is_file():
        raise FileNotFoundError("Nagios status file was not found.")

    imported = 0

    with source.open("r", encoding="utf-8", newline="") as status_input:
        reader = csv.DictReader(status_input)

        if not reader.fieldnames or not REQUIRED_COLUMNS.issubset(reader.fieldnames):
            raise ValueError(
                "CSV headers must include check_name, host_name, and status."
            )

        with sqlite3.connect(database_path) as db:
            for row in reader:
                check_name = str(row.get("check_name") or "").strip()
                host_name = str(row.get("host_name") or "").strip()

                if not check_name or not host_name:
                    raise ValueError(
                        "Each monitoring record requires check_name and host_name."
                    )

                status = str(row.get("status") or "").strip().upper()
                if status not in ALLOWED_STATUSES:
                    status = "UNKNOWN"

                db.execute(
                    """
                    INSERT INTO monitoring_status
                        (check_name, host_name, service_name, status,
                         details, checked_at, source)
                    VALUES (?, ?, ?, ?, ?, ?, 'NAGIOS')
                    ON CONFLICT(check_name) DO UPDATE SET
                        host_name = excluded.host_name,
                        service_name = excluded.service_name,
                        status = excluded.status,
                        details = excluded.details,
                        checked_at = excluded.checked_at,
                        source = 'NAGIOS',
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (
                        check_name,
                        host_name,
                        str(row.get("service_name") or "").strip() or None,
                        status,
                        str(row.get("details") or "").strip() or None,
                        str(row.get("checked_at") or "").strip() or None,
                    ),
                )
                imported += 1

    return imported
