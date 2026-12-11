import sqlite3

from app import create_app


def test_application_backup_integrity_recovery_dashboard_workflow(tmp_path):
    source_directory = tmp_path / "sample-app"
    source_directory.mkdir()
    (source_directory / "index.html").write_text("<h1>Integrated</h1>", encoding="utf-8")
    (source_directory / "config.txt").write_text("enabled=true", encoding="utf-8")

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "restoreproof.db"),
        "PROJECT_ROOT": str(tmp_path),
    })

    with app.test_client() as client:
        registration = client.post(
            "/applications/new",
            data={
                "name": "Integration App",
                "source_directory": str(source_directory),
                "application_type": "web",
                "health_url": "",
                "expected_health_status": "200",
                "required_files": "index.html\nconfig.txt",
            },
            follow_redirects=True,
        )
        assert registration.status_code == 200

        connection = sqlite3.connect(app.config["DATABASE"])
        application_id = connection.execute(
            "SELECT id FROM applications WHERE name = 'Integration App'"
        ).fetchone()[0]
        connection.close()

        backup_response = client.post(
            f"/backups/create/{application_id}",
            follow_redirects=True,
        )
        assert backup_response.status_code == 200

        connection = sqlite3.connect(app.config["DATABASE"])
        backup_record = connection.execute(
            "SELECT id, status, sha256 FROM backups WHERE application_id = ?",
            (application_id,),
        ).fetchone()
        connection.close()
        backup_id, backup_status, checksum = backup_record
        assert backup_status == "SUCCESS"
        assert checksum is not None

        verify_response = client.post(
            f"/backups/{backup_id}/verify",
            follow_redirects=True,
        )
        assert verify_response.status_code == 200
        assert b"VALID" in verify_response.data

        recovery_response = client.post(
            f"/recoveries/create/{backup_id}",
            follow_redirects=True,
        )
        assert recovery_response.status_code == 200
        assert b"Recovery test passed." in recovery_response.data

        connection = sqlite3.connect(app.config["DATABASE"])
        recovery_record = connection.execute(
            "SELECT id, status, backup_integrity_result, "
            "file_verification_result, application_health_result, "
            "duration_seconds "
            "FROM recovery_tests"
        ).fetchone()
        connection.close()
        recovery_id, recovery_status, integrity, files, health, duration = recovery_record
        assert recovery_status == "SUCCESS"
        assert integrity == "VALID"
        assert files == "SUCCESS"
        assert health == "SUCCESS"
        assert duration is not None and duration >= 0

        report_response = client.get(f"/recoveries/{recovery_id}/report")
        assert report_response.status_code == 200
        assert b"Detailed recovery report" in report_response.data
        assert b"Integration App" in report_response.data

        dashboard_response = client.get("/")
        assert dashboard_response.status_code == 200
        assert b"Integration App" in dashboard_response.data
