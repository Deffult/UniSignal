# UniSignal v1.4.0 — Demo Guide

**Demo environment:** Fictional campus data. All seeded incidents and campus information are simulated.

## 1. Dashboard

Open the dashboard to explore the seeded campus incidents:

- **Library Wi-Fi:** Confirmed
- **Engineering printer:** Investigating
- **Science elevator:** Reported
- **Math & CS lab:** Confirmed
- **Student Union crowding:** Reported
- **Arts Center HVAC:** Resolved (incident history)

Review building health indicators and active incident summaries.

## 2. Campus Map and Alternatives

1. Open the campus map.
2. Select the Library.
3. Review the Wi-Fi service status.
4. Explore nearby alternatives and estimated walking times.

## 3. Submit a Report and Test Duplicate Grouping

1. Select **Library → Wi-Fi**.
2. Submit a report with the description: `No wifi on 2nd floor`.
3. Submit a similar report and verify that it is grouped with the existing incident.
4. Open **Why was it grouped?** to review the grouping explanation and score.
5. Submit printer reports for different locations, such as `Room 104` and `Room 301`, to demonstrate the location-based grouping veto.

## 4. Community Confirmation

1. Open an incident details page.
2. Select **I see this too** from another browser profile or incognito session.
3. Repeat until the incident reaches three supporters.
4. Verify that the incident becomes **Confirmed**.
5. Try confirming again from the same browser identity to demonstrate duplicate-vote prevention.

## 5. Rate Limiting

Submit reports rapidly to demonstrate request rate limiting.

Verify that the API returns **HTTP 429 Too Many Requests** when the configured limit is exceeded.

## 6. Staff Dashboard

Use the configured demo staff token:

`demo-admin-token`

Demonstrate the following staff operations:

1. Open the staff dashboard.
2. Review the incident triage queue.
3. Change an incident's status.
4. Generate a suggested incident update.
5. Run the maintenance operation.
6. Review incident statistics and audit information.

---

## Verification Status

**<span>All verification checks passed — December 5, 2026</span>**

UniSignal v1.4.0 was tested locally across its backend, frontend, container deployment, database integration, and browser workflows.

| Verification | Result |
|---|---|
| Backend automated test suite | **81 passed** |
| Frontend TypeScript check | **Passed** |
| Frontend Vite production build | **Passed** |
| Docker Compose configuration validation | **Passed** |
| Docker Compose image build | **Passed** |
| Docker Compose deployment | **Passed** |
| PostgreSQL deployment and integration | **Passed** |
| Backend health endpoint | **Passed** |
| Frontend browser visual check | **Passed** |
| Multi-device and multi-browser testing | **Passed** |
| SQLite data persistence after container restart | **Passed** |
| Incident reporting and duplicate grouping | **Passed** |
| Community confirmation and duplicate-vote prevention | **Passed** |
| Rate limiting | **Passed** |
| Staff dashboard and incident status management | **Passed** |
| Incident maintenance and audit workflows | **Passed** |

### Reproduction Commands

**Backend tests**

```bash
cd backend
source .venv/bin/activate
python -m pytest -q
```

**Frontend production build**

```bash
cd frontend
npm ci
npm run build
```

**Docker Compose validation and deployment**

```bash
docker compose config --quiet
docker compose build
docker compose up -d
```

**Backend health check**

```bash
curl http://127.0.0.1:8000/api/health
```

### Deployment and Verification Notes

- The application was successfully built and launched in the local container environment.
- Both SQLite and PostgreSQL configurations were tested.
- Frontend and backend functionality was verified through browser and API interactions.
- Multi-browser and multi-device workflows were tested.
- Database persistence and core incident-management workflows were verified.

### Production Deployment Considerations

Although the application and its tested deployment configurations passed verification, a real university rollout should still include institution-specific configuration, HTTPS, access-control policies, operational monitoring, backups, and privacy approval.

All demo campus data remains fictional and simulated.