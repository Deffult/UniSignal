# Privacy & threat model
**Privacy by design:** no accounts; browser-generated random id, stored server-side only as a salted SHA-256 prefix; building-level locations only (no GPS); emails, phone numbers, @handles, URLs and long digit strings are redacted before storage (after Unicode NFKC folding; zero-width and direction-override characters are stripped) (best-effort — not a guarantee); API never returns client hashes; retention purge for resolved incidents (30 days).
| Threat | Mitigation | Residual risk |
|---|---|---|
| Spam / flooding | 5 reports/10 min per client hash, 30/10 min per IP hash (IPv6 per /64), 20 confirmations/10 min per client and 60/10 min per IP; input size limits | Clearing browser storage gives a new identity; IP limits can hit shared campus NAT |
| Fake confirmations (Sybil) | One vote per client per incident; reporters cannot also "confirm"; thresholds need distinct clients | Determined attacker with many browsers/IPs |
| PII in free text | Server-side redaction, UI warning | Names and unusual formats are not detected |
| XSS | React escapes all text; no HTML rendering | — |
| Admin abuse | Staff reasons are redacted too; named tokens, constant-time compare, failed-login lockout (10 / 10 min / IP), audit log, production refuses demo tokens | No SSO / MFA; tokens are long-lived secrets |
| Misleading status | Status labelled community-derived; generated text clearly labelled | Coordinated false reports can still trigger "confirmed" |
IP addresses are hashed in memory for rate limiting only and are not stored in the database.
