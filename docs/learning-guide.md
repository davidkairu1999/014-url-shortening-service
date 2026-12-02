# Learning guide — URL Shortening Service

Documentation review, personal code walkthrough and independent practice remain
**pending**. Publication supplies engineering evidence; it does not establish
personal mastery.

## Important new concepts

An HTTP redirect tells a client where it may make another request. The server can
return that instruction without contacting the destination itself. This service
demonstrates that distinction by returning `302` with a `Location` header while
its tests and demonstrations deliberately avoid following it.

| Concept | Example in this project |
| --- | --- |
| Redirect response | `GET /r/{code}` returns `302` and `Location` |
| URL parsing | Only bounded absolute HTTP(S) destinations are accepted |
| Canonicalization | The stored URL is the parser's normalized representation |
| Secure randomness | Six random bytes produce an eight-character code |
| Uniqueness constraint | The code is a database primary key |
| Bounded retry | Creation stops after five collision attempts |
| Atomic mutation | Concurrent redirect requests do not lose counter increments |
| Aggregate data | The counter records no individual visitor metadata |
| Delivery semantics | Committing a count does not prove the client visited the URL |
| Explicit persistence | An owned database survives application recreation |

The primary key enforces uniqueness; randomness merely makes repeated choices
unlikely. A loop that assumes collisions never happen is incomplete. A loop with
no attempt limit is also incomplete because a broken generator could never finish.

## Source-reading order

1. Read the README and run the synthetic example with redirect following disabled.
   Observe the status and `Location` header without opening the destination.
2. Read `src/shortener/models.py`. Locate raw-input validation, URL parsing,
   canonical-output limits and code/response contracts.
3. Read `src/shortener/database.py`. Identify the primary key, nonnegative bounded
   counter, application marker and exact-schema checks.
4. Read `src/shortener/service.py`. Trace creation and its collision attempt limit.
   Identify where an existing row is protected from replacement.
5. Trace redirect lookup/counting and deletion. Locate the transaction boundary
   and distinguish a missing link from an exhausted counter.
6. Read `src/shortener/app.py`. Find the `302` response construction and compare it
   with the JSON metadata endpoint.
7. Read `http_support.py` and `cli.py` in the same package. Explain body limits,
   sanitized errors, explicit database configuration and loopback binding.
8. Read tests and scripts. Find collision injection, synchronized concurrent
   requests, disabled redirect following and isolated installed-wheel execution.

## Follow a redirect request

A request arrives for a code. After path validation, the service opens a write
transaction, finds the stored destination, checks/increments the aggregate counter
and commits. The HTTP layer returns a `302` response with `Location` set to the
stored URL. No destination HTTP client or DNS lookup is part of this path.

Explain why the count can increase if the requesting client disconnects just
after commit. Then explain why repeatedly refreshing the local redirect can count
many requests from the same person. Neither case proves a bug in an aggregate
processed-request counter.

## Prediction exercises

Predict status codes, stored state and counts before running isolated synthetic
exercises. Keep redirects disabled throughout.

1. Create a URL whose host uses uppercase letters or whose path is empty. Which
   representation should the response and later redirect use?
2. Submit a relative URL, a non-HTTP scheme, a URL with userinfo, whitespace or a
   backslash. Which validation boundary rejects each?
3. Use a well-formed destination under `example.invalid`. Why can creation succeed
   without proving the hostname exists?
4. Perform metadata lookup, stats lookup and one redirect lookup. Predict which
   operation changes the count.
5. Make a redirect request with client following disabled. Should the count remain
   zero merely because the destination was never contacted?
6. Inject a code sequence that first repeats an existing code and then returns a
   new one. Which original row must remain unchanged?
7. Make the generator repeat an existing code for every permitted attempt. What
   response and database state should result?
8. Start several redirect requests together. Predict the final count based on the
   number of successful committed operations.
9. Delete an existing link and repeat lookup, redirect, stats and deletion. Which
   operations now find no resource?
10. Recreate the application using the same database. Which values should persist?

## Debugging exercises

Use temporary test databases and synthetic URLs. Restore the baseline after each
experiment and never follow external redirects.

1. **Parser versus pre-validation:** identify URL forms a general-purpose parser
   might normalize but this service rejects first. Explain the explicit policy.
2. **Raw versus canonical size:** find both length checks. Why could checking only
   the original string miss an oversized stored representation?
3. **Collision testing:** inspect how tests control generated codes. Why is waiting
   for a naturally random collision a poor test strategy?
4. **Lost increments:** contrast an unprotected read-then-write counter with the
   implementation's transaction. Identify the interleaving that would lose a write.
5. **Counter boundary:** set an isolated fixture at the maximum count and inspect
   the rejected next operation. Confirm the stored count does not wrap or become
   negative.
6. **Rollback:** inspect a failure injected during mutation. Query through a
   separate connection to confirm that no partial write was committed.
7. **Accidental outbound request:** inspect the demo client's redirect setting and
   the absence of destination-fetching code. Explain why checking only the first
   response's JSON would not establish that no follow-up was made.
8. **Metadata minimization:** inspect the schema and request handling. Find why a
   redirect count does not need IP addresses, user agents or referrers.
9. **Installed package:** explain why the clean wheel check runs outside the source
   checkout and verifies that imports come from the installed environment.

## Interview questions

- What does `302` instruct the client to do, and who decides whether to follow it?
- Why does validating an HTTP(S) URL not establish trust or reachability?
- What is URL canonicalization, and why expose the stored form in the response?
- Why are short random codes identifiers rather than access-control credentials?
- Why combine secure randomness, a unique key and bounded retries?
- How can a collision test be deterministic?
- How does the redirect counter avoid lost updates under concurrent requests?
- What exactly does the counter measure, and what does it not measure?
- What happens if the client disconnects after the transaction commits?
- Why are aggregate statistics enough for this MVP?
- How does deletion interact with a concurrent redirect at the database boundary?
- What additional controls would be necessary for a public URL shortener?

## Reserved independent challenge — unimplemented

Add optional expiration timestamps and HTTP `410` for expired links. The current
service has no expiration field or expired-link state.

Before coding, define whether a link is expired exactly at its deadline, which
endpoints return `410`, whether expired redirects affect the counter and whether
metadata remains inspectable. Distinguish an expired retained record from a
deleted or never-created code.

Use the injected UTC clock instead of sleeping. Plan a documented schema upgrade
that preserves existing owned databases and treats old links consistently. Keep
all destination validation and no-fetch behavior intact.

Add focused tests for missing expiry, invalid/naive timestamps, just-before/exact/
after boundaries, expired redirects, stats behavior and concurrent access. Run the
quality and installed-wheel checks, record actual results and explain your choices
before marking independent practice complete.

## Personal learning record

| Activity | Status | Evidence to add after doing it |
| --- | --- | --- |
| Documentation review | Pending | Your notes on URL/redirect/counting semantics |
| Personal source walkthrough | Pending | Your trace of creation, collisions and redirects |
| Independent change | Pending | Your expiry implementation, schema plan and focused tests |

**Implemented** describes a verified release. **Completed** requires genuine
verification of these personal learning activities.

## Primary references

- [Pydantic network and URL types](https://docs.pydantic.dev/latest/api/networks/)
- [Python secrets](https://docs.python.org/3.12/library/secrets.html)
- [SQLite transactions](https://www.sqlite.org/lang_transaction.html)
- [Python 3.12 sqlite3](https://docs.python.org/3.12/library/sqlite3.html)
- [FastAPI error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/)
