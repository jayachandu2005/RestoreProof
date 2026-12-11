from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, send_file, url_for

from app.database import get_db
from app.services.backup_service import create_backup
from app.services.integrity_service import verify_backup


backups_bp = Blueprint("backups", __name__, url_prefix="/backups")


@backups_bp.get("/")
def index():
    db = get_db()
    applications = db.execute(
        "SELECT * FROM applications ORDER BY name COLLATE NOCASE"
    ).fetchall()
    backups = db.execute(
        """
        SELECT b.*, a.name AS application_name
        FROM backups b
        JOIN applications a ON a.id = b.application_id
        ORDER BY b.created_at DESC, b.id DESC
        """
    ).fetchall()
    return render_template(
        "backups/index.html",
        applications=applications,
        backups=backups,
    )


@backups_bp.post("/create/<int:application_id>")
def create(application_id: int):
    db = get_db()
    application = db.execute(
        "SELECT * FROM applications WHERE id = ?", (application_id,)
    ).fetchone()
    if application is None:
        flash("Application not found.", "danger")
        return redirect(url_for("backups.index"))

    try:
        create_backup(db, application, Path(current_app.root_path).parent)
        flash("Backup created and checksum stored successfully.", "success")
    except Exception as error:
        flash(f"Backup failed: {error}", "danger")

    return redirect(url_for("backups.index"))


@backups_bp.get("/<int:backup_id>/download")
def download(backup_id: int):
    db = get_db()
    backup = db.execute(
        "SELECT * FROM backups WHERE id = ?", (backup_id,)
    ).fetchone()
    if backup is None:
        flash("Backup not found.", "danger")
        return redirect(url_for("backups.index"))

    archive_path = Path(backup["archive_path"])
    if backup["status"] != "SUCCESS" or not archive_path.is_file():
        flash("The selected backup is unavailable.", "danger")
        return redirect(url_for("backups.index"))

    return send_file(archive_path, as_attachment=True, download_name=backup["archive_name"])


@backups_bp.post("/<int:backup_id>/verify")
def verify(backup_id: int):
    db = get_db()
    try:
        result = verify_backup(db, backup_id)
    except ValueError as error:
        flash(str(error), "danger")
        return redirect(url_for("backups.index"))

    if result["status"] == "VALID":
        flash("Backup integrity verification passed: VALID.", "success")
    else:
        flash(
            f"Backup integrity verification failed: CORRUPTED. "
            f"{result['error_message']}",
            "danger",
        )
    return redirect(url_for("backups.index"))
