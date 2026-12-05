# Deploying UniSignal at a real campus (pilot checklist)

UniSignal is a pilot-grade tool. Before students use it, get written approval from the university's IT and privacy/data-protection office — they decide what is allowed for your institution and region. Nothing here is legal advice.

## 1. Describe the campus
Copy `config/campus.example.json` to `config/campus.json` and trace your buildings (metres, origin top-left). Set `"fictional": false` — this removes the demo banner. The file is validated at start-up; errors name the exact building and field. The file is applied on **every start**: buildings are matched by `code`, new ones are added, changed ones updated, and the `fictional` flag and campus name follow the file. A building removed from the file is deleted only if it has no incidents (otherwise it is kept and a warning is logged). When switching from the demo to a real campus, start with a fresh database so no fictional incidents remain.

## 2. Configure secrets (`.env`, never committed)
`cp .env.example .env`, then set `ADMIN_TOKENS` (one named token per staff member, ≥ 24 random chars), `UNISIGNAL_SALT`, `POSTGRES_PASSWORD`, `DATABASE_URL`, `CORS_ORIGINS`. With `UNISIGNAL_ENV=production` the API **refuses to start** on demo tokens/salt, a missing database or campus file, wildcard CORS, or demo seeding, and API docs are disabled.

## 3. Run
`docker compose --env-file .env --profile postgres up --build -d`. Put it behind the university's HTTPS reverse proxy / load balancer (TLS is not terminated here). Set `TRUSTED_PROXY_HOPS` to the number of proxies **you control** (1 = the bundled nginx only, 2 = a campus load balancer in front). Wrong values either let clients forge their IP (too high) or put the whole campus behind one rate-limit bucket (0 behind a proxy).

## 4. Operate
- **One API worker** (limiter is in-memory). For several replicas, replace `RateLimiter` with a shared store.
- Expiry of stale reports and the 30-day purge run **automatically** every `MAINTENANCE_INTERVAL_MIN` minutes (default 30). Set it to `0` and call `POST /api/admin/maintenance` from cron if you prefer to schedule it yourself. Automatic runs are written to the audit log as staff `system` (only when something changed).
- Staff actions are recorded in the audit log: `GET /api/admin/audit`. Back up PostgreSQL; the audit log is not purged.
- Health check: `GET /api/health` (verifies the database; 503 if it is down).
- The CSP in `frontend/security-headers.conf` is now **enforcing**. Open the app once in a browser and check the console for violations before launch. Put HSTS on the proxy that terminates HTTPS.
- The bundled nginx resolves the backend at request time (`DNS_RESOLVER`, default Docker's `127.0.0.11`; set it for podman). `TRUSTED_PROXY_HOPS` and IPv6: IPv6 clients are rate-limited per /64 network, not per address.
- Monitoring/alerting, schema migrations (Alembic) and SSO for staff are **not included**; add them before a long-term rollout.

## 5. Before launch
- [ ] Written approval from IT / privacy office; privacy notice shown to students (see `GET /api/privacy`).
- [ ] If any users are under 18 or in a regulated region, check the consent rules that apply to you.
- [ ] Staff trained: status is *community-derived*, not an official outage notice.
- [ ] Load-test under expected campus traffic.
- [ ] Complete final validation on representative real phones before launch.
- [ ] Languages: the UI is available in English and Arabic (RTL) and duplicate grouping understands both. Have a native Arabic speaker proofread the wording before launch.
