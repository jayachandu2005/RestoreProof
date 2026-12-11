import threading
import os
import subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.services.health_service import (
    check_http_health,
    restored_static_server,
)


def start_health_server(status_code):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status_code)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, _format, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}/health"


def test_http_health_accepts_configured_status():
    server, health_url = start_health_server(200)
    try:
        result = check_http_health({
            "health_url": health_url,
            "expected_health_status": 200,
        })
    finally:
        server.shutdown()
        server.server_close()

    assert result["status"] == "SUCCESS"
    assert result["http_status"] == 200


def test_http_health_rejects_unexpected_status():
    server, health_url = start_health_server(503)
    try:
        result = check_http_health({
            "health_url": health_url,
            "expected_health_status": 200,
        })
    finally:
        server.shutdown()
        server.server_close()

    assert result["status"] == "FAILED"
    assert result["http_status"] == 503
    assert "expected 200" in result["details"]


def test_missing_health_url_is_skipped():
    result = check_http_health({
        "health_url": None,
        "expected_health_status": 200,
    })

    assert result["status"] == "SKIPPED"
    assert result["http_status"] is None


def test_restored_static_server_starts_and_is_cleaned_up(tmp_path):
    restored_root = tmp_path / "restored-app"
    restored_root.mkdir()
    (restored_root / "index.html").write_text(
        "<h1>Recovered instance</h1>",
        encoding="utf-8",
    )

    with restored_static_server(restored_root, expected_status=200) as result:
        assert result["status"] == "SUCCESS"
        assert result["http_status"] == 200
        assert "127.0.0.1:" in result["details"]
        process_pid = result["pid"]
        assert process_pid is not None

    assert result["cleanup"] == "COMPLETED"
    if os.name != "nt":
        assert subprocess.Popen(
            ["ps", "-p", str(process_pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).wait() != 0


def test_restored_static_server_reports_failed_start(monkeypatch, tmp_path):
    restored_root = tmp_path / "restored-app"
    restored_root.mkdir()

    class FailedProcess:
        pid = 123456
        returncode = 2

        def poll(self):
            return self.returncode

    monkeypatch.setattr(
        "app.services.health_service.subprocess.Popen",
        lambda *args, **kwargs: FailedProcess(),
    )

    with restored_static_server(restored_root) as result:
        assert result["status"] == "FAILED"
        assert "exited during startup" in result["details"]
        assert "2" in result["details"]
        assert result["cleanup"] == "COMPLETED"


def test_restored_static_server_reports_unhealthy_http(tmp_path):
    restored_root = tmp_path / "restored-app"
    restored_root.mkdir()
    (restored_root / "index.html").write_text("<h1>Recovered</h1>", encoding="utf-8")

    with restored_static_server(
        restored_root,
        expected_status=200,
        health_path="/missing-page.html",
    ) as result:
        assert result["status"] == "FAILED"
        assert result["http_status"] == 404
        assert "expected 200" in result["details"]

    assert result["cleanup"] == "COMPLETED"
