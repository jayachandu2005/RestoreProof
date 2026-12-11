import csv
from pathlib import Path

from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.database import get_db


monitoring_bp = Blueprint("monitoring", __name__, url_prefix="/monitoring")


@monitoring_bp.get("/")
def index():
    db = get_db()
    statuses = db.execute(
        """
        SELECT *
        FROM monitoring_status
        ORDER BY status DESC, host_name, service_name
        """
    ).fetchall()
    total = len(statuses)
    healthy = sum(row["status"] == "OK" for row in statuses)
    warning = sum(row["status"] == "WARNING" for row in statuses)
    critical = sum(row["status"] in ("CRITICAL", "DOWN") for row in statuses)
    unknown = sum(row["status"] not in ("OK", "WARNING", "CRITICAL", "DOWN") for row in statuses)
    return render_template(
        "monitoring/index.html",
        statuses=statuses,
        summary={
            "total": total,
            "healthy": healthy,
            "warning": warning,
            "critical": critical,
            "unknown": unknown,
        },
    )


@monitoring_bp.post("/import-status")
def import_status():
    status_file = request.form.get("status_file", "").strip()
    if not status_file:
        flash("A Nagios status-file path is required.", "danger")
        return redirect(url_for("monitoring.index"))

    source = Path(status_file).expanduser()
    if not source.is_absolute():
        flash("Nagios status-file path must be absolute.", "danger")
        return redirect(url_for("monitoring.index"))
    if not source.is_file():
        flash("Nagios status file was not found.", "danger")
        return redirect(url_for("monitoring.index"))

    imported = 0
    db = get_db()
    with source.open("r", encoding="utf-8", newline="") as status_input:
        reader = csv.DictReader(status_input)
        required = {"check_name", "host_name", "status"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            flash("CSV headers must include check_name, host_name, and status.", "danger")
            return redirect(url_for("monitoring.index"))

        for row in reader:
            status = str(row["status"]).strip().upper()
            if status not in ("OK", "WARNING", "CRITICAL", "DOWN", "UNKNOWN"):
                status = "UNKNOWN"
            db.execute(
                """
                INSERT INTO monitoring_status
                    (check_name, host_name, service_name, status, details, checked_at, source)
                VALUES (?, ?, ?, ?, ?, ?, 'NAGIOS')
                ON CONFLICT(check_name) DO UPDATE SET
                    host_name = excluded.host_name,
                    service_name = excluded.service_name,
                    status = excluded.status,
                    details = excluded.details,
                    checked_at = excluded.checked_at,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    row["check_name"].strip(),
                    row["host_name"].strip(),
                    str(row.get("service_name") or "").strip() or None,
                    status,
                    str(row.get("details") or "").strip() or None,
                    str(row.get("checked_at") or "").strip() or None,
                ),
            )
            imported += 1
    db.commit()
    flash(f"Imported {imported} Nagios monitoring status record(s).", "success")
    return redirect(url_for("monitoring.index"))
