from pathlib import Path
from urllib.parse import urlparse


APPLICATION_TYPES = ("web", "api", "worker", "static", "other")


class ApplicationValidationError(ValueError):
    pass


def validate_application(data: dict) -> dict:
    name = str(data.get("name", "")).strip()
    source_directory = str(data.get("source_directory", "")).strip()
    application_type = str(data.get("application_type", "")).strip().lower()
    service_name = str(data.get("service_name", "")).strip()
    health_url = str(data.get("health_url", "")).strip()
    required_files = str(data.get("required_files", "")).strip()
    expected_health_status = str(
        data.get("expected_health_status", "200")
    ).strip()

    if not name:
        raise ApplicationValidationError("Application name is required.")
    if len(name) > 100:
        raise ApplicationValidationError("Application name must be 100 characters or fewer.")
    if not source_directory:
        raise ApplicationValidationError("Source directory is required.")

    source_path = Path(source_directory).expanduser()
    if not source_path.is_absolute():
        raise ApplicationValidationError("Source directory must be an absolute path.")
    if not source_path.exists():
        raise ApplicationValidationError("Source directory does not exist.")
    if not source_path.is_dir():
        raise ApplicationValidationError("Source directory must point to a directory.")

    if application_type not in APPLICATION_TYPES:
        raise ApplicationValidationError("Select a valid application type.")

    if health_url:
        parsed = urlparse(health_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ApplicationValidationError("Health URL must be a complete HTTP or HTTPS URL.")
    try:
        expected_status = int(expected_health_status or "200")
    except ValueError as error:
        raise ApplicationValidationError(
            "Expected HTTP status must be an integer."
        ) from error
    if expected_status < 100 or expected_status > 599:
        raise ApplicationValidationError(
            "Expected HTTP status must be between 100 and 599."
        )

    return {
        "name": name,
        "source_directory": str(source_path),
        "application_type": application_type,
        "service_name": service_name or None,
        "health_url": health_url or None,
        "expected_health_status": expected_status,
        "required_files": split_required_files(required_files) or None,
    }


def split_required_files(value: str | None) -> str:
    if not value:
        return ""
    return "\n".join(
        item.strip()
        for item in value.replace(",", "\n").splitlines()
        if item.strip()
    )
