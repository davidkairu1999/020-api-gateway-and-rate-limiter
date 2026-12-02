# Project 020/100 — API Gateway and Rate Limiter

**Result: PASS. Curriculum status: Implemented. Personal learning: pending.**

This report records verified application publication and the consolidated 011–020 portfolio/index integration. It does not claim personal mastery or completion. Local verification: 2026-12-02T07:48:19.400666+00:00. Live portfolio verification: 2026-12-02T08:04:35.912Z.

## Repository and verified application release

- Public repository: [020-api-gateway-and-rate-limiter](https://github.com/davidkairu1999/020-api-gateway-and-rate-limiter). Owner: `davidkairu1999`; default branch: `main`.
- Application release SHA: `fae025f9161fe7caef36546d2fd76cab89f4d793`.
- Matching successful application CI: [run 46835811814](https://github.com/davidkairu1999/020-api-gateway-and-rate-limiter/actions/runs/46835811814).
- Published file hashes matched the local release tree; the release working tree was clean and synchronized.

This report is an evidence-only follow-up to that tested application release. The consolidated batch handoff records the final report commit and its matching CI after publication.

## Implemented endpoints and features

- GET /health, GET /gateway/catalog, GET /gateway/catalog/{id} and POST /gateway/echo, plus local API documentation.
- Two bundled synthetic upstream processes, explicitly configured distinct local ports and fixed route mappings without caller-supplied destination URLs.
- Independent catalog and echo budgets of five requests per 60-second fixed window; known-route validation, method and upstream failures consume budget, with documented rate headers and 429 Retry-After.
- Generated request IDs, elapsed milliseconds and response status metadata, including controlled failures.
- 16 KiB request and 32 KiB raw upstream response caps, identity encoding, strict UTF-8 JSON models, two-second timeout controls and safe 502/504 mappings.

## Architecture, data design and safety

A FastAPI gateway validates client requests, applies locked per-group in-memory rate windows and calls fixed literal-loopback destinations with request-scoped asynchronous HTTPX clients. Bounded raw responses pass strict JSON models before reconstruction. Injected clocks and transports support deterministic tests; no database is used.

- Bind all three processes to literal 127.0.0.1 and use only explicitly configured, owned bundled services.
- Disable redirects and ambient proxies, avoid forwarding incoming headers and reconstruct responses from validated application data.
- Use a fresh HTTPX client per request to avoid retained cookies, accepting the loss of cross-request connection pooling.
- Use two fixed in-memory route groups, a lock and an injected monotonic clock; document shared budgets, restart resets, separate worker state and boundary bursts.

## Engineering challenges

- Keeping the routing boundary fixed while validating client inputs and upstream responses independently.
- Protecting the rate-limit check and increment under simultaneous requests while leaving network I/O outside the lock.
- Combining raw streaming limits, per-operation timeouts and an asynchronous total deadline with predictable public error responses.

## Actual verification

| Check | Actual result |
|---|---|
| Python / packaging | Python 3.12; independent src package; console and module entry points |
| Automated tests | 54 passed |
| Statement coverage | 389/416 = 93.51% |
| Branch coverage | 85/104 = 81.73% |
| Combined coverage | 91.15% |
| Ruff lint and formatting | Passed |
| Dependency consistency | Passed |
| Pinned dependency audit | Zero known findings across 53 dependencies at execution time |
| Source distribution and wheel | Built successfully |
| Clean installed wheel outside checkout | Passed; isolated import and both entry points |
| Installed loopback HTTP demonstration | Passed, including expected negative outcomes |

Tests verify fixed loopback configuration/routes, method and URL-control refusal, header/cookie isolation, disabled proxies/redirects, actual streamed response byte limits and closure, compressed-response rejection, strict response schemas, HTTPX and total asynchronous deadlines for both headers and body, exact fixed-window boundaries, independent route groups, restart behavior, and six synchronized requests yielding five successes and one 429. The installed smoke launches both bundled upstreams plus the gateway and checks a real 502 after stopping one owned upstream. No database or external service is used by this application.


Actual clean installed-wheel demo launched three owned loopback processes and verified fixed catalog/list-item routing, a missing item (404), the sixth catalog request being rate limited (429 with Retry-After), an independent echo success, rejected unknown route/method (404/405), and an actual connection failure (502) after stopping the owned echo upstream. Request ID, elapsed time, status and rate metadata were checked; malformed echo input returned 422.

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

Reserved challenge: **Implement a token-bucket rate-limiter strategy with deterministic clock and concurrency tests.** This feature is deliberately unimplemented.

Documentation review, personal code walkthrough and independently implemented change remain **pending**; corresponding portfolio flags remain false.

## Draft résumé evidence

Built a local FastAPI gateway with fixed routing to synthetic services, bounded asynchronous upstream handling, generated request metadata and a thread-safe fixed-window rate limiter. Verified with 54 automated tests, including synchronized rate-limit requests, streaming bounds, cookie isolation and timeout mapping, plus a clean installed-wheel three-process loopback demo; personal learning remains pending.

Review this draft against personal understanding before using it. It records implemented evidence, not independent mastery or production experience.

## Limitations and blockers

Trusted local demonstration only; no authentication, public backend, arbitrary URL forwarding, persistent or distributed quotas, per-user limits, retries, circuit breaker or global concurrency quota. All callers share each process budget; restarts reset it, workers do not coordinate and fixed-window boundaries can burst. Loopback does not authenticate port ownership. Fresh clients give up connection pooling. Token-bucket strategy remains unimplemented.

No application, publication or shared-integration blocker remains. Personal learning and the reserved challenge remain pending. Project 021 was not started.
