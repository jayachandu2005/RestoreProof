# RestoreProof Terraform Configuration

This module defines a **local development marker** for RestoreProof. It does not
create cloud resources, virtual machines, paid infrastructure, or external
services.

## Resources

- `terraform_data.restoreproof_environment`: stores environment inputs in
  Terraform state.
- `local_file.environment_record`: plans creation of a local text file under
  `terraform/generated/` with restricted file permissions.

## Workflow

Run commands from `D:\RESTOREPROOF\terraform` in PowerShell:

```powershell
terraform init
terraform fmt
terraform validate
terraform plan -out=restoreproof.tfplan
```

Do not run `terraform apply` or `terraform destroy` unless the user explicitly
approves that operation after reviewing the plan.
