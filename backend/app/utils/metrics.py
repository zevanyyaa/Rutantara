"""Metrik Prometheus aplikasi."""

from __future__ import annotations

try:
    from prometheus_client import Counter, Gauge, Histogram

    POLL_LATENCY = Histogram(
        "rutantara_poll_latency_seconds", "Latensi poll sumber", ["sumber"]
    )
    EVENTS_INGESTED = Counter(
        "rutantara_events_ingested_total", "Jumlah event diingesti", ["sumber"]
    )
    ALERT_DELIVERED = Counter(
        "rutantara_alert_delivered_total", "Alert terkirim", ["kanal", "status"]
    )
    WS_CONNECTIONS = Gauge(
        "rutantara_ws_connections", "Koneksi WebSocket aktif", ["jenis"]
    )
    SOURCE_STATUS = Gauge(
        "rutantara_source_up", "Status sumber (1 up, 0 down)", ["sumber"]
    )
    SSE_CONNECTIONS = Gauge("rutantara_sse_connections", "Koneksi SSE aktif")
    HAS_METRICS = True
except Exception:  # pragma: no cover
    HAS_METRICS = False
