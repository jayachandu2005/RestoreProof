resource "terraform_data" "restoreproof_environment" {
  input = {
    environment_name = var.environment_name
    nagios_preview   = var.enable_nagios_preview
  }
}

resource "local_file" "environment_record" {
  filename        = "${path.module}/generated/restoreproof-environment.txt"
  content         = <<-EOT
    RestoreProof local development environment
    Name: ${var.environment_name}
    Nagios preview: ${var.enable_nagios_preview}
    Control plane: Flask/SQLite
  EOT
  file_permission = "0600"
}
