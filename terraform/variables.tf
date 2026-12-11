variable "environment_name" {
  description = "Name of the local RestoreProof development environment."
  type        = string
  default     = "restoreproof-local"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{2,63}$", var.environment_name))
    error_message = "environment_name must be lowercase, 3-64 characters, and use letters, digits, or hyphens."
  }
}

variable "enable_nagios_preview" {
  description = "Marks whether Nagios integration is planned in this environment."
  type        = bool
  default     = false
}
