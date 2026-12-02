# Project 014/100 — URL Shortening Service

**Result: PASS. Curriculum status: Implemented. Personal learning: pending.**

This report records verified application publication and the consolidated 011–020 portfolio/index integration. It does not claim personal mastery or completion. Local verification: 2026-12-02T06:50:14.036431+00:00. Live portfolio verification: 2026-12-02T08:04:35.912Z.

## Repository and verified application release

- Public repository: [014-url-shortening-service](https://github.com/davidkairu1999/014-url-shortening-service). Owner: `davidkairu1999`; default branch: `main`.
- Application release SHA: `0801a71da31f1593f492115f8061269575a1304f`.
- Matching successful application CI: [run 46827842016](https://github.com/davidkairu1999/014-url-shortening-service/actions/runs/46827842016).
- Published file hashes matched the local release tree; the release working tree was clean and synchronized.

This report is an evidence-only follow-up to that tested application release. The consolidated batch handoff records the final report commit and its matching CI after publication.

## Implemented endpoints and features

- GET /health, generated /openapi.json and local /docs.
- POST /links and GET /links/{code} provide canonical HTTP(S) destination metadata with UTC creation timestamps.
- Eight-character URL-safe codes from secure randomness, a database primary key and at most five collision attempts.
- GET /r/{code} returns 302 with Location and an atomic aggregate increment; GET /links/{code}/stats reads the count; DELETE /links/{code} removes the mapping.
- Bounded URLs and bodies, credential/control/whitespace rejection, sanitized errors and no visitor IP, user-agent or referrer storage.

## Architecture, data design and safety

Thin FastAPI routes use bounded Pydantic URL contracts and a link service with parameterized SQL. An owned SQLite links table enforces code uniqueness and count bounds. Scoped BEGIN IMMEDIATE transactions protect creation, redirect increments and deletion; the service only returns Location headers and never contacts destinations.

- Store canonical absolute HTTP(S) destinations only, with 2,048-character limits before and after normalization and no URL credentials.
- Generate 48-bit eight-character identifiers and enforce uniqueness in SQLite; stop after five collision attempts instead of retrying indefinitely.
- Use BEGIN IMMEDIATE for mutation and retain only aggregate counts; do not collect individual visitor metadata.
- Bind the launcher to 127.0.0.1, require exclusive owned-database initialization, cap bodies at 16 KiB and keep demo clients from following redirects.

## Engineering challenges

- Combining random code generation with authoritative database uniqueness and deterministic bounded collision handling.
- Avoiding lost redirect-count increments under concurrent requests while explaining that counts are not confirmed visits.
- Validating and canonicalizing URLs without fetching destinations or treating syntax validation as a trust guarantee.

## Actual verification

| Check | Actual result |
|---|---|
| Python / packaging | Python 3.12; independent src package; console and module entry points |
| Automated tests | 49 passed |
| Statement coverage | 381/428 = 89.02% |
| Branch coverage | 68/90 = 75.56% |
| Combined coverage | 86.68% |
| Ruff lint and formatting | Passed |
| Dependency consistency | Passed |
| Pinned dependency audit | Zero known findings across 53 dependencies at execution time |
| Source distribution and wheel | Built successfully |
| Clean installed wheel outside checkout | Passed; isolated import and both entry points |
| Installed loopback HTTP demonstration | Passed, including expected negative outcomes |

Focused tests exercise eight barrier-synchronized HTTP redirects with exact aggregate count, collision recovery and five-attempt exhaustion, noncollision constraint failures without retries, counter overflow refusal, unsafe URLs, no destination networking, persistence and rollback of creation/redirect/deletion.


Actual clean installed-wheel HTTP demo verified link creation and lookup, zero initial count, two inspected 302 Location responses followed by an exact count of two, unsafe-scheme and URL-credential rejection (422), deletion (204), and missing lookup/redirect (404). The synthetic example.invalid destination was never fetched or followed.

The [actual HTTP transcript](demo.txt) and [rendered demonstration](demo.png) use synthetic fixtures. Tests use only in-process or owned loopback services. Coverage measures in-process paths; installed subprocess checks are recorded separately. Dependency auditing is time-specific and does not guarantee future vulnerability absence. See [verification.md](verification.md) for reproducible evidence and observed dependency warnings.

## Shared publication evidence

- Portfolio commit: `d1c5e692689a43611433dc12d4ea55333dbfb836`.
- Successful validation/deployment: [run 46837738101](https://github.com/davidkairu1999/davidkairu1999.github.io/actions/runs/46837738101).
- Local checks: npm ci, lint, TypeScript, 73 unit/component tests, production build and 20 browser/accessibility tests passed.
- [Live portfolio](https://davidkairu1999.github.io/#project100): all ten new records rendered Implemented with their verified source links and matching demonstration-image hashes. No browser errors or external browser requests were observed.
- Master index commit: `7d666495f7c0a36f7cf656879f1cf01423058bc4`. [Published index](https://github.com/davidkairu1999/project100-index): remote README bytes matched the local file.
- Curriculum totals: **20 Implemented / 100; 0 Completed / 100**. Project 000 is excluded.
- Original 100 IDs, titles, levels and ordering were preserved, along with earlier progress records and learning flags. Projects 001–010, ancestor/profile repositories, global Git/authentication configuration and unrelated projects were not modified by this batch.

## Learning artifacts and reserved independent practice

Read [architecture.md](architecture.md), [learning-guide.md](learning-guide.md), [verification.md](verification.md) and [demo.txt](demo.txt). The guide contains concepts, source-reading order, prediction/debugging exercises and interview questions.

Reserved challenge: **Add optional expiration timestamps and HTTP 410 for expired links.** This feature is deliberately unimplemented.

Documentation review, personal code walkthrough and independently implemented change remain **pending**; corresponding portfolio flags remain false.

## Draft résumé evidence

Built a local FastAPI URL shortener with bounded URL validation, random codes, collision-safe SQLite persistence and atomic aggregate redirect counts without destination fetching or visitor-level analytics. Verified with 49 automated tests, including eight synchronized redirect requests, and a clean installed-wheel loopback demo; personal learning remains pending.

Review this draft against personal understanding before using it. It records implemented evidence, not independent mastery or production experience.

## Limitations and blockers

Trusted local synthetic use only; no authentication, link ownership, public abuse prevention, public backend, destination reputation checks, custom aliases, destination editing, individual visitor analytics, automatic migrations, backups or retained-data quota. Random codes are not access controls. Counts represent processed redirects, not unique visitors or confirmed target visits. SQLite serializes writers; file checks do not eliminate hostile races. Expiration and HTTP 410 remain unimplemented.

No application, publication or shared-integration blocker remains. Personal learning and the reserved challenge remain pending. Project 021 was not started.
