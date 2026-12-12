"""Entry point API Rutantara (FastAPI)."""

from __future__ import annotations

from contextlib import asynccontextmanager, suppress
import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import __version__
from app.api.v1.router import api_router
from app.api.ws import ws_router
from app.config.logging_conf import configure_logging, get_logger
from app.config.settings import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import RequestContextMiddleware, SecurityHeadersMiddleware

configure_logging()
log = get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("app_start", versi=__version__, env=settings.app_env)
    if settings.app_env != "prod" and settings.is_sqlite:
        # Mode dev SQLite: pastikan tabel ada (produksi pakai Alembic)
        try:
            from app.db.session import init_models

            await init_models()
        except Exception:  # noqa: BLE001
            log.exception("init_models_gagal")
    warmer = None
    if settings.geohazard_prewarm_enabled:
        from app.api.v1.public.geohazard import service
        async def warm_public_feeds():
            while True:
                try:
                    await service().dashboard()
                except Exception:
                    log.warning("geohazard_prewarm_failed")
                await asyncio.sleep(settings.geohazard_prewarm_seconds)
        warmer = asyncio.create_task(warm_public_feeds())
    try:
        yield
    finally:
        if warmer:
            warmer.cancel()
            with suppress(asyncio.CancelledError):
                await warmer
    from app.db.session import dispose_engine

    await dispose_engine()
    log.info("app_stop")


app = FastAPI(
    title="Rutantara API",
    description=(
        "Platform pemantauan gempa dan bahaya geologi Indonesia. "
        "Bukan sistem peringatan resmi; rujukan resmi BMKG, PVMBG, dan BNPB."
    ),
    version=__version__,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestContextMiddleware)
if settings.app_env == "prod":
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_host_list)

# Rate limit (jika tersedia)
try:
    from app.core.rate_limit import HAS_SLOWAPI, limiter

    if HAS_SLOWAPI and limiter is not None:
        from slowapi import _rate_limit_exceeded_handler
        from slowapi.errors import RateLimitExceeded

        app.state.limiter = limiter
        app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
except Exception:  # noqa: BLE001
    pass

register_exception_handlers(app)


# ---------------------------------------------------------------
# HTTP cache headers: endpoint publik boleh di-cache browser;
# endpoint privat (auth) tidak di-cache sama sekali.
# ---------------------------------------------------------------
PUBLIC_CACHE_RULES: list[tuple[str, int]] = [
    ("/api/v1/batas", 86400),
    ("/api/v1/gempa/terbaru", 30),
    ("/api/v1/gempa/stats", 300),
    ("/api/v1/gempa/export.csv", 300),
    ("/api/v1/gempa", 300),
    ("/api/v1/sumber/status", 60),
]


@app.middleware("http")
async def cache_control_middleware(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if request.method == "GET" and path.startswith("/api/v1"):
        max_age = None
        for prefix, age in PUBLIC_CACHE_RULES:
            if path == prefix or path.startswith(prefix):
                max_age = age
                break
        if max_age is not None:
            response.headers.setdefault("Cache-Control", f"public, max-age={max_age}")
        else:
            # Endpoint privat (user/admin/auth/ws) tidak di-cache HTTP
            if not path.startswith("/api/v1/stream") and not path.startswith("/api/v1/metrics"):
                response.headers.setdefault("Cache-Control", "no-store")
    return response


# Routers
app.include_router(api_router)
app.include_router(ws_router)

# Realtime broadcaster handler
try:
    from app.realtime import broadcaster as _broadcaster  # noqa: F401
except Exception:  # noqa: BLE001
    log.exception("broadcaster_install_gagal")


@app.get("/", include_in_schema=False)
async def root():
    return {
        "app": "Rutantara",
        "versi": __version__,
        "docs": "/docs",
        "disclaimer": "Bukan sistem peringatan resmi. Rujukan: BMKG & BNPB.",
    }


# Static frontend (opsional). Di produksi biasanya di-serve Nginx.
_frontend = settings.frontend_path
if _frontend.exists():
    try:
        app.mount("/app", StaticFiles(directory=str(_frontend), html=True), name="frontend")
    except Exception:  # noqa: BLE001
        log.warning("frontend_mount_gagal", path=str(_frontend))


def create_app() -> FastAPI:
    return app


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run(
        "app.main:app", host=settings.app_host, port=settings.app_port, reload=settings.debug
    )
