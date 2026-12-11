import sys
import subprocess
from pathlib import Path

PROJECT_ROOT = Path("/mnt/d/RESTOREPROOF")

sys.path.insert(0, str(PROJECT_ROOT))

from app.services.monitoring_service import import_nagios_csv


def main():
    exporter = PROJECT_ROOT / "nagios" / "export_status.py"
    database = PROJECT_ROOT / "instance" / "restoreproof.db"
    csv_file = PROJECT_ROOT / "nagios" / "restoreproof-status.csv"

    print("===== RESTOREPROOF NAGIOS SYNC =====")

    # Export the latest actual Nagios monitoring data.
    subprocess.run(
        [sys.executable, str(exporter)],
        cwd=PROJECT_ROOT,
        check=True,
    )

    # Import the exported records into RestoreProof SQLite.
    imported = import_nagios_csv(database, csv_file)

    print(f"Successfully synchronized {imported} Nagios records.")
    print("===== SYNC COMPLETED =====")


if __name__ == "__main__":
    main()
