"""Pengaturan aplikasi berbasis environment (.env)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator, SecretStr, Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict

# Root repositori = dua level di atas folder backend/app/config
BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Konfigurasi global. Semua nilai dapat di-override via .env."""

    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---------- Aplikasi ----------
    app_name: str = "Rutantara"
    app_env: str = "dev"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_root_path: str = ""
    debug: bool = True
    secret_key: str = "dev-secret-change-me-please-32-chars-min"
    log_level: str = "INFO"
    log_json: bool = True

    # ---------- Database ----------
    db_url: str = "sqlite+aiosqlite:///./rutantara.db"
    db_echo: bool = False
    db_pool_size: int = 10
    db_max_overflow: int = 20

    # ---------- Redis ----------
    redis_url: str = "redis://localhost:6379/0"
    redis_cache_ttl: int = 60

    # ---------- Auth ----------
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    password_min_length: int = 8
    argon2_time_cost: int = 2
    argon2_memory_cost: int = 102400
    argon2_parallelism: int = 8
    verify_email_expire_hours: int = 48
    reset_password_expire_minutes: int = 60
    admin_initial_email: str = "admin@rutantara.id"

    # ---------- Email ----------
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@rutantara.id"
    smtp_use_tls: bool = True
    public_base_url: HttpUrl | None = None

    # ---------- Web Push ----------
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@rutantara.id"

    # ---------- CORS & Keamanan ----------
    cors_origins: str = "http://localhost:8000,http://localhost:3000"
    trusted_hosts: str = "localhost,127.0.0.1,rutantara.id"
    rate_limit_default: str = "120/minute"
    rate_limit_auth: str = "10/minute"

    # ---------- Bounding box Indonesia ----------
    idn_min_lat: float = -11.5
    idn_max_lat: float = 6.5
    idn_min_lon: float = 94.5
    idn_max_lon: float = 141.5

    # ---------- Ingesti FDSN ----------
    fdsn_request_limit: int = 20000
    fdsn_split_window_hours: int = 6
    fdsn_timeout: int = 180
    fdsn_retry_attempts: int = 3
    fdsn_retry_backoff_seconds: str = "3,6,9"
    fdsn_request_delay: float = 0.5
    isc_enabled: bool = True
    usgs_enabled: bool = True
    isc_url: str = "https://www.isc.ac.uk/fdsnws/event/1/query"
    usgs_url: str = "https://earthquake.usgs.gov/fdsnws/event/1/query"

    # ---------- Realtime ----------
    bmkg_enabled: bool = True
    bmkg_autogempa_url: str = "https://www.bmkg.go.id/publik/gempa"
    bmkg_terkini_url: str = "https://www.bmkg.go.id/publik/gempa/m5"
    bmkg_dirasakan_url: str = "https://www.bmkg.go.id/publik/gempa/dirasakan"
    bmkg_poll_seconds: int = 45
    usgs_feed_url: str = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson"
    usgs_feed_poll_seconds: int = 60
    realtime_fdsn_enabled: bool = True
    realtime_fdsn_interval_seconds: int = 60
    realtime_fdsn_lookback_hours: int = 24

    # ---------- Public Geohazard Hub (MAGMA / PVMBG) ----------
    magma_config_path: str = "config/magma.json"
    magma_app_id: str = ""
    magma_secret_key: SecretStr = SecretStr("")
    magma_bearer_token: SecretStr = SecretStr("")
    magma_sync_enabled: bool = True
    geohazard_cache_enabled: bool = True
    geohazard_cache_max_mb: int = Field(default=32, ge=1, le=256)
    geohazard_prewarm_enabled: bool = True
    geohazard_prewarm_seconds: int = Field(default=120, ge=60, le=3600)

    # ---------- Deduplikasi ----------
    dedup_time_tolerance_seconds: int = 15
    dedup_coord_tolerance_deg: float = 0.5

    # ---------- Level bencana ----------
    level_besar_mag: float = 6.0
    level_darurat_mag: float = 7.0
    level_besar_depth_km: float = 70.0
    level_darurat_shallow_km: float = 50.0
    level_darurat_near_coast_km: float = 100.0

    # ---------- Tsunami ----------
    tsunami_eta_wave_speed_kmh: float = 720.0
    tsunami_coast_buffer_km: float = 5.0

    # ---------- Routing ----------
    osrm_url: str = "http://localhost:5000"
    # OSRM graph is static per transport mode. Legacy URL serves default profile only.
    osrm_foot_url: str = ""
    osrm_bike_url: str = ""
    osrm_car_url: str = ""
    osrm_timeout: int = 8
    osrm_default_profile: str = "foot"
    osrm_enabled: bool = True
    route_max_alternatives: int = 2
    route_candidate_limit: int = 25
    route_foot_radius_km: float = 2.0
    route_bike_radius_km: float = 4.0
    route_car_radius_km: float = 5.0
    route_tsunami_radius_km: float = 2.0
    route_max_road_factor: float = 2.0
    route_max_detour_ratio: float = 3.0
    route_snap_max_m: float = 75.0
    route_search_timeout: float = 18.0
    route_parallel_requests: int = 4
    route_require_admin_boundary: bool = False
    route_allow_demo_points: bool = False
    dem_path: str = "backend/data/dem"
    building_avoid_enabled: bool = True
    building_buffer_m: float = 25.0
    building_large_area_m2: float = 500.0
    building_large_levels: float = 3.0
    building_large_height_m: float = 12.0
    building_query_max_span_deg: float = 0.12
    building_prefetch_wait_seconds: float = 3.0
    overpass_url: str = "https://overpass-api.de/api/interpreter"
    overpass_fallback_url: str = "https://overpass.kumi.systems/api/interpreter"
    overpass_enabled: bool = True
    overpass_timeout: int = 30

    # ---------- Ruang terbuka OSM (rute gempa) ----------
    # Radius pencarian ruang terbuka & bangunan di sekitar titik pengguna.
    open_area_radius_m: int = Field(default=800, ge=100, le=3000)
    # Bangunan dianggap "tinggi" bila >= tinggi ini (m) atau >= jumlah lantai ini.
    open_area_high_building_m: float = 12.0
    open_area_high_building_levels: float = 4.0
    # Asumsi tinggi per lantai bila tag height tidak ada.
    open_area_meter_per_level: float = 3.0
    open_area_default_levels: float = 2.0
    # Faktor keamanan: jarak ruang terbuka ke bangunan tinggi harus >= faktor x tinggi.
    open_area_safety_factor: float = 1.5
    # Jumlah lokasi teratas yang dikembalikan.
    open_area_top_n: int = Field(default=3, ge=1, le=10)
    # Batas minimal luas ruang terbuka agar layak dipertimbangkan (m2).
    open_area_min_m2: float = 50.0
    # Penalti untuk jembatan/flyover/jalur listrik di dekat ruang terbuka.
    open_area_penalty_bridge: float = 0.25
    open_area_penalty_powerline: float = 0.20
    # Cache data OSM (graph + fitur) dalam detik.
    open_area_cache_ttl_seconds: int = Field(default=86400, ge=300)
    open_area_cache_dir: str = "backend/data/osm/cache"
    open_area_osm_enabled: bool = True
    # Endpoint Overpass tambahan (dipisah koma) yang dicoba bila utama gagal.
    # Endpoint dengan elements kosong / HTML error otomatis dilewati.
    open_area_overpass_endpoints: str = (
        "https://overpass-api.de/api/interpreter,"
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter,"
        "https://overpass.osm.ch/api/interpreter,"
        "https://overpass.kumi.systems/api/interpreter"
    )
    open_area_overpass_timeout: int = Field(default=30, ge=10, le=180)

    # ---------- Alert ----------
    alert_throttle_seconds: int = 120
    alert_dedup_window_seconds: int = 600
    alert_max_retries: int = 3
    alert_retry_backoff_seconds: str = "5,30,120"

    # ---------- Live location ----------
    live_location_ttl_seconds: int = 300
    live_location_retention_hours: int = 24
    live_location_min_level: str = "besar"

    # ---------- Scheduler ----------
    scheduler_timezone: str = "Asia/Jakarta"
    daily_update_hour: int = 1

    # ---------- Observability ----------
    metrics_enabled: bool = True
    prometheus_port: int = 9100

    # ---------- Frontend ----------
    frontend_dir: str = "frontend"
    static_cache_max_age: int = 3600

    # ---------------------------------------------------------------
    # Validators & helpers
    # ---------------------------------------------------------------
    @field_validator("jwt_algorithm")
    @classmethod
    def _valid_jwt_alg(cls, v: str) -> str:
        allowed = {"HS256", "HS384", "HS512"}
        if v not in allowed:
            raise ValueError(f"jwt_algorithm harus salah satu {allowed}")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def trusted_host_list(self) -> list[str]:
        return [h.strip() for h in self.trusted_hosts.split(",") if h.strip()]

    @property
    def fdsn_backoff_list(self) -> list[float]:
        return [float(x) for x in self.fdsn_retry_backoff_seconds.split(",") if x.strip()]

    @property
    def alert_backoff_list(self) -> list[float]:
        return [float(x) for x in self.alert_retry_backoff_seconds.split(",") if x.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.db_url.startswith("sqlite")

    @property
    def is_production(self) -> bool:
        return self.app_env == "prod"

    @property
    def data_dir(self) -> Path:
        return BACKEND_DIR / "data"

    @property
    def geo_dir(self) -> Path:
        return self.data_dir / "geo"

    @property
    def frontend_path(self) -> Path:
        p = Path(self.frontend_dir)
        return p if p.is_absolute() else (REPO_ROOT / p)

    @property
    def idn_bbox(self) -> tuple[float, float, float, float]:
        """(min_lon, min_lat, max_lon, max_lat)."""
        return (self.idn_min_lon, self.idn_min_lat, self.idn_max_lon, self.idn_max_lat)


@lru_cache
def get_settings() -> Settings:
    """Cache settings agar hanya dibaca sekali."""
    return Settings()
