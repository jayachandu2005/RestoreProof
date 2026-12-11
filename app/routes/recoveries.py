from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, url_for

from app.database import get_db
from app.services.recovery_service import perform_recovery


recoveries_bp = Blueprint("recoveries", __name__, url_prefix="/recoveries")


@recoveries_bp.get("/")
def index():
    db = get_db()
    recoveries = db.execute(
        """
        SELECT r.*, a.name AS application_name,
               b.archive_name, b.id AS backup_database_id
        FROM recovery_tests r
        JOIN applications a ON a.id = r.application_id
        JOIN backups b ON b.id = r.backup_id
        ORDER BY r.created_at DESC, r.id DESC
        """
    ).fetchall()
    eligible_backups = db.execute(
        """
        SELECT b.id, b.archive_name, a.name AS application_name
        FROM backups b
        JOIN applications a ON a.id = b.application_id
        WHERE b.status = 'SUCCESS'
        ORDER BY b.created_at DESC
        """
    ).fetchall()
    return render_template(
        "recoveries/index.html",
        recoveries=recoveries,
        eligible_backups=eligible_backups,
    )


@recoveries_bp.post("/create/<int:backup_id>")
def create(backup_id: int):
    db = get_db()
    backup = db.execute(
        "SELECT * FROM backups WHERE id = ?", (backup_id,)
    ).fetchone()
    if backup is None:
        flash("Backup not found.", "danger")
        return redirect(url_for("recoveries.index"))

    application = db.execute(
        "SELECT * FROM applications WHERE id = ?", (backup["application_id"],)
    ).fetchone()
    if application is None:
        flash("Application not found.", "danger")
        return redirect(url_for("recoveries.index"))

    result = perform_recovery(
        db,
        backup,
        application,
        Path(current_app.config["PROJECT_ROOT"]),
    )
    if result["status"] == "SUCCESS":
        flash("Recovery test passed.", "success")
    else:
        flash(f"Recovery test failed: {result['failure_details']}", "danger")
    return redirect(url_for("recoveries.index"))


@recoveries_bp.get("/<int:recovery_id>/report")
def report(recovery_id: int):
    db = get_db()
    recovery = db.execute(
        """
        SELECT r.*, a.name AS application_name, a.source_directory,
               a.application_type, b.id AS backup_database_id,
               b.archive_name, b.archive_path, b.sha256,
               b.integrity_status AS backup_database_integrity
        FROM recovery_tests r
        JOIN applications a ON a.id = r.application_id
        JOIN backups b ON b.id = r.backup_id
        WHERE r.id = ?
        """,
        (recovery_id,),
    ).fetchone()
    if recovery is None:
        flash("Recovery report not found.", "danger")
        return redirect(url_for("recoveries.index"))
    return render_template("recoveries/report.html", recovery=recovery)
