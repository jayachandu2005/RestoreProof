# RestoreProof

**Automated Backup Recovery Verification System**

RestoreProof is a local Flask and SQLite application that automates backup creation, integrity verification, isolated recovery, and recovery-health reporting. It also integrates Linux infrastructure automation and monitoring using Terraform, Ansible, Nginx, and Nagios Core.

## Features

- Application registration and backup management.
- Gzip/TAR archive creation.
- SHA-256 backup integrity verification.
- Isolated recovery without overwriting original application files.
- Required-file verification after recovery.
- Temporary HTTP health checks for recovered web applications.
- Recovery duration measurement and detailed reports.
- SQLite-based monitoring status storage.
- Nagios monitoring data export and synchronization.
- Ansible-based Linux environment and Nginx configuration.
- Terraform-based local environment configuration.

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, Flask |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript, Bootstrap |
| Backup and recovery | TAR, SHA-256, Python |
| Infrastructure as Code | Terraform |
| Configuration management | Ansible |
| Monitoring | Nagios Core |
| Web server | Nginx |
| Operating environment | Windows 11, Ubuntu/WSL2 |
| Testing | Pytest |

## Requirements

### Core application
- Windows 11 or Ubuntu Linux
- Python 3.13 or newer
- Git

### Optional infrastructure integrations
- Ubuntu/WSL2
- Terraform
- Ansible
- Nagios Core
- Nginx
- systemd

Docker Desktop is optional and is not required for the current local backup and recovery workflow.

## Windows Setup

Open PowerShell in `D:\RESTOREPROOF`.

Create a virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the application:

```powershell
.\.venv\Scripts\python.exe run.py
```

Open:

<http://127.0.0.1:5000/>

Set a development secret explicitly if needed:

```powershell
$env:RESTOREPROOF_SECRET_KEY = "replace-with-a-private-development-secret"
```

## Ubuntu/WSL Setup

Open the Ubuntu terminal and navigate to the project:

```bash
cd /mnt/d/RESTOREPROOF
```

Activate the Python virtual environment:

```bash
source /home/jayac/restoreproof-venv/bin/activate
```

Install project dependencies if required:

```bash
python3 -m pip install -r requirements.txt
```

Start the application:

```bash
python run.py
```

Open:

<http://127.0.0.1:5000/>

The current WSL automation scripts use `/mnt/d/RESTOREPROOF` as the project root. Update their configured paths if the project is moved.

## Testing

Run the complete test suite from the project root with the WSL virtual environment activated:

```bash
python3 -m pytest -v
```

**Latest verified result:** 27 tests passed.

## Main Backup and Recovery Workflow

1. Register an application using its existing absolute source directory.
2. Create a compressed TAR backup.
3. Calculate and store the SHA-256 checksum.
4. Verify backup integrity.
5. Start an isolated recovery test.
6. Extract files into a separate recovery directory.
7. Verify required files.
8. For supported `static` or `web` applications containing `index.html`, start a temporary loopback-only HTTP server using the recovered directory.
9. Verify HTTP health and record startup, health-check, cleanup, and recovery-duration results.
10. View the detailed recovery report.

The original application directory is not used as a recovery target.

## Infrastructure Automation

### Terraform

The Terraform configuration is located in `terraform/`.

It uses the Terraform local provider and `terraform_data` to describe a local development environment.

Run:

```bash
cd /mnt/d/RESTOREPROOF/terraform
terraform init
terraform validate
terraform plan
terraform apply
```

The current configuration creates two local resources and a generated environment record. It does not provision cloud infrastructure, virtual machines, or paid services.

The current configuration was successfully applied and a subsequent plan reported no changes.

### Ansible

The Ansible configuration is located in `ansible/`.

The playbooks provide:

- Linux package and environment preparation.
- Sample Nginx application configuration.
- Nginx site activation.
- HTTP health verification.

Run the complete site playbook in the configured Ubuntu/WSL environment:

```bash
sudo /usr/bin/ansible-playbook \
-i /mnt/d/RESTOREPROOF/ansible/inventory.ini \
/mnt/d/RESTOREPROOF/ansible/playbooks/site.yml \
-e ansible_become=false \
-e ansible_python_interpreter=/usr/bin/python3
```

The complete playbook was executed successfully with 13 OK and 0 failed tasks.

### Nginx

Two separate Nginx demonstrations were verified:

| Port | Purpose |
|---|---|
| 8080 | Manually configured Nginx site serving the recovered demonstration application |
| 8081 | Ansible-managed sample application and `/health` endpoint |

Both sites returned HTTP 200 during verification.

The port 8080 recovery demonstration uses the recovered files, while the port 8081 site demonstrates Ansible-managed Nginx configuration.

## Nagios Monitoring Integration

Nagios Core monitors the RestoreProof Ubuntu/WSL environment.

The configured monitoring checks are:

1. Host availability.
2. CPU load.
3. Disk utilization.
4. Nginx health.

The project includes a Python exporter:

```text
nagios/export_status.py
```

It reads the actual Nagios status file and exports monitoring results to:

```text
nagios/restoreproof-status.csv
```

RestoreProof imports those records into its SQLite `monitoring_status` table through:

```text
automation/sync_nagios.py
```

A systemd oneshot service and five-minute systemd timer automate the synchronization.

Check the timer:

```bash
sudo systemctl status restoreproof-nagios-sync.timer
```

Check the latest synchronization logs:

```bash
sudo journalctl -u restoreproof-nagios-sync.service -n 30 --no-pager
```

The configured timer has been enabled and an automatic execution has been verified. It runs only while the Ubuntu/WSL environment is running.

Nagios dashboard:

<http://localhost/nagios4/cgi-bin/status.cgi?host=all>

The current integration uses scheduled CSV export and import. It does not use a direct live-polling API from Flask.

## Security Considerations

- Recovery extraction rejects absolute paths, traversal paths, and archive links.
- Original application directories are never restoration targets.
- Recovery takes place in isolated directories.
- Subprocess execution uses argument lists rather than shell command construction.
- Monitoring values are imported from actual Nagios results.
- Nagios status access is restricted through Linux permissions.
- This project is intended as a local development and academic demonstration, not a production multi-user service.

## Project Status

**Current phase:** Phase 13 – Infrastructure Integration and Automation

Verified results:

- Flask application and backup/recovery workflow implemented.
- Terraform local configuration applied successfully.
- Ansible complete site playbook executed successfully.
- Recovered demonstration application served through Nginx.
- Nagios Core monitoring four checks.
- Nagios-to-SQLite synchronization automated with systemd.
- Latest full Pytest suite: **27 passed**.

For detailed phase history and verification results, see [`PROJECT_STATUS.md`](PROJECT_STATUS.md).