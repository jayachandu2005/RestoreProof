import sqlite3

from app import create_app


def test_app_starts_and_database_schema_is_created(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "restoreproof.db"),
    })

    with app.test_client() as client:
        response = client.get("/")

    assert response.status_code == 200
    assert b"Recovery Dashboard" in response.data
    assert b"No backup activity recorded." in response.data
    assert b"No recovery activity recorded." in response.data

    database_path = app.config["DATABASE"]
    connection = sqlite3.connect(database_path)
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    finally:
        connection.close()

    assert {"applications", "backups", "backup_verifications", "recovery_tests"} <= tables

