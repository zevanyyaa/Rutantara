# Kerangka Terraform Rutantara (tahap akhir, skeleton).
terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}

module "network" {
  source = "./modules/network"
  name   = var.project
  region = var.region
}

module "database" {
  source          = "./modules/database"
  name            = var.project
  subnet_ids      = module.network.private_subnet_ids
  security_groups = module.network.db_security_group_ids
  instance_class  = var.db_instance_class
  # PostgreSQL + PostGIS: gunakan RDS PostgreSQL dan aktifkan ekstensi postgis.
}

# Catatan: aplikasi dijalankan di EKS/Kubernetes (lihat infra/k8s/).
# Modul compute & cache ditambahkan pada tahap implementasi infrastruktur.
