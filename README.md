# Project 014 — URL Shortening Service

A local FastAPI service that maps random short codes to validated HTTP(S)
destinations and counts redirect requests atomically. It stores URLs and returns
redirect headers; it never fetches, crawls, previews or resolves a destination.

Quality and release evidence are recorded in [verification](docs/verification.md)
and the [project report](docs/project-report.md). Documentation review, personal
source walkthrough and independent practice remain **pending**.

## Install with Python 3.12

From the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
url-shortener --version
```

Runtime dependencies are FastAPI, Pydantic and Uvicorn. Persistence uses Python's
standard `sqlite3` module. The development requirements pin the dependency set.
`url-shortener --help` and `python -m shortener --help` expose the same interface.

To install a built wheel into a separate environment:

```bash
python -m build --no-isolation
python3.12 -m venv .qa/wheel-venv
.qa/wheel-venv/bin/python -m pip install --constraint requirements-dev.txt dist/project100_url_shortening_service-1.0.0-py3-none-any.whl
.qa/wheel-venv/bin/python -m shortener --version
```

## Initialize and run

Choose a new database filename inside a directory you control. Initialization
refuses existing targets, including empty files. Serving requires an initialized
Project 014 database and never adopts an unrelated database.

```bash
mkdir -p .local-data
url-shortener init-db --database "$PWD/.local-data/links.sqlite3"
url-shortener serve --database "$PWD/.local-data/links.sqlite3" --port 8014
```

The launcher binds only to `127.0.0.1`. Port `8014` is the default; explicit ports
must be from `1024` through `65535`. Reuse the database with `serve` on later starts
without repeating initialization. Stop with Ctrl-C.

Local documentation is at <http://127.0.0.1:8014/docs>, and the generated schema is
at <http://127.0.0.1:8014/openapi.json>. No public backend is deployed.

## Inspect a redirect without following it

Use synthetic URLs only. These curl commands disable user curl configuration,
bypass ambient proxies for the local request and do not enable redirect following:

```bash
curl --disable --noproxy '*' -i http://127.0.0.1:8014/health

curl --disable --noproxy '*' -i -X POST http://127.0.0.1:8014/links \
  -H 'Content-Type: application/json' \
  -d '{"destination":"https://example.invalid/guide?topic=transactions"}'
```

Copy the returned eight-character `code`, then enter it when the following shell
command waits for input:

```bash
read -r code
curl --disable --noproxy '*' -i "http://127.0.0.1:8014/links/$code"
curl --disable --noproxy '*' -i "http://127.0.0.1:8014/r/$code"
curl --disable --noproxy '*' -i "http://127.0.0.1:8014/links/$code/stats"
curl --disable --noproxy '*' -i -X DELETE "http://127.0.0.1:8014/links/$code"
```

The redirect request returns `302`, `Location` and `Cache-Control: no-store`.
Inspect that response;
do not add `-L` or open the destination. The stats count increases when the server
processes a successful redirect request, without requiring a visit to the target.
Metadata and stats lookups do not increment it.

[The actual demonstration transcript](docs/demo.txt) records synthetic local
execution. The supplied demo script also keeps redirect following disabled.

## API contract

| Method and path | Behavior | Success |
| --- | --- | --- |
| `GET /health` | Checks database access | `200` |
| `POST /links` | Creates a code for a validated destination | `201` |
| `GET /links/{code}` | Returns stored link metadata | `200` |
| `GET /r/{code}` | Increments the count and returns `Location` | `302` |
| `GET /links/{code}/stats` | Returns aggregate redirect count | `200` |
| `DELETE /links/{code}` | Removes the link and its count | `204`, empty body |

Creation accepts only `destination`. Metadata responses contain `code`, the
canonical stored `destination` and timezone-aware UTC `created_at`. Stats return
`code` and `redirect_count`. The initial count is zero. Codes are eight
case-sensitive characters from letters, digits, underscore and hyphen.

Destinations must be absolute HTTP or HTTPS URLs with a valid host and port.
The original and canonical serialized URL must each fit within 2,048 characters.
Validation rejects whitespace, controls, backslashes, unsafe schemes and userinfo
credentials, including an empty userinfo component. Malformed percent escapes and
percent-encoded ASCII controls are also rejected. Pydantic canonicalizes accepted
URLs, so the returned destination may differ in spelling from the input.
The stored returned value is the redirect destination.

Validation is syntactic: the service does not look up DNS, check reachability,
inspect page content or establish that a destination is trustworthy. Use only
synthetic, non-sensitive destinations in this educational service.

Codes use `secrets.token_urlsafe(6)`, representing 48 random bits. A database
primary key enforces uniqueness; creation retries collisions up to five attempts
and then returns a controlled `503`. Randomness does not make a code an access
control mechanism. Clients cannot supply custom codes.

Missing valid codes return `404`; malformed codes and invalid request bodies
return `422`. Deleting a link removes it permanently from this database; a repeated
delete returns `404`. There is no list endpoint, so no pagination contract.
The service's own endpoints reject query parameters; a query string inside a
stored destination URL is still allowed.

## Counting and errors

Redirect increments occur in a write transaction. Concurrent requests cannot
overwrite each other's increments. The count is bounded by SQLite's maximum
signed integer (`9,223,372,036,854,775,807`); exhaustion returns `409` without a new
redirect. A successfully committed count means the redirect was processed, not
that a browser received it or visited the target. Bots, retries and repeated
requests can all contribute to the aggregate.

Errors use `{"error":{"code":"...","message":"..."}}` without raw request,
SQL or path details. Bodies over 16 KiB return `413`, including streamed bodies.
Unavailable storage or exhausted collision retries return `503`; unexpected
failures return generic `500`.

## Storage and verification

The single `links` table stores the code, canonical destination, creation time and
redirect count. It stores no visitor IP addresses, user agents or referrers.
The launcher disables access logs. Each operation uses parameterized SQL and a
scoped SQLite connection; mutations use `BEGIN IMMEDIATE`.

Database creation is exclusive and owner-only. Opening verifies project/schema
identity and safe file properties. Read [architecture](docs/architecture.md) for
collision handling, transaction boundaries and filesystem assumptions.

```bash
mkdir -p .qa
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=shortener --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml
python -m pip check
python -m pip_audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
# Optional: capture a fresh synthetic demonstration without following redirects.
python scripts/demo.py --output .qa/demo.txt
```

Tests use isolated databases and synthetic destinations. Actual test totals,
statement/branch coverage, audit results, installed-wheel checks, loopback results
and published CI evidence are recorded in verification, without invented metrics.

## Scope and learning

This local educational service has no authentication, link ownership, abuse
moderation, destination safety scanner, public deployment, custom aliases,
destination updates, individual visitor analytics, automatic migration, backup
workflow or total retained-data quota. A public shortener would need additional
authorization and abuse prevention. Anyone with local API access can use its
management endpoints. SQLite serializes writers, and file checks do not prevent
hostile concurrent replacement by another local process.

The reserved independent challenge is **optional expiration timestamps and HTTP
410 for expired links**. It remains unimplemented. Follow the
[learning guide](docs/learning-guide.md) for reading order, prediction/debugging
exercises and interview questions. Personal learning remains pending.

Project code uses the [MIT license](LICENSE). Primary references include
[Pydantic URL types](https://docs.pydantic.dev/latest/api/networks/),
[Python secrets](https://docs.python.org/3.12/library/secrets.html) and
[SQLite transactions](https://www.sqlite.org/lang_transaction.html).
