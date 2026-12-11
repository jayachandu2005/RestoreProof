# RestoreProof Architecture

```text
User
  |
  v
Flask UI and routes
  |
  +--> Application management
  +--> SQLite database
  +--> Backup and SHA-256 services
  +--> Isolated recovery service
  +--> HTTP health service
  +--> Recovery reports
  +--> Nagios CSV status import

Linux automation layer
  +--> Terraform local development marker
  +--> Ansible inventory and playbooks
  +--> Ubuntu/WSL Nginx sample
  +--> Nagios host/service configuration
```

## Components

- Flask is the control-plane web application.
- SQLite stores all application and operational records.
- Python creates and extracts archives and performs integrity and health checks.
- Backup archives remain below `backups/<application>/`.
- Recovery content remains below `recovery/<application>/<recovery-id>/`.
- Terraform describes one local marker only; it creates no cloud infrastructure.
- Ansible prepares Linux hosts and configures a sample Nginx service.
- Nagios performs optional Linux monitoring; RestoreProof imports externally
  generated status data for display.

## Actual Recovered-Instance Workflow

1. Integrity verification succeeds and a unique recovery directory is created.
2. The archive is safely extracted below that recovery directory.
3. Restored required files are validated.
4. For a `static` or `web` application containing `index.html`, RestoreProof
   reserves a loopback port and starts `python -m http.server` with the restored
   application root as its working directory.
5. HTTP health verification requests `http://127.0.0.1:<port>/`.
6. Startup output, HTTP status, and failure details are recorded in the recovery
   result.
7. RestoreProof terminates and waits for the temporary process; it never targets
   the original application process or directory.
