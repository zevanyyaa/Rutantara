"""Exception domain & handler HTTP."""

from __future__ import annotations

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

log = structlog.get_logger(__name__)


class RutantaraError(Exception):
    """Base error aplikasi."""

    status_code = 400
    kode = "error"

    def __init__(self, pesan: str, detail: str | None = None) -> None:
        self.pesan = pesan
        self.detail = detail
        super().__init__(pesan)


class NotFoundError(RutantaraError):
    status_code = 404
    kode = "tidak_ditemukan"


class AuthError(RutantaraError):
    status_code = 401
    kode = "tidak_terautentikasi"


class PermissionErrorR(RutantaraError):
    status_code = 403
    kode = "tidak_diizinkan"


class ValidationErrorR(RutantaraError):
    status_code = 422
    kode = "validasi_gagal"


class RateLimitError(RutantaraError):
    status_code = 429
    kode = "terlalu_banyak_permintaan"


class ConflictError(RutantaraError):
    status_code = 409
    kode = "konflik"


class TidakTersediaError(RutantaraError):
    status_code = 503
    kode = "tidak_tersedia"


class ConfigError(RutantaraError):
    status_code = 500
    kode = "konfigurasi"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RutantaraError)
    async def _handle_app_error(request: Request, exc: RutantaraError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        log.warning(
            "app_error",
            kode=exc.kode,
            pesan=exc.pesan,
            status=exc.status_code,
            request_id=request_id,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.kode,
                "detail": exc.pesan if exc.detail is None else f"{exc.pesan}: {exc.detail}",
                "request_id": request_id,
            },
        )
