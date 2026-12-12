# Model domain

## Kebencanaan

- `ClassifyResult` — level (biasa/waspada/besar/darurat) + alasan + faktor.
- `TsunamiAssessment` — resmi (BMKG) vs estimasi sistem (berlabel).
- `LifecycleAction` — mulai/eskalasi/turun/tetap.

## Routing

- `SafePoint` → `RouteCandidate` → `RouteOption` (utama + alternatif).
- Skor = f(waktu, risiko, kapasitas, elevasi saat tsunami).

## Alerting

- `TargetingResult` (radius + pesisir tsunami).
- `AlertDispatcher` → eskalasi kanal + throttle + dedupe + records.

## Lokasi

- `SessionCheck` (konsen + level + area).
- `ttl`, `aggregation` (grid anonim), `retention`.
