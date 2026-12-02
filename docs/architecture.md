# Architecture — URL Shortening Service

## Operating boundary and layers

The service stores a validated URL and associates it with a random code. Resolving
that code means looking it up in SQLite and returning an HTTP redirect header.
It never makes a network request or DNS lookup to the stored destination.

```mermaid
flowchart LR
    Client[Local HTTP client] --> Boundary[Body limit and sanitized errors]
    Boundary --> Routes[FastAPI routes and Pydantic contracts]
    Routes --> Service[Link creation and redirect counting]
    Service --> Storage[Owned SQLite transactions]
    Storage --> Links[(links)]
    Service --> Response[302 response with Location]
    Response --> Client
```

There is deliberately no connection from the service to a destination website in
this data flow. A normal browser may choose to follow the returned redirect, but
tests and demonstrations inspect the response with following disabled.

`app.py` owns HTTP routes and response models, `models.py` validates URLs and
public shapes, `service.py` owns code generation and link operations, and
`database.py` owns schema verification and connection/transaction lifetime.
`http_support.py` bounds bodies and sanitizes errors. `cli.py` requires an explicit
database path and launches only on `127.0.0.1`.

## URL validation versus destination trust

Input must be a string containing an absolute HTTP or HTTPS URL. Validation
rejects controls, whitespace, backslashes, unsupported schemes, userinfo and
invalid host/port syntax. Rejecting userinfo includes empty credential components,
which could otherwise create misleading URL presentations.
Malformed percent escapes and percent-encoded ASCII controls are rejected too.

Pydantic parses and canonicalizes accepted URLs. Both raw input and canonical
output are bounded to 2,048 characters, because encoding or normalization can
change the serialized length. The response exposes the canonical destination
that is actually stored. URL types and their normalization behavior are described
in [Pydantic's network-type reference](https://docs.pydantic.dev/latest/api/networks/).

Syntactic validation is not a reputation or content check. A URL may be well formed
and still be unreachable or unsafe to visit. The implementation makes no DNS,
HTTP, preview, crawler or malware-scan requests and does not claim to certify
destination safety. It is intended for synthetic local demonstrations.

## Data model

| Column | Responsibility |
| --- | --- |
| `code` | Unique eight-character primary key |
| `destination` | Canonical validated HTTP(S) URL |
| `created_at` | Server-generated aware UTC creation timestamp |
| `redirect_count` | Nonnegative aggregate count, initially zero |

SQLite constraints protect code and count shapes, while HTTP models enforce the
public URL contract. The table has no individual visit records. IP addresses,
user-agent strings and referrers are neither captured as analytics nor stored in
the schema. The supplied launcher disables request access logs.

There is no list endpoint or pagination. Metadata and stats are addressed directly
by code. Link deletion removes its destination and count; it does not leave a
tombstone or audit-history row. The service has no destination-update endpoint.

## Random codes and collision handling

`secrets.token_urlsafe(6)` obtains six random bytes and represents them as eight
URL-safe characters, giving 48 bits of randomness. The secure randomness source
is documented in [Python secrets](https://docs.python.org/3.12/library/secrets.html).
Codes are case-sensitive. They are identifiers, not authentication secrets or
proof that a caller owns the link.

Random generation reduces collisions but cannot make them impossible. The database
primary key is the authority for uniqueness. Creation makes at most five attempts
with fresh generated codes; a collision must never overwrite the existing link.
Only the primary-key collision error is retried; unrelated integrity errors fail
through the normal storage-error boundary.
If the bounded attempts are exhausted, the service returns `503` rather than
looping indefinitely. Tests can inject repeated code choices to exercise this
otherwise unlikely path deterministically.

The transaction encloses the uniqueness-sensitive insertion work. A failure rolls
back and closes the connection. SQL values are bound parameters; the destination
is never interpolated as SQL syntax. The application does not accept custom codes.

## Atomic redirects and counting semantics

For `GET /r/{code}`, the service finds the link and increments its aggregate count
inside a `BEGIN IMMEDIATE` write transaction. Missing links return `404`. The
counter cannot exceed the signed SQLite integer maximum; an exhausted counter
returns `409` without incrementing or producing a new redirect.

A successful commit precedes the `302` response with the canonical destination
in its `Location` header. The service does not open the destination. Metadata and
stats reads do not modify the counter.
Redirects carry `Cache-Control: no-store`, discouraging cached redirects that would
bypass another counted request to this service.

If several requests arrive together, the SQLite writer transaction prevents lost
updates. Each successful redirect operation contributes one increment. The
guarantee covers committed application operations, not exactly-once HTTP delivery:
a client can disconnect after commit, or retry after losing the response. The
count therefore represents processed redirects, not unique people, target-page
views or confirmed delivery to a browser.

Deletion uses a write transaction too. A redirect racing with deletion either
finds the link before deletion and completes its transaction, or observes the
deleted state afterward. The API does not promise an additional cross-request
ordering beyond the serialized database operations.

## SQLite lifecycle and safety

The database format uses application ID `0x5031300E`, schema version `1` and the
expected `links` schema. Initialization exclusively creates a new owner-only
`0600` file. Existing targets and reserved companion paths are refused. Normal
opening checks the schema with a read-only SQLite URI before writable operation;
unrelated files and unexpected schema objects are rejected.

Paths cannot contain `..` or symlink parents. Database files and existing reserved
SQLite companion files must be regular and singly linked; on POSIX they must be
current-user-owned with owner-only access. Each operation rechecks the database's
device/inode identity and opens `mode=rw`, so a missing database is not silently
created. The trusted operator must control the containing directory. These checks
prevent accidental mix-ups and do not eliminate hostile filesystem races.

Each synchronous operation opens, uses and closes its own connection. Reads use
transactions with `query_only`, and writes use `BEGIN IMMEDIATE`. Foreign-key
enforcement and a 5,000 ms busy timeout are configured per connection. The single
table does not currently need foreign keys, but the connection policy remains
explicit. Failures roll back unfinished writes and close the connection.

SQLite permits one writer at a time; see its
[transaction documentation](https://www.sqlite.org/lang_transaction.html). Bounded
lock waiting is not a distributed coordination or high-throughput guarantee.

## HTTP errors and verification design

The request body boundary counts actual bytes and rejects bodies over 16 KiB,
including bodies sent without `Content-Length`. Pydantic then validates the
destination field and rejects unexpected request fields. Path codes have their
own shape validation.

Errors follow `{"error":{"code":"...","message":"..."}}`. Invalid inputs
return `422`, missing links `404`, oversized bodies `413`, exhausted counters
`409`, unavailable storage/collision exhaustion `503` and unexpected failures
generic `500`. Public errors do not echo submitted URLs, SQL errors or local paths.

Verification should exercise collision retry success and exhaustion, URL boundary
cases, correct `Location` headers without following them, concurrent increments,
deletion, missing records, persistence and rollback. Real installed-loopback
checks complement in-process requests. Actual counts and results belong in the
verification document rather than assumptions in this design explanation.

## Trade-offs and reserved extension

Aggregate counting provides one useful analytic without retaining visitor-level
metadata. Fixed-length random codes and a single table keep the implementation
small enough to read. The system has no ownership checks, authentication, abuse
controls, public hosting, destination reputation service, total-storage quota,
automatic migration or backup workflow.

Expiration is deliberately absent. Adding optional expiration timestamps and
returning `410` for expired links is the independent learner challenge. The current
schema and routes do not implement expiry or an expired-link state.
