import csv
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path

STATUS_FILE = Path("/var/lib/nagios4/status.dat")
OUTPUT_FILE = Path("/mnt/d/RESTOREPROOF/nagios/restoreproof-status.csv")
TARGET_HOST = "restoreproof-wsl"

HOST_STATES = {
    0: "OK",
    1: "DOWN",
    2: "DOWN",
}

SERVICE_STATES = {
    0: "OK",
    1: "WARNING",
    2: "CRITICAL",
    3: "UNKNOWN",
}


def parse_blocks(content, block_type):
    pattern = rf"(?m)^{block_type}\s*\{{(.*?)^[ \t]*\}}"
    for match in re.finditer(pattern, content, re.DOTALL):
        fields = {}
        for line in match.group(1).splitlines():
            if "=" in line:
                key, value = line.strip().split("=", 1)
                fields[key] = value
        yield fields


def checked_time(timestamp):
    if not timestamp or timestamp == "0":
        return ""
    return datetime.fromtimestamp(int(timestamp)).astimezone().isoformat(
        timespec="seconds"
    )


def main():
    if not STATUS_FILE.is_file():
        raise SystemExit(f"Nagios status file not found: {STATUS_FILE}")

    content = STATUS_FILE.read_text(encoding="utf-8")
    rows = []

    for host in parse_blocks(content, "hoststatus"):
        if host.get("host_name") != TARGET_HOST:
            continue

        state = int(host.get("current_state", 3))
        rows.append({
            "check_name": "restoreproof-host",
            "host_name": TARGET_HOST,
            "service_name": "Host Availability",
            "status": HOST_STATES.get(state, "UNKNOWN"),
            "details": host.get("plugin_output", ""),
            "checked_at": checked_time(host.get("last_check")),
        })

    for service in parse_blocks(content, "servicestatus"):
        if service.get("host_name") != TARGET_HOST:
            continue

        name = service.get("service_description", "unknown")
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        state = int(service.get("current_state", 3))

        rows.append({
            "check_name": f"restoreproof-{slug}",
            "host_name": TARGET_HOST,
            "service_name": name,
            "status": SERVICE_STATES.get(state, "UNKNOWN"),
            "details": service.get("plugin_output", ""),
            "checked_at": checked_time(service.get("last_check")),
        })

    if not rows:
        raise SystemExit(f"No Nagios checks found for {TARGET_HOST}")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary_path = tempfile.mkstemp(
        prefix="restoreproof-status-",
        suffix=".tmp",
        dir=OUTPUT_FILE.parent,
        text=True,
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(
                output,
                fieldnames=[
                    "check_name",
                    "host_name",
                    "service_name",
                    "status",
                    "details",
                    "checked_at",
                ],
            )
            writer.writeheader()
            writer.writerows(rows)

        os.chmod(temporary_path, 0o644)
        os.replace(temporary_path, OUTPUT_FILE)
    except Exception:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)
        raise

    print(f"Exported {len(rows)} actual Nagios checks.")
    print(f"CSV file: {OUTPUT_FILE}")
    for row in rows:
        print(f"{row['service_name']}: {row['status']}")


if __name__ == "__main__":
    main()
