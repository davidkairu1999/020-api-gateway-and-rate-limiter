# Project 020 — API Gateway and Rate Limiter

**Local application verification: PASS. Publication and shared integration: pending verification.**
Personal documentation review, walkthrough and independent practice remain pending.

## Implemented endpoints and behavior

- GET /health, GET /gateway/catalog, GET /gateway/catalog/{id} and POST /gateway/echo, plus local API documentation.
- Two bundled synthetic upstream processes, explicitly configured distinct local ports and fixed route mappings without caller-supplied destination URLs.
- Independent catalog and echo budgets of five requests per 60-second fixed window; known-route validation, method and upstream failures consume budget, with documented rate headers and 429 Retry-After.
- Generated request IDs, elapsed milliseconds and response status metadata, including controlled failures.
- 16 KiB request and 32 KiB raw upstream response caps, identity encoding, strict UTF-8 JSON models, two-second timeout controls and safe 502/504 mappings.

## Database, architecture and safety

A FastAPI gateway validates client requests, applies locked per-group in-memory rate windows and calls fixed literal-loopback destinations with request-scoped asynchronous HTTPX clients. Bounded raw responses pass strict JSON models before reconstruction. Injected clocks and transports support deterministic tests; no database is used.

- Bind all three processes to literal 127.0.0.1 and use only explicitly configured, owned bundled services.
- Disable redirects and ambient proxies, avoid forwarding incoming headers and reconstruct responses from validated application data.
- Use a fresh HTTPX client per request to avoid retained cookies, accepting the loss of cross-request connection pooling.
- Use two fixed in-memory route groups, a lock and an injected monotonic clock; document shared budgets, restart resets, separate worker state and boundary bursts.

## Actual quality evidence

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 54 passed |
| Statement coverage | 389/416 = 93.51% |
| Branch coverage | 85/104 = 81.73% |
| Combined coverage | 91.15% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed outside the source checkout; isolated import and both entry points |
| Installed loopback HTTP smoke | Passed with actual local servers |

Tests verify fixed loopback configuration/routes, method and URL-control refusal, header/cookie isolation, disabled proxies/redirects, actual streamed response byte limits and closure, compressed-response rejection, strict response schemas, HTTPX and total asynchronous deadlines for both headers and body, exact fixed-window boundaries, independent route groups, restart behavior, and six synchronized requests yielding five successes and one 429. The installed smoke launches both bundled upstreams plus the gateway and checks a real 502 after stopping one owned upstream. No database or external service is used by this application.


Actual clean installed-wheel demo launched three owned loopback processes and verified fixed catalog/list-item routing, a missing item (404), the sixth catalog request being rate limited (429 with Retry-After), an independent echo success, rejected unknown route/method (404/405), and an actual connection failure (502) after stopping the owned echo upstream. Request ID, elapsed time, status and rate metadata were checked; malformed echo input returned 422.

See [verification.md](verification.md), [actual HTTP transcript](demo.txt) and
[demonstration image](demo.png). These results use synthetic data only.

## Learning artifacts and reserved challenge

Read [architecture.md](architecture.md) and [learning-guide.md](learning-guide.md).
The guide contains source-reading order, explanations, prediction/debugging
exercises and interview questions.

Reserved change: **Implement a token-bucket rate-limiter strategy with deterministic clock and concurrency tests.** It is deliberately not implemented.
No personal learning completion is claimed.

## Draft résumé evidence

Built a local FastAPI gateway with fixed routing to synthetic services, bounded asynchronous upstream handling, generated request metadata and a thread-safe fixed-window rate limiter; personal learning remains pending. Verified with 54 automated tests, including synchronized rate-limit requests, streaming bounds, cookie isolation and timeout mapping, plus a clean installed-wheel three-process loopback demo; personal learning remains pending.

Review this wording against personal understanding before using it. It describes
implemented evidence, not personal mastery or production experience.

## Limitations and release status

Trusted local demonstration only; no authentication, public backend, arbitrary URL forwarding, persistent or distributed quotas, per-user limits, retries, circuit breaker or global concurrency quota. All callers share each process budget; restarts reset it, workers do not coordinate and fixed-window boundaries can burst. Loopback does not authenticate port ownership. Fresh clients give up connection pooling. Token-bucket strategy remains unimplemented.

Intended authorized repository: [davidkairu1999/020-api-gateway-and-rate-limiter](https://github.com/davidkairu1999/020-api-gateway-and-rate-limiter).
No local application blocker remains. Actual publication, matching CI, portfolio
deployment/live checks and index synchronization will be recorded after verification.
