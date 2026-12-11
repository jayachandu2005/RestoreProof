import sqlite3
import tarfile

from app import create_app
from app.services.backup_service import calculate_sha256


def make_app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "restoreproof.db"),
    })


def insert_application(tmp_path, name="Sample", source_directory=None):
    app = make_app(tmp_path)
    if source_directory is None:
        source_directory = tmp_path / "sample-source"
        source_directory.mkdir(exist_ok=True)

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        cursor = connection.execute(
            """
            INSERT INTO applications
                (name, source_directory, application_type)
            VALUES (?, ?, ?)
            """,
            (name, str(source_directory), "web"),
        )
        application_id = cursor.lastrowid
        connection.commit()
    finally:
        connection.close()
    return app, application_id


def test_manual_backup_creates_archive_metadata_and_checksum(tmp_path):
    source_directory = tmp_path / "sample-source"
    source_directory.mkdir()
    (source_directory / "index.html").write_text("<h1>Restored</h1>", encoding="utf-8")
    app, application_id = insert_application(tmp_path, source_directory=source_directory)

    with app.test_client() as client:
        response = client.post(
            f"/backups/create/{application_id}",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"Backup created" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        backup = connection.execute(
            """
            SELECT archive_path, archive_name, sha256, size_bytes, status
            FROM backups WHERE application_id = ?
            """,
            (application_id,),
        ).fetchone()
    finally:
        connection.close()

    assert backup is not None
    archive_path, archive_name, stored_checksum, size_bytes, status = backup
    assert status == "SUCCESS"
    assert archive_name.endswith(".tar.gz")
    assert size_bytes > 0

    from pathlib import Path

    archive_path = Path(archive_path)
    assert archive_path.is_file()
    assert stored_checksum == calculate_sha256(archive_path)
    assert size_bytes == archive_path.stat().st_size

    with tarfile.open(archive_path, "r:gz") as archive:
        names = archive.getnames()
    assert any(name.endswith("index.html") for name in names)


def test_failed_backup_is_recorded(tmp_path):
    missing_directory = tmp_path / "missing-source"
    app, application_id = insert_application(
        tmp_path,
        name="Missing",
        source_directory=missing_directory,
    )

    with app.test_client() as client:
        response = client.post(
            f"/backups/create/{application_id}",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"Backup failed" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        record = connection.execute(
            "SELECT status, size_bytes, error_message FROM backups "
            "WHERE application_id = ?",
            (application_id,),
        ).fetchone()
    finally:
        connection.close()

    assert record is not None
    assert record[0] == "FAILED"
    assert record[1] == 0
    assert "does not exist" in record[2]
