import hashlib
import re
import tarfile
import uuid
from datetime import datetime, timezone
from pathlib import Path


def safe_application_name(name: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip()).strip("-")
    return safe or "application"


def calculate_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as backup_file:
        for chunk in iter(lambda: backup_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup(db, application: dict, project_root: Path) -> dict:
    source_directory = Path(application["source_directory"]).expanduser()
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive_name = (
        f"{safe_application_name(application['name'])}_{timestamp}_{uuid.uuid4().hex[:8]}.tar.gz"
    )
    backup_directory = project_root / "backups" / safe_application_name(application["name"])
    backup_directory.mkdir(parents=True, exist_ok=True)
    archive_path = backup_directory / archive_name

    cursor = db.execute(
        """
        INSERT INTO backups
            (application_id, archive_path, archive_name, status)
        VALUES (?, ?, ?, 'PENDING')
        """,
        (application["id"], str(archive_path), archive_name),
    )
    backup_id = cursor.lastrowid
    db.commit()

    try:
        if not source_directory.is_absolute():
            raise ValueError("Application source directory must be absolute.")
        if not source_directory.exists() or not source_directory.is_dir():
            raise ValueError("Application source directory does not exist or is not a directory.")

        with tarfile.open(archive_path, "w:gz", dereference=False) as archive:
            archive.add(source_directory, arcname=source_directory.name, recursive=True)

        checksum = calculate_sha256(archive_path)
        size_bytes = archive_path.stat().st_size
        db.execute(
            """
            UPDATE backups
            SET sha256 = ?, size_bytes = ?, status = 'SUCCESS',
                error_message = NULL
            WHERE id = ?
            """,
            (checksum, size_bytes, backup_id),
        )
        db.commit()
    except Exception as error:
        if archive_path.exists():
            archive_path.unlink()
        error_message = f"{type(error).__name__}: {error}"
        db.execute(
            """
            UPDATE backups
            SET size_bytes = 0, status = 'FAILED', error_message = ?
            WHERE id = ?
            """,
            (error_message, backup_id),
        )
        db.commit()
        raise

    return db.execute(
        """
        SELECT b.*, a.name AS application_name
        FROM backups b
        JOIN applications a ON a.id = b.application_id
        WHERE b.id = ?
        """,
        (backup_id,),
    ).fetchone()
