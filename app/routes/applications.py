from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.database import get_db
from app.services.application_service import (
    APPLICATION_TYPES,
    ApplicationValidationError,
    split_required_files,
    validate_application,
)


applications_bp = Blueprint("applications", __name__, url_prefix="/applications")


@applications_bp.get("/")
def index():
    db = get_db()
    applications = db.execute(
        """
        SELECT a.*,
               COUNT(DISTINCT b.id) AS backup_count,
               COUNT(DISTINCT r.id) AS recovery_count
        FROM applications a
        LEFT JOIN backups b ON b.application_id = a.id
        LEFT JOIN recovery_tests r ON r.application_id = a.id
        GROUP BY a.id
        ORDER BY a.name COLLATE NOCASE
        """
    ).fetchall()
    return render_template("applications/index.html", applications=applications)


@applications_bp.route("/new", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        try:
            values = validate_application(request.form)
        except ApplicationValidationError as error:
            flash(str(error), "danger")
            return render_template(
                "applications/form.html",
                application=request.form,
                application_types=APPLICATION_TYPES,
                action=url_for("applications.create"),
                heading="Register Application",
            ), 400

        db = get_db()
        db.execute(
            """
            INSERT INTO applications
                (name, source_directory, application_type, service_name, health_url,
                 expected_health_status, required_files)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                values["name"],
                values["source_directory"],
                values["application_type"],
                values["service_name"],
                values["health_url"],
                values["expected_health_status"],
                values["required_files"],
            ),
        )
        db.commit()
        flash("Application registered successfully.", "success")
        return redirect(url_for("applications.index"))

    return render_template(
        "applications/form.html",
        application=None,
        application_types=APPLICATION_TYPES,
        action=url_for("applications.create"),
        heading="Register Application",
    )


@applications_bp.route("/<int:application_id>/edit", methods=["GET", "POST"])
def edit(application_id: int):
    db = get_db()
    application = db.execute(
        "SELECT * FROM applications WHERE id = ?", (application_id,)
    ).fetchone()
    if application is None:
        flash("Application not found.", "danger")
        return redirect(url_for("applications.index"))

    if request.method == "POST":
        try:
            values = validate_application(request.form)
        except ApplicationValidationError as error:
            flash(str(error), "danger")
            return render_template(
                "applications/form.html",
                application=request.form,
                application_types=APPLICATION_TYPES,
                action=url_for("applications.edit", application_id=application_id),
                heading="Edit Application",
            ), 400

        db.execute(
            """
            UPDATE applications
            SET name = ?, source_directory = ?, application_type = ?,
                service_name = ?, health_url = ?, expected_health_status = ?,
                required_files = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                values["name"],
                values["source_directory"],
                values["application_type"],
                values["service_name"],
                values["health_url"],
                values["expected_health_status"],
                values["required_files"],
                application_id,
            ),
        )
        db.commit()
        flash("Application updated successfully.", "success")
        return redirect(url_for("applications.index"))

    return render_template(
        "applications/form.html",
        application=application,
        application_types=APPLICATION_TYPES,
        action=url_for("applications.edit", application_id=application_id),
        heading="Edit Application",
    )


@applications_bp.post("/<int:application_id>/delete")
def delete(application_id: int):
    db = get_db()
    application = db.execute(
        "SELECT * FROM applications WHERE id = ?", (application_id,)
    ).fetchone()
    if application is None:
        flash("Application not found.", "danger")
        return redirect(url_for("applications.index"))

    backup_count = db.execute(
        "SELECT COUNT(*) FROM backups WHERE application_id = ?", (application_id,)
    ).fetchone()[0]
    recovery_count = db.execute(
        "SELECT COUNT(*) FROM recovery_tests WHERE application_id = ?", (application_id,)
    ).fetchone()[0]

    if backup_count or recovery_count:
        flash(
            "Application cannot be deleted while backup or recovery records exist.",
            "danger",
        )
        return redirect(url_for("applications.index"))

    db.execute("DELETE FROM applications WHERE id = ?", (application_id,))
    db.commit()
    flash("Application deleted successfully.", "success")
    return redirect(url_for("applications.index"))
