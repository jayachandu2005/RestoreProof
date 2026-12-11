import hashlib
from pathlib import Path


def calculate_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as backup_file:
        for chunk in iter(lambda: backup_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_backup(db, backup_id: int) -> dict:
    backup = db.execute(
        "SELECT * FROM backups WHERE id = ?", (backup_id,)
    ).fetchone()
    if backup is None:
        raise ValueError("Backup not found.")

    archive_path = Path(backup["archive_path"])
    stored_checksum = backup["sha256"]
    calculated_checksum = None
    status = "CORRUPTED"
    error_message = None

    if backup["status"] != "SUCCESS":
        error_message = "The backup is not in SUCCESS status."
    elif not archive_path.is_file():
        error_message = "Backup archive file does not exist."
    else:
        try:
            calculated_checksum = calculate_sha256(archive_path)
            if stored_checksum and calculated_checksum == stored_checksum:
                status = "VALID"
            else:
                error_message = "Stored and calculated SHA-256 checksums do not match."
        except Exception as error:
            error_message = f"{type(error).__name__}: {error}"

    db.execute(
        """
        UPDATE backups
        SET integrity_status = ?
        WHERE id = ?
        """,
        (status, backup_id),
    )
    db.execute(
        """
        INSERT INTO backup_verifications
            (backup_id, stored_checksum, calculated_checksum, status, error_message)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            backup_id,
            stored_checksum,
            calculated_checksum,
            status,
            error_message,
        ),
    )
    db.commit()

    return {
        "status": status,
        "stored_checksum": stored_checksum,
        "calculated_checksum": calculated_checksum,
        "error_message": error_message,
    }
