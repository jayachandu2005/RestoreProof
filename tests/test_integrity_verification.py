import sqlite3

from app import create_app


def make_app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "restoreproof.db"),
    })


def insert_backup(tmp_path, archive_contents=b"restoreproof", status="SUCCESS"):
    app = make_app(tmp_path)
    source_directory = tmp_path / "source"
    source_directory.mkdir()
    archive_path = tmp_path / "backup.tar.gz"
    archive_path.write_bytes(archive_contents)

    import hashlib

    checksum = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        application_id = connection.execute(
            """
            INSERT INTO applications
                (name, source_directory, application_type)
            VALUES (?, ?, ?)
            """,
            ("Integrity Test", str(source_directory), "web"),
        ).lastrowid
        backup_id = connection.execute(
            """
            INSERT INTO backups
                (application_id, archive_path, archive_name, sha256,
                 size_bytes, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                application_id,
                str(archive_path),
                archive_path.name,
                checksum,
                archive_path.stat().st_size,
                status,
            ),
        ).lastrowid
        connection.commit()
    finally:
        connection.close()
    return app, backup_id, archive_path, checksum


def test_matching_checksum_is_valid(tmp_path):
    app, backup_id, _archive_path, checksum = insert_backup(tmp_path)

    with app.test_client() as client:
        response = client.post(
            f"/backups/{backup_id}/verify",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"VALID" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        backup_status = connection.execute(
            "SELECT integrity_status FROM backups WHERE id = ?", (backup_id,)
        ).fetchone()[0]
        verification = connection.execute(
            "SELECT stored_checksum, calculated_checksum, status "
            "FROM backup_verifications WHERE backup_id = ?",
            (backup_id,),
        ).fetchone()
    finally:
        connection.close()

    assert backup_status == "VALID"
    assert verification == (checksum, checksum, "VALID")


def test_corrupted_backup_is_detected(tmp_path):
    app, backup_id, archive_path, _checksum = insert_backup(tmp_path)
    with archive_path.open("ab") as backup_file:
        backup_file.write(b"corruption")

    with app.test_client() as client:
        response = client.post(
            f"/backups/{backup_id}/verify",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"CORRUPTED" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        status = connection.execute(
            "SELECT integrity_status FROM backups WHERE id = ?", (backup_id,)
        ).fetchone()[0]
        verification_status = connection.execute(
            "SELECT status FROM backup_verifications WHERE backup_id = ?",
            (backup_id,),
        ).fetchone()[0]
    finally:
        connection.close()

    assert status == "CORRUPTED"
    assert verification_status == "CORRUPTED"


def test_missing_backup_is_corrupted(tmp_path):
    app, backup_id, archive_path, _checksum = insert_backup(tmp_path)
    archive_path.unlink()

    with app.test_client() as client:
        response = client.post(
            f"/backups/{backup_id}/verify",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"does not exist" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        result = connection.execute(
            "SELECT calculated_checksum, status, error_message "
            "FROM backup_verifications WHERE backup_id = ?",
            (backup_id,),
        ).fetchone()
    finally:
        connection.close()

    assert result[0] is None
    assert result[1] == "CORRUPTED"
    assert "does not exist" in result[2]
