from flask import Blueprint, render_template

from app.database import get_db


dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/")
def dashboard():
    db = get_db()

    counts = {
        "applications": db.execute("SELECT COUNT(*) FROM applications").fetchone()[0],
        "backups": db.execute("SELECT COUNT(*) FROM backups").fetchone()[0],
        "successful_backups": db.execute(
            "SELECT COUNT(*) FROM backups WHERE status = 'SUCCESS'"
        ).fetchone()[0],
        "failed_backups": db.execute(
            "SELECT COUNT(*) FROM backups WHERE status = 'FAILED'"
        ).fetchone()[0],
        "recoveries": db.execute("SELECT COUNT(*) FROM recovery_tests").fetchone()[0],
        "successful_recoveries": db.execute(
            "SELECT COUNT(*) FROM recovery_tests WHERE status = 'SUCCESS'"
        ).fetchone()[0],
        "failed_recoveries": db.execute(
            "SELECT COUNT(*) FROM recovery_tests WHERE status = 'FAILED'"
        ).fetchone()[0],
        "monitoring_total": db.execute(
            "SELECT COUNT(*) FROM monitoring_status"
        ).fetchone()[0],
        "monitoring_critical": db.execute(
            "SELECT COUNT(*) FROM monitoring_status "
            "WHERE status IN ('CRITICAL', 'DOWN')"
        ).fetchone()[0],
    }

    latest_backups = db.execute(
        """
        SELECT b.id, b.archive_name, b.status, b.size_bytes, b.created_at,
               a.name AS application_name
        FROM backups b
        JOIN applications a ON a.id = b.application_id
        ORDER BY b.created_at DESC, b.id DESC
        LIMIT 5
        """
    ).fetchall()

    latest_recoveries = db.execute(
        """
        SELECT r.id, r.status, r.duration_seconds, r.created_at,
               a.name AS application_name
        FROM recovery_tests r
        JOIN applications a ON a.id = r.application_id
        ORDER BY r.created_at DESC, r.id DESC
        LIMIT 5
        """
    ).fetchall()

    return render_template(
        "dashboard.html",
        counts=counts,
        latest_backups=latest_backups,
        latest_recoveries=latest_recoveries,
    )
