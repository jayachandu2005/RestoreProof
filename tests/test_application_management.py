import sqlite3

from app import create_app


def make_app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "restoreproof.db"),
    })
    return app


def test_application_registration_lists_actual_record(tmp_path):
    source_directory = tmp_path / "sample-app"
    source_directory.mkdir()
    app = make_app(tmp_path)

    with app.test_client() as client:
        response = client.post(
            "/applications/new",
            data={
                "name": "Nginx Sample",
                "source_directory": str(source_directory),
                "application_type": "web",
                "service_name": "nginx",
                "health_url": "http://127.0.0.1:8080/",
                "required_files": "index.html, nginx.conf",
            },
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"Nginx Sample" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        record = connection.execute(
            "SELECT name, source_directory, application_type, service_name, required_files "
            "FROM applications"
        ).fetchone()
    finally:
        connection.close()

    assert record is not None
    assert record[0] == "Nginx Sample"
    assert record[1] == str(source_directory)
    assert record[2] == "web"
    assert record[3] == "nginx"
    assert record[4] == "index.html\nnginx.conf"


def test_application_edit_updates_record(tmp_path):
    source_directory = tmp_path / "sample-app"
    source_directory.mkdir()
    app = make_app(tmp_path)

    with app.test_client() as client:
        client.post(
            "/applications/new",
            data={
                "name": "Before",
                "source_directory": str(source_directory),
                "application_type": "api",
            },
        )
        connection = sqlite3.connect(app.config["DATABASE"])
        application_id = connection.execute(
            "SELECT id FROM applications WHERE name = 'Before'"
        ).fetchone()[0]
        connection.close()

        response = client.post(
            f"/applications/{application_id}/edit",
            data={
                "name": "After",
                "source_directory": str(source_directory),
                "application_type": "worker",
                "service_name": "sample-worker",
                "health_url": "",
                "required_files": "config.ini",
            },
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"After" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        record = connection.execute(
            "SELECT name, application_type, service_name, required_files "
            "FROM applications WHERE id = ?",
            (application_id,),
        ).fetchone()
    finally:
        connection.close()

    assert record == ("After", "worker", "sample-worker", "config.ini")


def test_application_registration_rejects_missing_directory(tmp_path):
    app = make_app(tmp_path)
    missing_directory = tmp_path / "missing"

    with app.test_client() as client:
        response = client.post(
            "/applications/new",
            data={
                "name": "Invalid",
                "source_directory": str(missing_directory),
                "application_type": "web",
            },
        )

    assert response.status_code == 400
    assert b"Source directory does not exist." in response.data


def test_application_deletion_removes_record(tmp_path):
    source_directory = tmp_path / "sample-app"
    source_directory.mkdir()
    app = make_app(tmp_path)

    with app.test_client() as client:
        client.post(
            "/applications/new",
            data={
                "name": "Delete Me",
                "source_directory": str(source_directory),
                "application_type": "other",
            },
        )
        connection = sqlite3.connect(app.config["DATABASE"])
        application_id = connection.execute(
            "SELECT id FROM applications WHERE name = 'Delete Me'"
        ).fetchone()[0]
        connection.close()

        response = client.post(
            f"/applications/{application_id}/delete",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"No applications have been registered." in response.data


def test_application_deletion_is_blocked_by_backup_record(tmp_path):
    source_directory = tmp_path / "sample-app"
    source_directory.mkdir()
    app = make_app(tmp_path)

    with app.test_client() as client:
        client.post(
            "/applications/new",
            data={
                "name": "Protected",
                "source_directory": str(source_directory),
                "application_type": "web",
            },
        )
        connection = sqlite3.connect(app.config["DATABASE"])
        application_id = connection.execute(
            "SELECT id FROM applications WHERE name = 'Protected'"
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO backups
                (application_id, archive_path, archive_name, status)
            VALUES (?, ?, ?, ?)
            """,
            (application_id, str(tmp_path / "protected.tar"), "protected.tar", "SUCCESS"),
        )
        connection.commit()
        connection.close()

        response = client.post(
            f"/applications/{application_id}/delete",
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"cannot be deleted" in response.data
