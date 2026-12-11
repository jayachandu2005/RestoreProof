output "environment_name" {
  description = "Configured local environment name."
  value       = var.environment_name
}

output "environment_record_path" {
  description = "Path that would be created after an approved apply."
  value       = local_file.environment_record.filename
}

output "nagios_preview_enabled" {
  description = "Whether Nagios integration is marked for preview."
  value       = var.enable_nagios_preview
}
