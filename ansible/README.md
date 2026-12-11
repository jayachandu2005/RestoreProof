# RestoreProof Ansible Automation

Ansible is the Linux configuration-management control plane. It manages Ubuntu
prerequisites, Nginx, and verification tasks. The Flask application remains
responsible for database-backed backup and recovery workflows.

## Files

- `ansible.cfg`: project-local Ansible behavior.
- `inventory.ini`: local WSL inventory.
- `group_vars/restoreproof.yml`: Linux paths and Nginx variables.
- `playbooks/environment.yml`: installs and verifies prerequisites.
- `playbooks/nginx.yml`: configures the sample Nginx application.
- `playbooks/verify.yml`: verifies the health endpoint.
- `playbooks/site.yml`: runs all playbooks in sequence.

## Phase 9 execution

Run syntax checks in Ubuntu/WSL:

```bash
cd /mnt/d/RESTOREPROOF/ansible
ansible-playbook -i inventory.ini playbooks/site.yml --syntax-check
```

Package installation and Nginx configuration require a separate approved
execution and may prompt for `sudo`.
