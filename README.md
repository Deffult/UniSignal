<div align="center">

# UniSignal

**Real-time campus service intelligence from anonymous student reports**

![Version](https://img.shields.io/badge/version-1.4.0-4f46e5)
![Backend](https://img.shields.io/badge/backend-FastAPI-009688)
![Frontend](https://img.shields.io/badge/frontend-React%20%2B%20Vite-61dafb)
![Database](https://img.shields.io/badge/database-PostgreSQL%20%7C%20SQLite-336791)
![Languages](https://img.shields.io/badge/UI-Arabic%20(RTL)%20%7C%20English-orange)
![Status](https://img.shields.io/badge/status-verified-16a34a)

<img src="docs/screenshots/dashboard-en.jpg" alt="UniSignal dashboard" width="860">

</div>

Students report broken campus services — Wi-Fi, printers, elevators, labs, power, water — **without creating an account**. UniSignal groups duplicate reports, lets the community confirm and close incidents, tracks their status, scores each building's health, suggests nearby working alternatives, and gives staff a ranked triage queue. Everything is deterministic: **no AI key and no paid API are required**.

> **Demo data is fictional.** The bundled "Northfield Demo University" does not exist; nothing describes real infrastructure or real students. For a real campus, provide your own `config/campus.json` (see [Deployment](docs/DEPLOYMENT.md)).

## Contents

[Screenshots](#screenshots) · [Features](#features) · [Quick start](#quick-start) · [Using the staff triage queue](#staff-triage-queue-v14) · [Configuration](#configuration) · [API](#api-at-a-glance) · [Privacy](#privacy) · [Project layout](#project-layout) · [Verification & Demo](#verification--demo) · [Known limitations](#known-limitations) · [Documentation](#documentation)

---

## Screenshots

### 1. Public dashboard — campus at a glance
![Public dashboard (English)](docs/screenshots/dashboard-en.jpg)

The landing page. Three counters summarise how many buildings are **healthy**, **degraded** or **disrupted**; **Active incidents** lists every open problem with its status badge, number of distinct anonymous supporters, severity and time since last activity; **Campus health** shows each building's 0–100 score. It refreshes every 15 seconds.

### 2. Arabic interface with right-to-left layout
![Public dashboard (Arabic, RTL)](docs/screenshots/dashboard-ar.jpg)

The same dashboard after switching language from the header button. The whole interface — categories, statuses, health labels, relative times — is translated and mirrored for RTL. The choice is remembered, and Arabic is selected automatically when the browser language is Arabic.

### 3. Reporting a problem — anonymous and privacy-aware
![Report form](docs/screenshots/report-form-en.jpg)

Pick a building and a category, optionally add the exact place, and describe the issue (10–500 characters). No account is needed: only a salted hash of a random browser id is stored, and personal details typed by mistake are redacted. The right-hand card explains the rules (3 supporters confirm, 3 "fixed" votes resolve, 5 reports per 10 minutes).

### 4. Incident details — transparent and community-driven
![Incident details](docs/screenshots/incident-details-en.jpg)

One incident in full: a generated summary (clearly labelled as a deterministic template, not AI), the **status history** with who changed what and why, and every anonymous report with an expandable **grouping explanation** showing the similarity score that merged it. On the right, the community can confirm ("I see this too") or vote that it is fixed, and **Nearby alternatives** lists working buildings for the affected service with walking time and health.

### 5. Staff dashboard with the triage queue (new in 1.4)
![Staff dashboard with the Needs attention first queue](docs/screenshots/staff-dashboard-en.jpg)

After signing in with the staff token: an overview of totals and average time to confirm, per-building health, and the new **Needs attention first** card. Incidents are ranked by priority score, labelled *urgent / high / normal*, and each row states why it is there — for example *confirmed, no staff action yet*, *students say it may be fixed — verify*, or *close to community confirmation*. Staff can also run maintenance (expiry and purge) and download the incidents CSV.

### 6. Incident triage panel (Arabic)
![Incident triage panel in Arabic](docs/screenshots/staff-triage-ar.jpg)

The staff triage panel in Arabic. Staff can add an optional note, move each incident to the next allowed status with one click (*confirmed → investigating → resolved*, and re-opening), and generate a ready-to-send **status update draft**. Notes are redacted for personal data because they appear publicly in the incident history.

### 7. Interactive API documentation
![Swagger UI showing UniSignal API 1.4.0](docs/screenshots/api-docs.jpg)

The OpenAPI / Swagger UI served at `/docs` outside production (disabled in production mode). It lists the public endpoints for health, metadata, campus, incidents, reports, confirmations and alternatives, and the staff endpoints that require the `X-Admin-Token` header.

---

## Features

| Area | What it does |
|---|---|
| **Anonymous reporting** | No accounts. Only a salted hash of a random browser id is stored; emails, phone numbers, links, @handles and long numbers are redacted. |
| **Duplicate grouping** | Explainable similarity score by building, category, wording (Arabic-aware) and time. |
| **Community confirmation** | 3 distinct supporters → *Confirmed*; 3 "it's fixed" votes → *Resolved*; unconfirmed reports expire after 48 h. |
| **Building health & alternatives** | 0–100 health score per building and the nearest usable alternative for an affected service. |
| **Staff dashboard** | Status control, audit log, generated update drafts, trends, CSV export. |
| **Triage queue (1.4)** | "Needs attention first": open incidents ranked by an explainable priority score. |
| **Arabic / English** | Full RTL interface with a language switch in the header. |
| **Hardening** | Production mode with start-up checks, named staff tokens, login lockout, rate limiting, proxy-aware client IPs, security headers, non-root container. |

### Staff triage queue (v1.4)

`GET /api/admin/attention?limit=10` and the first card of the staff dashboard rank open incidents:

```
score = severity × 20 + supporters (max 10) × 3 + hours waiting (max 72) × 0.5
        + 15 if investigating with no staff update for 24 h+
        + 10 if students voted "fixed"
        × 0.6 for not-yet-confirmed reports
```

Levels: **urgent** ≥ 75 · **high** ≥ 50 · **normal**. A full Arabic walkthrough is in [docs/USAGE_AR.md](docs/USAGE_AR.md).

---

## Quick start

**Backend** (Python 3.11+)

```bash
cd backend
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
uvicorn app.main:app --port 8000        # API docs: http://localhost:8000/docs
```

**Frontend** (Node 20+)

```bash
cd frontend
npm ci
npm run build        # type-check + production build
npm run dev          # http://localhost:5173 (proxies /api to :8000)
```

**Docker Compose**

```bash
docker compose up --build                                              # demo, SQLite → http://localhost:8080
docker compose --env-file .env --profile postgres up --build -d       # PostgreSQL (copy .env.example to .env first)
```

**First use:** open the app, go to **Staff**, and sign in with `ADMIN_TOKEN` (demo default `demo-admin-token` — **change it before any real use**).

---

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL / SQLite URL. Falls back to SQLite in development only. | SQLite |
| `ADMIN_TOKEN` | Staff token (named tokens via `ADMIN_TOKENS`, see Deployment). | `demo-admin-token` (demo only) |
| `UNISIGNAL_SALT` | Salt for hashing anonymous ids. Use a long random value in production. | demo value |
| `UNISIGNAL_ENV` | `production` enables start-up safety checks. | `development` |
| `UNISIGNAL_SEED` | `full` \| `buildings` \| `none` (demo data is never loaded in production) | `full` in development, `none` in production |
| `CAMPUS_CONFIG` | Path to your campus JSON (applied on every start). | – |
| `CORS_ORIGINS` | Allowed browser origins. | local dev |
| `MAINTENANCE_INTERVAL_MIN` | Background expiry/purge interval (0 = off). | `30` |

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for production setup behind a reverse proxy.

---

## API at a glance

**Public:** `GET /api/meta`, `/api/campus`, `/api/incidents`, `/api/incidents/{id}`, `/api/privacy`, `/api/health` · `POST /api/reports`, `/api/incidents/{id}/confirm` · `GET /api/buildings/{id}/alternatives`

**Staff** (`X-Admin-Token` header): `POST /api/admin/incidents/{id}/status` · `GET /api/admin/stats`, `/analytics`, `/attention`, `/audit`, `/export/incidents.csv`, `/incidents/{id}/draft-update` · `POST /api/admin/maintenance`

```bash
curl -H "X-Admin-Token: demo-admin-token" "http://localhost:8000/api/admin/attention?limit=10"
```

Full reference: [docs/API.md](docs/API.md).

## Deterministic by design

Duplicate grouping, status progression, health scores, alternative ranking, triage priority, rate limiting and PII redaction are fixed rules with human-readable explanations. The "AI helper" is a labelled template; no model is called.

## Privacy

No accounts, no GPS, no IP addresses stored. Resolved incidents are purged after 30 days by a background job. Details and threat model: [docs/PRIVACY_AND_THREAT_MODEL.md](docs/PRIVACY_AND_THREAT_MODEL.md).

## Project layout

```
backend/    FastAPI app (app/) and tests (tests/)
frontend/   React + Vite UI (src/), nginx config, Dockerfile
config/     campus.example.json
docs/       API, ARCHITECTURE, DEPLOYMENT, DEMO_GUIDE, PRIVACY, USAGE_AR, screenshots/
```

## Verification & Demo

Release **1.4.0** was tested by the maintainer on **2026-12-05**. The following checks passed:

| Check | Result |
|---|---|
| Backend test suite (`python -m pytest -q`) | ✅ 81 tests passed |
| PostgreSQL deployment (`--profile postgres`) | ✅ Passed |
| Docker Compose build and startup | ✅ Passed |
| End-to-end application workflow | ✅ Passed |
| Arabic / English interface and RTL layout | ✅ Passed |

### Reproducing the Verification

Run the backend test suite from the `backend/` directory:

```bash
python -m pytest -q
```

Start the default demo deployment using SQLite:

```bash
docker compose up --build
```

For PostgreSQL, configure the environment using `.env.example`, create your `.env` file, and start the PostgreSQL profile:

```bash
docker compose --env-file .env --profile postgres up --build -d
```

### Application Demo Walkthrough

The demo follows the main student-to-staff workflow:

1. **Submit a report:** Open the student interface and submit an anonymous report about a campus service issue.
2. **Duplicate grouping:** Submit or use a similar report and demonstrate how related reports are grouped.
3. **Community confirmation:** Confirm an incident and demonstrate how community support affects its status.
4. **Staff dashboard:** Open the Staff page and sign in using the configured `ADMIN_TOKEN`.
5. **Incident triage:** Review the priority queue, inspect its explanations, and update an incident's status.
6. **CSV export:** Export incident data from the staff dashboard.
7. **Language and accessibility:** Switch between Arabic and English and demonstrate the right-to-left Arabic interface.

### Screenshots

The screenshots above were captured from the running application and its Swagger UI. They show the actual interface and API documentation reporting version **1.4.0**.

> **Demo environment:** The bundled Northfield Demo University and its sample data are fictional. The demo does not represent real university infrastructure or real student reports.
## Known limitations

- Staff authentication is token-based (no SSO / MFA).
- The rate limiter is in-memory, so run a single worker per instance.
- No database migrations (Alembic); the schema is created on start.
- Anonymous ids can be reset by clearing browser storage, so abuse resistance relies on rate limits and per-address caps rather than identity.
- Server validation messages and staff-typed text are shown as written (not translated).

## Documentation

[Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Deployment](docs/DEPLOYMENT.md) · [Demo guide](docs/DEMO_GUIDE.md) · [Privacy & threat model](docs/PRIVACY_AND_THREAT_MODEL.md) · [Arabic usage guide](docs/USAGE_AR.md) · [Changelog](CHANGELOG.md)

## Project Demo

Watch the UniSignal v1.4.0 demonstration:

[![Watch UniSignal Demo](https://img.youtube.com/vi/e_94mSQ6hII/0.jpg)](https://youtu.be/e_94mSQ6hII)
