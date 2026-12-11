import csv
import sqlite3

from app import create_app
from app.services.monitoring_service import import_nagios_csv

def make_app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "restoreproof.db"),
    })


def test_monitoring_page_starts_unavailable_without_fake_status(tmp_path):
    app = make_app(tmp_path)

    with app.test_client() as client:
        response = client.get("/monitoring/")

    assert response.status_code == 200
    assert b"No monitoring results have been imported" in response.data


def test_monitoring_csv_import_persists_actual_status(tmp_path):
    app = make_app(tmp_path)
    status_file = tmp_path / "status.csv"
    with status_file.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=["check_name", "host_name", "service_name", "status", "details", "checked_at"],
        )
        writer.writeheader()
        writer.writerow({
            "check_name": "nginx",
            "host_name": "restoreproof-wsl",
            "service_name": "Nginx Service",
            "status": "OK",
            "details": "HTTP 200",
            "checked_at": "2026-11-29T21:30:00Z",
        })

    with app.test_client() as client:
        response = client.post(
            "/monitoring/import-status",
            data={"status_file": str(status_file)},
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"Nginx Service" in response.data
    assert b"OK" in response.data

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        record = connection.execute(
            "SELECT host_name, service_name, status, details, source "
            "FROM monitoring_status"
        ).fetchone()
    finally:
        connection.close()

    assert record == (
        "restoreproof-wsl",
        "Nginx Service",
        "OK",
        "HTTP 200",
        "NAGIOS",
    )


def test_monitoring_import_rejects_missing_file(tmp_path):
    app = make_app(tmp_path)

    with app.test_client() as client:
        response = client.post(
            "/monitoring/import-status",
            data={"status_file": str(tmp_path / "missing.csv")},
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"Nagios status file was not found" in response.data

def test_monitoring_service_updates_existing_check_without_duplicates(tmp_path):
    app = make_app(tmp_path)
    status_file = tmp_path / "status.csv"

    def write_status(status, details):
        with status_file.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(
                output,
                fieldnames=[
                    "check_name", "host_name", "service_name",
                    "status", "details", "checked_at",
                ],
            )
            writer.writeheader()
            writer.writerow({
                "check_name": "nginx",
                "host_name": "restoreproof-wsl",
                "service_name": "Nginx Health",
                "status": status,
                "details": details,
                "checked_at": "2026-11-30T07:00:00Z",
            })

    write_status("OK", "HTTP 200")
    first_count = import_nagios_csv(app.config["DATABASE"], status_file)

    write_status("WARNING", "Slow response")
    second_count = import_nagios_csv(app.config["DATABASE"], status_file)

    connection = sqlite3.connect(app.config["DATABASE"])
    try:
        records = connection.execute(
            "SELECT COUNT(*), status, details FROM monitoring_status"
        ).fetchone()
    finally:
        connection.close()

    assert first_count == 1
    assert second_count == 1
    assert records == (1, "WARNING", "Slow response")


def test_monitoring_service_rejects_invalid_csv_headers(tmp_path):
    app = make_app(tmp_path)
    status_file = tmp_path / "invalid.csv"
    status_file.write_text("name,state\nnginx,OK\n", encoding="utf-8")

    try:
        import_nagios_csv(app.config["DATABASE"], status_file)
        assert False, "Expected invalid CSV headers to be rejected"
    except ValueError as error:
        assert "CSV headers must include" in str(error)
