# API (JSON, prefix `/api`)
| Method & path | Notes |
|---|---|
| GET `/health`, `/meta` | status, DB backend (`fallback` flag), thresholds, categories, limits |
| GET `/campus` | campus, bounds, buildings with `health`, `affected` services |
| GET `/incidents?status=&building_id=&active=&limit=` | sorted by severity, support, recency; `limit` 1–500 (default 200) |
| GET `/incidents/{id}` | reports (redacted) with grouping explanation, history, alternatives |
| POST `/reports` | `{client_id(≥16), building_id, category, description(10–500), location_detail?}` → 201 `{grouped, grouping, incident}`; 422 validation, 429 rate limit (`Retry-After`) |
| POST `/incidents/{id}/confirm` | `{client_id, kind: confirm|resolved}`; 409 on duplicate/invalid state |
| GET `/buildings/{id}/alternatives?service=` | ranked alternatives |
| POST `/admin/incidents/{id}/status` | header `X-Admin-Token`; `{to, reason}`; 409 invalid transition |
| GET `/admin/incidents/{id}/draft-update`, `/admin/stats`; POST `/admin/maintenance` | admin only |
OpenAPI docs: `/docs` when the backend is running.
| GET `/privacy` | plain-language data-handling summary |
| GET `/admin/audit?limit=` | staff action log (admin only) |

**Conventions (v1.2).** All timestamps are UTC ISO-8601 with a trailing `Z`. Ids must be 1…2147483647 (larger values → 422). `POST /incidents/{id}/confirm` is limited per client (20/10 min) and per source address (60/10 min).
| GET `/admin/analytics?days=` | trends for staff (1–90 days, default 14) |
| GET `/admin/attention?limit=` | triage queue (1–50, default 10): open incidents ranked by priority score, each with `level` (urgent/high/normal), `reasons` and `waiting_hours` |
| GET `/admin/export/incidents.csv` | incident list as CSV (audited) |
