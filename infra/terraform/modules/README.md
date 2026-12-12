# Modul Terraform

Kerangka modul infrastruktur (tahap akhir). Struktur yang direkomendasikan:

- `network/` — VPC, subnet publik/privat, security group.
- `database/` — RDS PostgreSQL + PostGIS, parameter group.
- `cache/` — ElastiCache Redis.
- `compute/` — EKS cluster + node group (aplikasi API/realtime/scheduler/worker).
- `storage/` — S3 untuk backup/arsip, bucket geodata.

Ini adalah skeleton; implementasi lengkap dikerjakan pada tahap 8 (opsional).
