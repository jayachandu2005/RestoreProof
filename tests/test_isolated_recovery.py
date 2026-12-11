import hashlib
import io
import sqlite3
import tarfile

from app import create_app


def make_app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "restoreproof.db"),
        "PROJECT_ROOT": str(tmp_path),
    })


def insert_application_and_backup(tmp_path, archive_path, required_files="index.html"):
    app = make_app(tmp_path)
    source_directory = tmp_path / "sample-app"
    source_directory.mkdir()

    checksum = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        application_id = connection.execute(
            """
            INSERT INTO applications
                (name, source_directory, application_type, required_files)
            VALUES (?, ?, ?, ?)
            """,
            ("Recovered App", str(source_directory), "web", required_files),
        ).lastrowid
        backup_id = connection.execute(
            """
            INSERT INTO backups
                (application_id, archive_path, archive_name, sha256,
                 size_bytes, status)
            VALUES (?, ?, ?, ?, ?, 'SUCCESS')
            """,
            (
                application_id,
                str(archive_path),
                archive_path.name,
                checksum,
                archive_path.stat().st_size,
            ),
        ).lastrowid
        connection.commit()
    finally:
        connection.close()
    return app, backup_id


def create_archive(tmp_path, name="backup.tar.gz", members=None):
    archive_path = tmp_path / name
    with tarfile.open(archive_path, "w:gz") as archive:
        for member_name, content in (members or {"sample-app/index.html": "<h1>OK</h1>"}).items():
            data = content.encode("utf-8")
            member = tarfile.TarInfo(member_name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    return archive_path


def test_successful_isolated_recovery(tmp_path):
    archive_path = create_archive(tmp_path)
    app, backup_id = insert_application_and_backup(tmp_path, archive_path)

    with app.test_client() as client:
        response = client.post(
            f"/recoveries/create/{backup_id}",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"Recovery test passed." in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        record = connection.execute(
            "SELECT recovery_directory, backup_integrity_result, "
            "file_verification_result, status, duration_seconds "
            "FROM recovery_tests"
        ).fetchone()
    finally:
        connection.close()

    assert record is not None
    assert record[1] == "VALID"
    assert record[2] == "SUCCESS"
    assert record[3] == "SUCCESS"
    assert record[4] is not None and record[4] >= 0

    recovery_directory = tmp_path / "recovery"
    assert recovery_directory.exists()
    recovered_file = next(recovery_directory.glob("**/index.html"))
    assert recovered_file.read_text(encoding="utf-8") == "<h1>OK</h1>"


def test_corrupted_backup_blocks_restoration(tmp_path):
    archive_path = create_archive(tmp_path)
    app, backup_id = insert_application_and_backup(tmp_path, archive_path)
    with archive_path.open("ab") as backup_file:
        backup_file.write(b"corrupt")

    with app.test_client() as client:
        response = client.post(
            f"/recoveries/create/{backup_id}",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"integrity is CORRUPTED" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        record = connection.execute(
            "SELECT backup_integrity_result, status, failure_details "
            "FROM recovery_tests"
        ).fetchone()
    finally:
        connection.close()

    assert record[0] == "CORRUPTED"
    assert record[1] == "FAILED"
    assert "integrity" in record[2]


def test_missing_required_file_fails_recovery(tmp_path):
    archive_path = create_archive(tmp_path, members={"sample-app/README.txt": "No index"})
    app, backup_id = insert_application_and_backup(
        tmp_path,
        archive_path,
        required_files="index.html",
    )

    with app.test_client() as client:
        response = client.post(
            f"/recoveries/create/{backup_id}",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"Missing required restored files" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        record = connection.execute(
            "SELECT file_verification_result, status, failure_details "
            "FROM recovery_tests"
        ).fetchone()
    finally:
        connection.close()

    assert record[0] == "FAILED"
    assert record[1] == "FAILED"
    assert "index.html" in record[2]


def test_archive_path_traversal_is_rejected(tmp_path):
    archive_path = create_archive(
        tmp_path,
        members={"../outside.txt": "should not be extracted"},
    )
    app, backup_id = insert_application_and_backup(
        tmp_path,
        archive_path,
        required_files="index.html",
    )

    with app.test_client() as client:
        response = client.post(
            f"/recoveries/create/{backup_id}",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"Archive path traversal detected" in response.data
    assert not (tmp_path / "outside.txt").exists()
