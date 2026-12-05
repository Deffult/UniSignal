# Changelog

## 1.4.0 — staff triage queue ("needs attention first")

_Built and packaged: 2026-12-05 19:16 (Africa/Cairo, UTC+02:00)._

- **New `GET /api/admin/attention`** and a card at the top of the staff dashboard: open incidents ranked by an explainable priority score (severity, number of distinct supporters, time waiting without a staff action; capped at 72 h). Each row shows its level (urgent ≥ 75, high ≥ 50, normal) and the reasons: *confirmed, no staff action yet* · *investigating with no staff update for 24 h+* · *students vote it may be fixed — verify* · *high severity* · *close to community confirmation*. Single unconfirmed reports are left to the community thresholds and expiry.
- Pure logic lives in `app/priority.py` (stdlib only); Arabic and English labels added; the card refreshes every 15 s and after any status change.
- Tests: `tests/test_priority.py` (5) and `tests/test_attention_i18n.py` (2) — run; and `tests/test_attention_api.py` (2, **not run here** — FastAPI is not installed in this build environment; run `python -m pytest -q`).
- Versions bumped to 1.4.0. No database changes, no new dependencies.

## 1.3.0 — Arabic/English UI, staff analytics, CSV export

- **Full Arabic interface with RTL** (language button in the header; remembers the choice; starts in Arabic when the browser language is Arabic). Categories, statuses, services, health labels, relative times, the generated summary and the system-written history reasons are translated. The map stays left-to-right. Layout uses logical (start/end) spacing so nothing is mirrored by hand.
- **Staff trends** (`GET /api/admin/analytics?days=1..90`): reports per day, by category, busiest buildings, open now, resolved in period, average time to resolve (staff/community resolutions only, not expiries).
- **CSV export** (`GET /api/admin/export/incidents.csv`, audited): one row per incident, no client hashes and no free-text report bodies; cells are neutralised against spreadsheet formula injection; UTF-8 with BOM so Excel shows Arabic correctly.
- Not translated (shown as written): text typed by staff or students, server validation messages, the technical grouping explanation.

## 1.2.0 — bug fixes, hardening, robustness

### Bugs fixed
- **Staff could not sign in by typing the token.** The token was applied on every keystroke, so each partial token counted as a failed login and the 10-failure lockout (10 min) hit after ten characters; a wrong token was also re-sent every 10 s by the poller. Now there is an explicit *Sign in* button, a bad token signs you out instead of retrying, and there is a *Sign out* button.
- **Re-opened incidents were instantly re-closed.** The "it's fixed" votes that closed the first episode stayed counted, so the next maintenance run or vote closed the incident again. Re-opening now clears those votes.
- **nginx dropped every security header from the main page.** `add_header` in a location replaces the server-level ones, and `location /` and `/assets/` had their own. Headers now come from an included snippet; the CSP is enforcing, and API responses carry their own CSP.
- **Expiry and the 30-day purge never ran by themselves** (only when staff clicked a button), so the privacy retention promise was not kept. A background job now runs them (`MAINTENANCE_INTERVAL_MIN`).
- **The campus JSON was ignored after the first start**, so editing it (or setting `"fictional": false`) silently did nothing. It is now synchronised on every start.
- **Rate limiter was not thread-safe** (a sweep could raise `dictionary changed size during iteration` under load). Added a lock; keys with long windows are no longer dropped early.
- **Two simultaneous identical votes returned a 500** (unique-constraint race). Now a clean 409.
- **Huge ids (`/api/incidents/99999999999999999999`) caused a 500** (integer overflow). Now 422.
- **Timestamps had no timezone**, so clients read UTC as local time. All timestamps are `…Z` now (including the audit log).
- **Campus-file validation accepted `NaN`/`Infinity`** and treated `"fictional": "false"` as true.
- Map caption said "Fictional campus" even for a real campus; blank screens while loading; a crash when browser storage is blocked; `average time to confirm` used the *last* confirmation of a re-opened incident.

### Hardening
- Confirmation votes are limited per source address (a client id is free to create).
- IPv6 clients are rate-limited per /64 (one student could otherwise rotate through 2^64 addresses).
- Staff status notes are redacted (they are public). Redaction also folds Unicode look-alikes, strips zero-width/bidi characters and removes `@handles`.
- Salt is taken from the validated settings everywhere; the database engine is no longer shown publicly in production.
- Startup retries the production database (it may still be booting); SQLite uses WAL + busy timeout.
- Compose: backend read-only, no capabilities, health-gated frontend, Postgres health check. nginx resolves the backend at request time. `npm ci` for reproducible builds; pinned dependency ranges; test dependencies are no longer in the production image.

### UX / reliability
- Error boundary, request timeout, readable network errors, polling pauses in hidden tabs, "not found" page, keyboard-accessible building picker, confirmation before staff mark an incident resolved.

### Known gaps (unchanged)
- Server-side validation messages are English-only; shared-token staff auth (no SSO/MFA); in-memory rate limiter (one worker); no migrations (Alembic); fake votes from many devices are bounded, not prevented.
