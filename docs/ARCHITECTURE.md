# Architecture
React + Vite + Tailwind + Leaflet (simple-CRS fictional map) → `/api` → FastAPI → SQLAlchemy → PostgreSQL (if `DATABASE_URL` reachable) or SQLite fallback.
Modules: `grouping.py` (scoring) · `status_engine.py` (thresholds, transitions, health, alternatives; pure functions) · `services.py` (workflows) · `privacy.py` · `ratelimit.py` (injectable clock) · `ai_assist.py` (templates) · `seed_data.py` (runs the real pipeline).
## Grouping
Hard filters: same building, same category, incident still open. Score = 0.40·time (1.0 ≤30 min, linear to 0 at 6 h) + 0.35·text (Jaccard of normalised tokens; neutral 0.5 if empty) + 0.25·location (Jaccard; neutral 0.5 if either side blank). Group if ≥ 0.55. **Veto:** if both reports name a location and similarity < 0.5 (e.g. "Room 104" vs "Room 301"), never group. The full breakdown is returned and shown to users.
## Status
reported → confirmed (≥3 distinct supporters = reporters + confirmers) → investigating (staff) → resolved (staff, or ≥3 distinct "fixed" votes on confirmed/investigating). Unconfirmed reports expire after 48 h; resolved incidents are purged after 30 days (`/api/admin/maintenance`). A client counts once per incident however many reports it sends.
## Health & alternatives
Health = 100 − Σ(category penalty × status factor × support multiplier≤1.5); ≥80 healthy, ≥50 degraded. Alternatives: other buildings offering the affected service, service not itself affected, health ≥50, sorted healthy-first then by distance (walk ≈ 80 m/min).
