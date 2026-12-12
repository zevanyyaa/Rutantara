-- Inisialisasi PostGIS untuk Rutantara
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Skema aplikasi (dibuat oleh Alembic); pastikan search_path
ALTER DATABASE rutantara SET search_path TO public;
