# RestoreProof Demonstration

## 1. Start the application

From PowerShell:

```powershell
cd D:\RESTOREPROOF
.\\.venv\\Scripts\\python.exe run.py
```

Open <http://127.0.0.1:5000/>.

## 2. Register the sample application

Create a temporary source directory containing `index.html` and `config.txt`.
Register the directory through Applications.

## 3. Create and verify a backup

Open Backups, select the application, and create the archive. Open verification
for the resulting backup and confirm `VALID`.

## 4. Demonstrate corruption

Append one byte to the downloaded archive copy and run verification again.
Confirm the result is `CORRUPTED`.

## 5. Recover successfully

Run recovery on an unchanged backup. Confirm the recovery directory, required
files, integrity status, duration, and final status.

For a static or web application containing `index.html`, RestoreProof automatically
starts a temporary HTTP server bound only to `127.0.0.1` and uses the recovered
directory as the server working directory. It checks the actual recovered instance,
records the HTTP result and process cleanup state, and terminates only that temporary
process. The original application directory is never started or modified.

## 6. Open the report

Select View in recovery history and explain the backup ID, recovery ID,
timestamps, integrity result, file result, health result, duration, and failures.

## 7. Explain unavailable automation

Terraform planning is demonstrated locally. Ansible and Nagios configuration
files exist, but live package installation remains environment-dependent.
