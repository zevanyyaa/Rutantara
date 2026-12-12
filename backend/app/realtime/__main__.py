"""Gateway realtime (WebSocket/SSE) sebagai proses terpisah.

Jalankan: python -m app.realtime
Menjalankan aplikasi FastAPI yang sama tetapi fokus pada endpoint WS/SSE;
berguna untuk penskalaan terpisah dari API.
"""

from __future__ import annotations

import uvicorn

from app.config.logging_conf import configure_logging, get_logger
from app.config.settings import get_settings

configure_logging()
log = get_logger(__name__)


def main() -> None:
    settings = get_settings()
    log.info("realtime_start", port=settings.app_port)
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        log_level=settings.log_level.lower(),
        proxy_headers=True,
    )


if __name__ == "__main__":
    main()
