variable "region" {
  description = "Region AWS"
  type        = string
  default     = "ap-southeast-3"
}

variable "project" {
  description = "Nama proyek"
  type        = string
  default     = "rutantara"
}

variable "db_instance_class" {
  description = "Kelas instance RDS PostgreSQL (PostGIS)"
  type        = string
  default     = "db.t4g.medium"
}
