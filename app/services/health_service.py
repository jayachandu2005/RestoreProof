import urllib.error
import urllib.request
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path


def reserve_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@contextmanager
def restored_static_server(
    restored_root: Path,
    expected_status: int = 200,
    timeout_seconds: float = 10.0,
    health_path: str = "/",
):
    restored_root = restored_root.resolve()
    if not restored_root.is_dir():
        yield {
            "status": "FAILED",
            "http_status": None,
            "details": "Restored application directory does not exist.",
            "cleanup": "NOT_STARTED",
        }
        return

    port = reserve_local_port()
    log_path = restored_root / "restoreproof-http.log"
    process = None
    result = {
        "status": "FAILED",
        "http_status": None,
        "details": "",
        "port": port,
        "pid": None,
        "cleanup": "NOT_STARTED",
    }

    try:
        with log_path.open("ab", buffering=0) as startup_log:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "http.server",
                    str(port),
                    "--bind",
                    "127.0.0.1",
                ],
                cwd=str(restored_root),
                stdout=startup_log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                close_fds=True,
            )
            result["pid"] = process.pid

        health_url = f"http://127.0.0.1:{port}{health_path}"
        deadline = time.monotonic() + timeout_seconds
        last_error = None
        while time.monotonic() < deadline:
            if process.poll() is not None:
                startup_error = ""
                try:
                    startup_error = log_path.read_text(encoding="utf-8", errors="replace").strip()
                except OSError:
                    startup_error = ""
                result.update({
                    "status": "FAILED",
                    "details": (
                        f"Temporary server exited during startup "
                        f"(exit code {process.returncode})."
                        + (f" Startup error: {startup_error}" if startup_error else "")
                    ),
                    "cleanup": "COMPLETED",
                })
                yield result
                return

            try:
                request = urllib.request.Request(
                    health_url,
                    method="GET",
                    headers={"User-Agent": "RestoreProof-RecoveredInstance/1.0"},
                )
                with urllib.request.urlopen(request, timeout=1.0) as response:
                    http_status = response.status
                if http_status == expected_status:
                    result.update({
                        "status": "SUCCESS",
                        "http_status": http_status,
                        "details": (
                            f"Recovered instance HTTP status {http_status}; "
                            f"expected {expected_status}; URL {health_url}"
                        ),
                    })
                else:
                    result.update({
                        "status": "FAILED",
                        "http_status": http_status,
                        "details": (
                            f"Recovered instance HTTP status {http_status}; "
                            f"expected {expected_status}; URL {health_url}"
                        ),
                    })
                yield result
                return
            except urllib.error.HTTPError as error:
                result.update({
                    "status": "FAILED",
                    "http_status": error.code,
                    "details": (
                        f"Recovered instance HTTP status {error.code}; "
                        f"expected {expected_status}; URL {health_url}"
                    ),
                })
                yield result
                return
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                last_error = error
                time.sleep(0.1)

        result.update({
            "status": "FAILED",
            "details": (
                f"Temporary server did not become healthy within "
                f"{timeout_seconds:.1f}s"
                + (f": {last_error}" if last_error else "")
            ),
        })
        yield result
    except Exception as error:
        result.update({
            "status": "FAILED",
            "details": f"Could not start temporary recovered server: {type(error).__name__}: {error}",
        })
        yield result
    finally:
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            if process.poll() is not None:
                result["cleanup"] = "COMPLETED"
            else:
                result["cleanup"] = "FAILED"


def check_http_health(application: dict, timeout_seconds: float = 5.0) -> dict:
    if hasattr(application, "keys"):
        health_url = application["health_url"] if "health_url" in application.keys() else None
        expected_value = (
            application["expected_health_status"]
            if "expected_health_status" in application.keys()
            else 200
        )
    else:
        health_url = application.get("health_url")
        expected_value = application.get("expected_health_status", 200)
    if not health_url:
        return {
            "status": "SKIPPED",
            "http_status": None,
            "details": "No HTTP health URL is configured.",
        }

    expected_status = int(expected_value or 200)
    request = urllib.request.Request(
        health_url,
        method="GET",
        headers={"User-Agent": "RestoreProof-HealthCheck/1.0"},
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            http_status = response.status
            details = f"HTTP status {http_status}; expected {expected_status}."
    except urllib.error.HTTPError as error:
        http_status = error.code
        details = f"HTTP status {http_status}; expected {expected_status}."
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        return {
            "status": "FAILED",
            "http_status": None,
            "details": f"HTTP health check could not connect: {error}",
        }

    if http_status == expected_status:
        return {
            "status": "SUCCESS",
            "http_status": http_status,
            "details": details,
        }
    return {
        "status": "FAILED",
        "http_status": http_status,
        "details": details,
    }
