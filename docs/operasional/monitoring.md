# Monitoring

## Metrik Prometheus (`/api/v1/metrics`)
- `rutantara_poll_latency_seconds{sumber}` — latensi poll.
- `rutantara_events_ingested_total{sumber}` — event diingesti.
- `rutantara_alert_delivered_total{kanal,status}` — delivery alert.
- `rutantara_ws_connections{jenis}` — koneksi WS.
- `rutantara_source_up{sumber}` — status sumber.

## Dashboard Grafana
- Provisioning: `infra/monitoring/grafana/`.
- Panel disarankan: throughput gempa, latensi poll, sumber up, delivery alert,
  koneksi WS/SSE.

## Log
- JSON terstruktur (structlog), di-ship ke Loki.
- Field penting: `request_id`, `path`, `status`, `sumber`, `error`.

## Alert
- Aturan: `infra/monitoring/prometheus/alert_rules.yml`.
- Notifikasi ke Alertmanager → webhook `/api/v1/integrasi/webhook`.
