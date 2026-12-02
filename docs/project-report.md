# Project 014 — URL Shortening Service

**Local application verification: PASS. Publication and shared integration: pending verification.**
Personal documentation review, walkthrough and independent practice remain pending.

## Implemented endpoints and behavior

- GET /health, generated /openapi.json and local /docs.
- POST /links and GET /links/{code} provide canonical HTTP(S) destination metadata with UTC creation timestamps.
- Eight-character URL-safe codes from secure randomness, a database primary key and at most five collision attempts.
- GET /r/{code} returns 302 with Location and an atomic aggregate increment; GET /links/{code}/stats reads the count; DELETE /links/{code} removes the mapping.
- Bounded URLs and bodies, credential/control/whitespace rejection, sanitized errors and no visitor IP, user-agent or referrer storage.

## Database, architecture and safety

Thin FastAPI routes use bounded Pydantic URL contracts and a link service with parameterized SQL. An owned SQLite links table enforces code uniqueness and count bounds. Scoped BEGIN IMMEDIATE transactions protect creation, redirect increments and deletion; the service only returns Location headers and never contacts destinations.

- Store canonical absolute HTTP(S) destinations only, with 2,048-character limits before and after normalization and no URL credentials.
- Generate 48-bit eight-character identifiers and enforce uniqueness in SQLite; stop after five collision attempts instead of retrying indefinitely.
- Use BEGIN IMMEDIATE for mutation and retain only aggregate counts; do not collect individual visitor metadata.
- Bind the launcher to 127.0.0.1, require exclusive owned-database initialization, cap bodies at 16 KiB and keep demo clients from following redirects.

## Actual quality evidence

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 49 passed |
| Statement coverage | 381/428 = 89.02% |
| Branch coverage | 68/90 = 75.56% |
| Combined coverage | 86.68% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed outside the source checkout; isolated import and both entry points |
| Installed loopback HTTP smoke | Passed with actual local servers |

Focused tests exercise eight barrier-synchronized HTTP redirects with exact aggregate count, collision recovery and five-attempt exhaustion, noncollision constraint failures without retries, counter overflow refusal, unsafe URLs, no destination networking, persistence and rollback of creation/redirect/deletion.


Actual clean installed-wheel HTTP demo verified link creation and lookup, zero initial count, two inspected 302 Location responses followed by an exact count of two, unsafe-scheme and URL-credential rejection (422), deletion (204), and missing lookup/redirect (404). The synthetic example.invalid destination was never fetched or followed.

See [verification.md](verification.md), [actual HTTP transcript](demo.txt) and
[demonstration image](demo.png). These results use synthetic data only.

## Learning artifacts and reserved challenge

Read [architecture.md](architecture.md) and [learning-guide.md](learning-guide.md).
The guide contains source-reading order, explanations, prediction/debugging
exercises and interview questions.

Reserved change: **Add optional expiration timestamps and HTTP 410 for expired links.** It is deliberately not implemented.
No personal learning completion is claimed.

## Draft résumé evidence

Built a local FastAPI URL shortener with bounded URL validation, random codes, collision-safe SQLite persistence and atomic aggregate redirect counts without destination fetching or visitor-level analytics. Verified with 49 automated tests, including eight synchronized redirect requests, and a clean installed-wheel loopback demo; personal learning remains pending.

Review this wording against personal understanding before using it. It describes
implemented evidence, not personal mastery or production experience.

## Limitations and release status

Trusted local synthetic use only; no authentication, link ownership, public abuse prevention, public backend, destination reputation checks, custom aliases, destination editing, individual visitor analytics, automatic migrations, backups or retained-data quota. Random codes are not access controls. Counts represent processed redirects, not unique visitors or confirmed target visits. SQLite serializes writers; file checks do not eliminate hostile races. Expiration and HTTP 410 remain unimplemented.

Intended authorized repository: [davidkairu1999/014-url-shortening-service](https://github.com/davidkairu1999/014-url-shortening-service).
No local application blocker remains. Actual publication, matching CI, portfolio
deployment/live checks and index synchronization will be recorded after verification.
