import shutil
import tarfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.services.backup_service import safe_application_name
from app.services.health_service import restored_static_server
from app.services.integrity_service import verify_backup


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_extract(archive_path: Path, target_directory: Path) -> None:
    target_root = target_directory.resolve()
    with tarfile.open(archive_path, "r:*") as archive:
        for member in archive.getmembers():
            member_path = (target_directory / member.name).resolve()
            if member_path != target_root and target_root not in member_path.parents:
                raise ValueError(f"Archive path traversal detected: {member.name}")
            if member.issym() or member.islnk():
                raise ValueError(f"Archive links are not allowed: {member.name}")
            if not (member.isfile() or member.isdir()):
                raise ValueError(f"Unsupported archive member: {member.name}")
        archive.extractall(target_directory, members=archive.getmembers(), filter="data")


def find_restored_root(recovery_directory: Path, application: dict) -> Path:
    source_name = Path(application["source_directory"]).name
    named_directory = recovery_directory / source_name
    if named_directory.is_dir():
        return named_directory
    return recovery_directory


def perform_recovery(db, backup: dict, application: dict, project_root: Path) -> dict:
    recovery_id = uuid.uuid4().hex
    recovery_directory = (
        project_root
        / "recovery"
        / safe_application_name(application["name"])
        / recovery_id
    )
    started_at = datetime.now(timezone.utc)
    started_text = started_at.isoformat(timespec="seconds")

    cursor = db.execute(
        """
        INSERT INTO recovery_tests
            (backup_id, application_id, recovery_directory,
             backup_integrity_result, started_at, status)
        VALUES (?, ?, ?, ?, ?, 'PENDING')
        """,
        (
            backup["id"],
            application["id"],
            str(recovery_directory),
            "PENDING",
            started_text,
        ),
    )
    recovery_test_id = cursor.lastrowid
    db.commit()

    integrity = verify_backup(db, backup["id"])
    if integrity["status"] != "VALID":
        final_status = "FAILED"
        failure_details = (
            "Recovery stopped because backup integrity is "
            f"{integrity['status']}: {integrity['error_message']}"
        )
        finished_at = datetime.now(timezone.utc)
        db.execute(
            """
            UPDATE recovery_tests
            SET backup_integrity_result = ?, file_verification_result = 'NOT_RUN',
                application_health_result = 'NOT_RUN',
                verification_completed_at = ?, duration_seconds = ?,
                status = ?, failure_details = ?
            WHERE id = ?
            """,
            (
                integrity["status"],
                finished_at.isoformat(timespec="seconds"),
                (finished_at - started_at).total_seconds(),
                final_status,
                failure_details,
                recovery_test_id,
            ),
        )
        db.commit()
        return db.execute(
            "SELECT * FROM recovery_tests WHERE id = ?", (recovery_test_id,)
        ).fetchone()

    try:
        recovery_directory.mkdir(parents=True, exist_ok=False)
        archive_path = Path(backup["archive_path"])
        safe_extract(archive_path, recovery_directory)
        restoration_completed_at = datetime.now(timezone.utc)

        restored_root = find_restored_root(recovery_directory, application)
        missing_files = []
        for required_file in (application["required_files"] or "").replace(",", "\n").splitlines():
            required_file = required_file.strip().lstrip("/\\")
            if not required_file:
                continue
            candidate = (restored_root / required_file).resolve()
            if restored_root.resolve() not in candidate.parents and candidate != restored_root.resolve():
                missing_files.append(required_file)
            elif not candidate.is_file():
                missing_files.append(required_file)

        verification_completed_at = datetime.now(timezone.utc)
        if missing_files:
            file_result = "FAILED"
            final_status = "FAILED"
            failure_details = "Missing required restored files: " + ", ".join(missing_files)
            health_result = "NOT_RUN"
        else:
            file_result = "SUCCESS"
            failure_details = None
            supports_isolated_static_server = (
                str(application["application_type"]).lower() in ("static", "web")
                and (restored_root / "index.html").is_file()
            )
            if supports_isolated_static_server:
                expected_status = int(application["expected_health_status"] or 200)
                with restored_static_server(
                    restored_root,
                    expected_status=expected_status,
                    timeout_seconds=10.0,
                    health_path="/",
                ) as health:
                    health_result = health["status"]
                    if health_result == "FAILED":
                        final_status = "FAILED"
                        failure_details = "Recovered application health check failed: " + health["details"]
                        if health["cleanup"] != "COMPLETED":
                            failure_details += f"; process cleanup: {health['cleanup']}"
                    else:
                        final_status = "SUCCESS"
            else:
                health = {
                    "status": "SKIPPED",
                    "details": "No isolated static HTTP server is configured for this application type.",
                }
                health_result = health["status"]
                final_status = "SUCCESS"

        db.execute(
            """
            UPDATE recovery_tests
            SET backup_integrity_result = 'VALID',
                file_verification_result = ?,
                application_health_result = ?,
                restoration_completed_at = ?,
                verification_completed_at = ?,
                duration_seconds = ?,
                status = ?, failure_details = ?
            WHERE id = ?
            """,
            (
                file_result,
                health_result,
                restoration_completed_at.isoformat(timespec="seconds"),
                verification_completed_at.isoformat(timespec="seconds"),
                (verification_completed_at - started_at).total_seconds(),
                final_status,
                failure_details,
                recovery_test_id,
            ),
        )
        db.commit()
    except Exception as error:
        if recovery_directory.exists():
            shutil.rmtree(recovery_directory)
        finished_at = datetime.now(timezone.utc)
        failure_details = f"{type(error).__name__}: {error}"
        db.execute(
            """
            UPDATE recovery_tests
            SET backup_integrity_result = 'VALID',
                file_verification_result = 'FAILED',
                application_health_result = 'NOT_RUN',
                verification_completed_at = ?,
                duration_seconds = ?,
                status = 'FAILED',
                failure_details = ?
            WHERE id = ?
            """,
            (
                finished_at.isoformat(timespec="seconds"),
                (finished_at - started_at).total_seconds(),
                failure_details,
                recovery_test_id,
            ),
        )
        db.commit()

    return db.execute(
        "SELECT * FROM recovery_tests WHERE id = ?", (recovery_test_id,)
    ).fetchone()
